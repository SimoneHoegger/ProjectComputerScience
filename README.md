# HSG Connect

A Streamlit app with Google login that helps HSG students find fellow students. After logging in, students fill in a profile form (interests, age, gender, degree programme, semester, working style, courses, languages, availability, goals and exchange-student status). After **Submit** they see suggested students with an explanation and a score breakdown. They can answer "Contact this person" or "Not interested", and when two students both say yes they become friends and can see each other's email. The **Explore map** shows all students as groups on a map, where they can find more people and add them as friends. **My friends** lists friends, open friend requests and sent requests.

## Requirements

- Python 3.10 or newer
- A Google Cloud OAuth client (for the login)

## Setup

1. Clone the repository and go into the folder:

   ```bash
   git clone https://github.com/SimoneHoegger/ProjectComputerScience
   cd ProjectComputerScience
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv

   # Windows
   .venv\Scripts\activate

   # macOS / Linux
   source .venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Google OAuth setup

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and go to **APIs & Services → Credentials**.
2. Create an **OAuth client ID** of type **Web application**.
3. Under **Authorized redirect URIs**, add:

   ```
   http://localhost:8501/oauth2callback
   ```

4. Copy the **Client ID** and the **Client secret**.

## Configure secrets

Create the file `.streamlit/secrets.toml` with this content and fill in your own values:

```toml
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "<long random string>"
client_id = "<your-client-id>.apps.googleusercontent.com"
client_secret = "<your-client-secret>"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

To generate a `cookie_secret`, run:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

> **Never commit `secrets.toml` or the downloaded `client_secret_*.json` file.** Both are listed in `.gitignore`.

## Run

```bash
streamlit run app.py
```

Then open http://localhost:8501 in your browser, log in with Google and fill in the form.

## Data

Profiles are stored in the SQLite database `database/hsg_connect.db`, which already contains 2,000 generated test profiles (see `DATABASE_GUIDE.md` and `README_Backend`). On the first start the app adds what it needs to the existing database without deleting anything:

- column `students.email`: links a Google login to exactly one student profile
- column `students.is_active`: inactive students are not suggested to anyone
- table `suggestions`: who is suggested to whom, with the score and each side's answer
- table `matches`: pairs who both said yes (friends)
- table `student_blocks`: blocked pairs are never suggested
- table `contact_requests`: from an earlier version, no longer used

You can also run this step by hand: `python -m database.migrate`.

Interests, languages, courses and goals that a student types in themselves are added to the database and can be selected by everyone afterwards.

## Matching

Only students who share at least one language are suggested. The score has five parts (100 points in total):

| Category      | Points | Full points at                          |
|---------------|-------:|-----------------------------------------|
| Courses       | 30     | 3 shared courses                        |
| Interests     | 25     | 3 shared interests                      |
| Availability  | 20     | 4 shared time slots (day + time of day) |
| Goals         | 15     | 2 shared goals                          |
| Working style | 10     | same style, or one of them likes both   |

Names are shortened to first name and last initial. The email of another student is only shown after a match.

### Suggestions

Suggestions are stored in the `suggestions` table instead of being recalculated on every page load. They are created when a profile is saved (`fan_out` in `logic/matching.py`):

1. Find the eligible students. They must be active, not blocked, not already matched, and not already answered by either side. They must also be shown in fewer than 25 other feeds, so that very popular profiles don't take over everyone's list.
2. Score them with the table above and keep the best 10.
3. In one transaction, put those 10 into the student's list and the student into each of those 10 lists. A list keeps at most 30 open suggestions; the lowest scores are dropped first. Suggestions the other side already accepted are never dropped.

Saving the profile again refreshes the scores of open suggestions. A student who signed up before this feature gets suggestions on their next login.

### Matches (both have to say yes)

"Contact this person" accepts a suggestion and "Not interested" dismisses it. Each side answers on its own, and answers are final. When both sides have accepted, the pair is added to `matches` as (smaller id, larger id). The table only allows that order and each pair once, so a match can't be stored twice. If the other student's suggestion was dropped from their list in the meantime, it is added back so they can still answer.

Every suggestion stores its score breakdown (`features`) and the answer. This is the training data for replacing the points with a learned ranker later.

The 2,000 generated students never log in. To see matches while testing, let them answer their open suggestions:

```bash
python -m database.simulate_responses --seed 1
```

### Explore map

The map is built from the matching model itself, not from a separate analysis:

- **Distance** between two students is `1 − match score / 100`, using the same points as the table above (`score_matrix` in `logic/matching.py` computes the scores for all pairs at once and gives exactly the same result as `score_pair`).
- **Groups:** spectral clustering on the match scores, trying 5 to 9 groups and keeping the number with the best silhouette score. Each group is named after the interests, goals or courses that are much more common in it than among all students (for example "Football · Hiking · Gaming"), and shows the average match score inside the group.
- **Map:** t-SNE on the distances, so students the model would match well are close together.

Computing the map takes about 25–40 s for 2,000 students. It is done in a background thread when the server starts, and kept in memory. Until it is ready the page shows "Preparing the map…" and then updates by itself. Students who join later appear immediately, next to the students they have the highest scores with. The full map is recomputed in the background once more than 5 % of the students are new.

On the map, students can click a dot, drag a box or lasso, pick a group, or press **Find people like me** (the 20 students the model scores highest with them). The selected students are listed with their match score, and **Add as friend** sends a friend request. A request works like "Contact this person": they become friends when the other student says yes too, on the map, in their suggestions or on their **My friends** page. Emails are only shown to friends.

For development, `HSG_CONNECT_MAP=fast` replaces t-SNE with a spectral embedding of the same scores (a few seconds instead of half a minute).

## Project structure

```
app.py                  Streamlit app: login, profile form, matches page
logic/
  profiles.py           Form options, read and save profiles in the database
  matching.py           Match score, suggestions (fan-out), answers and friend requests
  clustering.py         Explore map: groups and map from the match scores
database/               SQLite database, models, seed and check scripts
  migrate.py            Adds the new columns/tables to an existing database
  simulate_responses.py Lets the generated students answer (for testing)
assets/hsg-logo.png     Logo in the footer
.streamlit/config.toml  Colours of the app (HSG green)
tests/                  Tests (each runs on a temporary copy of the database)
```

## Checks

```bash
python -m database.check_db   # is the database complete?
python -m pytest              # do saving, suggestions and matches work?
```
