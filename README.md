# Mywebapp

A small Streamlit app with Google login. After logging in, students fill in a profile form (interests, age, gender, degree programme, semester, working style, courses, languages, availability and exchange-student status).

## Requirements

- Python 3.10 or newer
- A Google Cloud OAuth client (for the login)

## Setup

1. Clone the repository and go into the folder:

   ```bash
   git clone <repo-url>
   cd Mywebapp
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

Form answers are saved to `profiles.json` in the project folder, with one entry per user email. This file contains personal data and is git-ignored.
