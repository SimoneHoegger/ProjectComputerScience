# HSG Connect

A Streamlit app with Google login that helps HSG students find fellow students. After logging in, students fill in a profile form (interests, age, gender, degree programme, semester, working style, courses, languages, availability, goals and exchange-student status). After **Submit** they see their best matches with an explanation, a score breakdown and a "Contact this person" button.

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
- table `contact_requests`: stores the "Contact this person" requests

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

The top 20 matches are shown. Names of matches are shortened to first name and last initial.

## Project structure

```
app.py                  Streamlit app: login, profile form, matches page
logic/
  profiles.py           Form options, read and save profiles in the database
  matching.py           Match score, breakdown and "why you were matched"
  contacts.py           Contact requests
database/               SQLite database, models, seed and check scripts
  migrate.py            Adds the new column/table to an existing database
assets/hsg-logo.png     Logo in the footer
.streamlit/config.toml  Colours of the app (HSG green)
tests/test_logic.py     Tests (run on a temporary copy of the database)
```

## Checks

```bash
python -m database.check_db   # is the database complete?
python -m pytest              # do saving, matching and contacts work?
```
