"""HSG Connect: find fellow HSG students to study, eat or do sport with.

Run with `streamlit run app.py`. Google login is configured in
.streamlit/secrets.toml. All database logic lives in logic/, this file
only builds the pages.
"""

# ======================================================================
# AI USAGE AND SOURCES (frontend part by Fabio Schmid and Philip, written down for our group)
# ----------------------------------------------------------------------
# In short: Fabio and Philip built the frontend of HSG Connect (the pages you see in the browser)
#   with the help of Claude. Claude wrote the code. We decided what the app should do, chose the
#   tools and checked that it works. Every 'AI NOTE' below is about the code right under it.
#
# AI tool: Claude (Anthropic). The code was written on 4 to 6 December 2026. These notes were also
#   written with Claude's help (8 to 10 December 2026) and checked by us.
# What we decided ourselves: The app should have the same functions and look as Meli's demo page.
#   After 'Submit' it should show a page with matches. Profiles should be saved in the database
#   instead of a profiles.json file. We wanted shorter code and renamed the folder backend/ to
#   logic/. Claude first built a version with FastAPI and HTML; we decided to stay with Streamlit.
# They also: set up the Google login (Google Cloud project, secrets.toml) and ran the app on
#   Fabio's computer to test it.
#
# Who did what in our group:
#   - Meli: made the whole database (database/ with the tables, the scripts that fill it and
#   hsg_connect.db) and the demo page HSG-Connect.html, which we used as design template.
#   - Simone: made the backend and everything that came after the frontend: the top menu, friend
#   requests, the 'My friends' page, the stored suggestions and the Explore map (6 December 2026).
#   He also wrote the very first app.py with the login and the form (13 November 2026) and added
#   short comments to this file (9 December 2026). His code has no AI NOTE from us; where his
#   changes touch the frontend, the note says so.
#   - Fabio and Philip: the frontend in this file (planned and built together), plus the first
#   versions of logic/profiles.py, logic/matching.py and database/migrate.py (all written by
#   Claude in his chat).
#
# Other sources: Streamlit documentation (login, forms, session state, caching, layout) and the
#   Google Fonts Inter and Space Grotesk.
#
# ======================================================================

import base64
import html
import logging
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from logic.clustering import LayoutService, map_points, similar_to_me
from logic.matching import (
    SuggestionNotFound, answer_request, fan_out, get_cards, get_feed, get_incoming_requests, get_matches,
    get_sent_requests, has_suggestions, incoming_request_ids, respond, send_request,
)
from logic.profiles import ProfileError, get_options, get_student_by_email, profile_to_dict, save_profile
from database.database import SessionLocal
from database.migrate import migrate

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Build a complete, working frontend connected to the database
#   and backend, with HSG-Connect.html as design reference and the same functions"
# What we changed: We did not change the code.
# Idea comes from: Streamlit documentation
# What it does: Gives the browser tab its name and icon and makes the page wide.
# ----------------------------------------------------------------------

# Must be the first Streamlit call: browser tab title, icon and wide layout.
st.set_page_config(page_title="HSG Connect", page_icon="👥", layout="wide")

LOGO = Path(__file__).parent / "assets" / "hsg-logo.png"

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Use HSG-Connect.html as reference for design (fonts, colours,
#   layout)"
# What we changed: We did not change the code.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app). The
#   line '.st-key-nav' was added later by Simone for his top menu.
# What it does: All colours, fonts and spacing of the app. This is how the pages look.
# ----------------------------------------------------------------------

# Fonts and colours taken from the frontend demo. Classes starting with
# .st-key-... style the Streamlit containers created with key="...".
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Space+Grotesk:wght@600;700&display=swap');
html, body, button, input { font-family: Inter, sans-serif; }
h1, h2, h3 { font-family: 'Space Grotesk', Inter, sans-serif !important; }
.block-container { max-width: 1240px; padding-top: 4.5rem; }
.muted { color: #4A5A50; }
.label { font-size: 13px; font-weight: 600; color: #4A5A50; margin-bottom: 8px; }
.title { font-size: 13px; font-weight: 700; color: #00692A; letter-spacing: .04em; text-transform: uppercase; }
.pill { display: inline-block; padding: 6px 12px; margin: 0 6px 6px 0; border-radius: 999px; background: #EEF1EE; font-size: 14px; }
.pill.green { background: #E3F0E7; color: #00692A; font-weight: 600; }
.pill.box { border-radius: 8px; background: #fff; border: 1px solid #DDE3DE; }
.bar { display: grid; grid-template-columns: 130px 1fr 52px; align-items: center; gap: 12px; font-size: 14px; }
.track { height: 12px; border-radius: 999px; background: #E3E8E4; overflow: hidden; }
.fill { height: 100%; background: #00692A; border-radius: 999px; }
.st-key-match_card { background: #fff; border-radius: 22px; padding: 16px; }
.st-key-match_list button { justify-content: flex-start; min-height: 56px; border-radius: 14px; background: #fff; color: #15231B; }
.st-key-match_list button > div { width: 100%; justify-content: flex-start; }
.st-key-match_list button p { text-align: left; }
.st-key-match_list button[kind="primary"] { border: 2px solid #00692A; }
.st-key-nav button[kind="primary"] { background: #00692A; border-color: #00692A; }
</style>"""

# Colours for the groups on the Explore map (same family as the avatars).
GROUP_COLORS = ["#2F5D8A", "#C2410C", "#6B3E8C", "#00692A", "#9C2B4A", "#3D5A3F", "#B08900", "#1F5F6B", "#5A4A1E"]


# ------------------------------------------------------------
# Setup and data loading
# ------------------------------------------------------------

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json"
# What we changed: We did not change the code.
# Idea comes from: Claude's suggestion to update the existing database, so the student profiles
#   Meli made are kept.
# What it does: Gets the database ready once when the app starts. No data is deleted.
# ----------------------------------------------------------------------

@st.cache_resource
def setup_database():
    """Get the database ready once when the server starts (no data is deleted)."""
    # Brings an existing database up to date (new columns and tables, see
    # database/migrate.py). Runs once per server start, never deletes data.
    migrate()


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json"
# What we changed: We did not change the code.
# Idea comes from: Streamlit documentation (caching)
# What it does: Loads the lists students can pick from in the form (hobbies, languages, courses,
#   ...).
# ----------------------------------------------------------------------

@st.cache_data(ttl=600)
def load_options():
    """Choices for the profile form (programmes, courses, interests...), cached 10 min."""
    with SessionLocal() as db:
        return get_options(db)


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Add a different page where users can see the visualisations of
#   the clustering and can interact with it to find other people", "add them as friend" and
#   "a page where the user can see all his friends"; the map based on our model, not PCA.
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: Starts computing the Explore map in the background when the server starts.
# ----------------------------------------------------------------------

@st.cache_resource
def layout_service() -> LayoutService:
    """Start the Explore map service once per server; it computes the map in the background."""
    # The Explore map is computed in a background thread when the server
    # starts (about 40 s) and kept in memory; see logic/clustering.py.
    service = LayoutService(SessionLocal)
    service.start()
    return service


def my_id(email):
    """Database id of the logged-in student."""
    with SessionLocal() as db:
        return get_student_by_email(db, email).student_id


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json"
# What we changed: We did not change the code. The helper files in logic/ were also written by
#   Claude in the same chat. Simone later rebuilt and extended logic/matching.py.
# Idea comes from: Claude. The database it reads from was made by Meli.
# What it does: Checks in the database whether this student already has a profile.
# ----------------------------------------------------------------------

def load_profile(email):
    """The saved profile as a dict, or None for a new user."""
    with SessionLocal() as db:
        student = get_student_by_email(db, email)
        return profile_to_dict(student) if student else None


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Refactor the matching model on top of the database" (stored
#   suggestions, double opt-in) and later the Explore map with friend requests and a friends page.
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: Loads the stored suggestions, the top menu with the friend-request count, and
#   the friend buttons (Add as friend / Accept / Decline).
# ----------------------------------------------------------------------

def load_suggestions(email):
    """The stored suggestion cards for this student, best first."""
    with SessionLocal() as db:
        me = get_student_by_email(db, email).student_id
        if not has_suggestions(db, me):
            # Signed up before suggestions were stored: find them now.
            fan_out(db, me)
        return get_feed(db, me)


def clear_cached_matches():
    """Forget the cached suggestions and map data, so they are reloaded on the next run."""
    for key in ("matches", "map_points"):
        st.session_state.pop(key, None)


def nav_bar(user, current):
    """Top navigation shared by all pages after login."""
    with SessionLocal() as db:
        requests = len(incoming_request_ids(db, get_student_by_email(db, user["email"]).student_id))
    friends_label = "🤝 My friends" + (f" · {requests} new" if requests else "")
    with st.container(key="nav"):
        cols = st.columns([2.2, 1.2, 1.2, 1.3, 1.2, 0.9], vertical_alignment="center")
        cols[0].markdown("### 👥 HSG Connect")
        for col, (page, label) in zip(cols[1:4], [("matches", "✨ Suggestions"), ("explore", "🗺️ Explore map"),
                                                  ("friends", friends_label)]):
            col.button(label, on_click=show_page, args=(page,), width="stretch",
                       type="primary" if page == current else "secondary", key=f"nav_{page}")
        cols[4].button("✎ Edit profile", on_click=show_page, args=("profile",), width="stretch")
        cols[5].button("Log out", on_click=log_out, width="stretch")


def friend_action(email, other_id, name, accept=True):
    """'Add as friend' / 'Accept' (accept=True) or 'Decline' (accept=False)."""
    try:
        with SessionLocal() as db:
            me = get_student_by_email(db, email).student_id
            if accept:
                friends = send_request(db, me, other_id)
            else:
                friends = answer_request(db, me, other_id, False)
    except LookupError:
        st.toast("You can't add this student as a friend.")
        return
    if friends:
        st.toast(f"You're now friends with {name}! See **My friends**.", icon="🎉")
    elif accept:
        st.toast(f"Friend request sent to {name}", icon="✉️")
    clear_cached_matches()


# ------------------------------------------------------------
# Navigation and small helpers
# ------------------------------------------------------------

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: We did not change the code.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app) (it
#   has a profile page and a matches page)
# What it does: Remembers which page is shown. Clicking a button switches the page. log_out logs
#   the student out.
# ----------------------------------------------------------------------

def show_page(page):
    """Remember which page to show; used when a button is clicked."""
    # Pages are switched by changing this value; Streamlit then reruns.
    st.session_state.page = page


def log_out():
    """Forget this browser session and log the user out of Google."""
    # Forget everything about this browser session, then end the Google login.
    st.session_state.clear()
    st.logout()


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Use HSG-Connect.html as reference for design (fonts, colours,
#   layout)"
# What we changed: We did not change the code.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
# What it does: Shows the HSG logo and a short line of text at the bottom of the page.
# ----------------------------------------------------------------------

def footer(text):
    """HSG logo and a short note at the bottom of each page."""
    logo = base64.b64encode(LOGO.read_bytes()).decode()
    st.html(f'<div style="display:flex;justify-content:space-between;align-items:center;margin-top:24px;'
            f'padding-top:16px;border-top:1px solid #DDE3DE"><img src="data:image/png;base64,{logo}" width="64">'
            f'<span class="muted" style="font-size:13px">{text}</span></div>')


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Build a complete, working frontend connected to the database
#   and backend, with HSG-Connect.html as design reference and the same functions"
# What we changed: We did not change the code. Fabio and Philip set up the Google login: a Google
#   Cloud project 'HSG Connect', the consent screen with test users, the web client with the
#   address http://localhost:8501/oauth2callback, and the keys in .streamlit/secrets.toml.
# Idea comes from: Simone's first app.py (login with Google) and the README of our repo
# What it does: The page with the 'Log in with Google' button.
# ----------------------------------------------------------------------

def login_screen():
    """Show the login page with the 'Log in with Google' button."""
    # st.login uses the Google OAuth settings in .streamlit/secrets.toml.
    st.header("This app is private.")
    st.subheader("Please log in.")
    st.button("Log in with Google", on_click=st.login, type="primary")


# ------------------------------------------------------------
# Profile form
# ------------------------------------------------------------

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json"
# What we changed: We did not change the code. Simone later changed one button text and added
#   lines to the part after 'Submit' (see the note there).
# Idea comes from: Simone's first app.py (the form) and more fields from Meli's demo page
#   HSG-Connect.html (only a demo, not part of the real app)
# What it does: The page where students fill in their profile. If they already have one, the
#   fields are filled in already.
# ----------------------------------------------------------------------

def profile_page(user, profile):
    """Form to create or edit the profile. Saving it also finds new suggestions."""
    p = profile or {}  # empty for new users, so all fields start blank
    st.header(f"Welcome, {p.get('name') or user['name']}!")
    st.button("Log out", on_click=log_out)
    if profile:
        st.info("You already submitted your profile. You can update it below.")
        st.button("Back to my suggestions", on_click=show_page, args=("matches",))

    opts = load_options()
    programmes = {prog["id"]: prog for prog in opts["programmes"]}
    all_courses = sorted({c for courses in opts["courses_by_level"].values() for c in courses})

    # --- AI NOTE ----------------------------------------------------------
    # AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
    # What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
    #   profiles.json"
    # What we changed: We did not change the code.
    # Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
    #   (students can add their own entries)
    # What it does: A box where students pick from a list or type in their own entry.
    # ----------------------------------------------------------------------
    def choices(label, options, key, placeholder="Choose or type your own"):
        """Box where students pick from the list or type their own entries."""
        # Students may add their own entries. Those already in their profile
        # have to be in the option list as well.
        selected = p.get(key, [])
        return st.multiselect(label, options + [s for s in selected if s not in options], default=selected,
                              accept_new_options=True, placeholder=placeholder)

    # --- AI NOTE ----------------------------------------------------------
    # AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
    # What we asked Claude (roughly): "Rework app.py: shorter code, natural comments"
    # What we changed: We did not change the code.
    # Idea comes from: Claude
    # What it does: Finds where a saved answer is in a list, so the form can pre-select it.
    # ----------------------------------------------------------------------
    def index_of(options, value):
        """Position of value in options, or None if it is not in the list."""
        return options.index(value) if value in options else None

    # --- AI NOTE ----------------------------------------------------------
    # AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
    # What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
    #   profiles.json"
    # What we changed: We did not change the code.
    # Idea comes from: Simone's first app.py (the form fields) and more fields from Meli's demo page
    #   HSG-Connect.html (only a demo, not part of the real app)
    # What it does: The profile form itself. Nothing is sent until the student clicks 'Submit'.
    # ----------------------------------------------------------------------
    st.subheader("Tell us about yourself")
    with st.form("profile_form"):
        name = st.text_input("Name", value=p.get("name") or user["name"], placeholder="First and last name")
        interests = choices("Interests / hobbies", opts["interests"], "interests")

        col1, col2 = st.columns(2)
        age = col1.number_input("Age", min_value=16, max_value=99, value=p.get("age", 20))
        gender = col2.selectbox("Gender", opts["genders"], index=index_of(opts["genders"], p.get("gender")),
                                placeholder="Select...")

        col3, col4 = st.columns(2)
        programme_id = col3.selectbox(
            "Degree programme", list(programmes), index=index_of(list(programmes), p.get("programme_id")),
            format_func=lambda i: f"{programmes[i]['level']} · {programmes[i]['name']}", placeholder="Select...",
        )
        semester = col4.number_input("Semester", min_value=1, max_value=20, value=p.get("semester", 1))

        work_style = st.radio("Preferred working style", opts["work_styles"], horizontal=True,
                              index=index_of(opts["work_styles"], p.get("work_style")) or 0)
        courses = choices("Courses you are taking", all_courses, "courses", "Type to search, or add your own")
        languages = choices("Languages you speak", opts["languages"], "languages")

        st.markdown("**Availability**")
        days = st.multiselect("Days", opts["days"], default=p.get("days", []))
        time_slots = st.multiselect("Time of day", opts["time_slots"], default=p.get("time_slots", []))

        goals = choices("Why are you looking for friends?", opts["goals"], "goals")
        exchange = st.radio("Are you an exchange student?", ["No", "Yes"], horizontal=True,
                            index=1 if p.get("exchange_student") else 0)
        submitted = st.form_submit_button("Submit", type="primary")

    # --- AI NOTE ----------------------------------------------------------
    # AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
    # What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
    #   the demo"
    # What we changed: We did not change the code. Simone later added the lines with fan_out,
    #   layout_service and clear_cached_matches (for his suggestions and the Explore map). Those lines
    #   are his.
    # Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
    #   (after submitting, the matches are shown)
    # What it does: Checks and saves the profile. If something is missing, an error message appears.
    #   If it works, the matches page opens.
    # ----------------------------------------------------------------------
    # Streamlit forms only send their values when the button is pressed.
    if submitted:
        data = dict(name=name, age=age, gender=gender, programme_id=programme_id, semester=semester,
                    exchange_student=exchange == "Yes", work_style=work_style, interests=interests,
                    languages=languages, courses=courses, days=days, time_slots=time_slots, goals=goals)
        try:
            with SessionLocal() as db:
                student = save_profile(db, user["email"], data)
                try:
                    # Suggest the best students to this student and this
                    # student to them. The profile is already saved, so a
                    # failure here only means no new suggestions this time.
                    fan_out(db, student.student_id)
                except Exception:
                    logging.exception("Fan-out failed for student %s", student.student_id)
                # New students appear on the map at once; the whole map is
                # recomputed in the background once enough are new.
                layout_service().refresh_if_stale(db)
        except ProfileError as e:
            st.error(str(e))
        else:
            load_options.clear()  # new entries become selectable for everyone
            clear_cached_matches()
            st.session_state.match_idx = 0
            show_page("matches")
            st.rerun()

    footer("HSG Connect · for HSG students only")


# ------------------------------------------------------------
# Suggestions
# ------------------------------------------------------------

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Use HSG-Connect.html as reference for design (fonts, colours,
#   layout)"
# What we changed: We did not change the code.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app).
#   Making the text safe was Claude's idea.
# What it does: Makes the small rounded tags, for example for hobbies. Text that students type in
#   is made safe first.
# ----------------------------------------------------------------------

def pills(items, style=""):
    """Items as rounded HTML labels (text is escaped)."""
    if not items:
        return '<span class="muted">None</span>'
    return "".join(f'<span class="pill {style}">{html.escape(i)}</span>' for i in items)


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: We did not change the code.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
#   (card, round score and the same five categories)
# What it does: Builds the big card of one match: name, match score in %, why you were matched,
#   score bars and tags.
# ----------------------------------------------------------------------

def match_card(m):
    """HTML for one student card: avatar, score ring, reasons, score bars and profile."""
    e = html.escape  # every user-entered text is escaped before it goes into HTML
    exchange = ('<span class="pill" style="background:#FDEBD8;color:#8A3E00;font-size:12px;font-weight:700">'
                'Exchange student</span>') if m["exchange_student"] else ""
    reasons = "".join(f'<div><b style="color:#00692A">✓</b>&nbsp; {e(r)}</div>' for r in m["reasons"])
    bars = "".join(
        f'<div class="bar"><span>{b["category"]}</span><div class="track"><div class="fill" '
        f'style="width:{100 * b["points"] // b["max"]}%"></div></div><b style="text-align:right">{b["points"]}/{b["max"]}</b></div>'
        for b in m["breakdown"]
    )
    return f"""
<div style="display:flex;flex-direction:column;gap:28px;padding:8px">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:24px">
    <div style="display:flex;gap:20px;align-items:center">
      <div style="flex:none;width:84px;height:84px;border-radius:50%;background:{m['color']};color:#fff;display:flex;
                  align-items:center;justify-content:center;font:700 28px 'Space Grotesk',sans-serif">{e(m['initials'])}</div>
      <div>
        <span style="font:700 30px 'Space Grotesk',sans-serif">{e(m['name'])}, {m['age']}</span> {exchange}
        <div class="muted" style="font-size:16px">{e(m['programme'])} · semester {m['semester']}</div>
      </div>
    </div>
    <div style="flex:none;width:120px;height:120px;border-radius:50%;display:flex;align-items:center;justify-content:center;
                background:conic-gradient(#00692A {m['score'] * 3.6}deg, #E3E8E4 0)">
      <div style="width:96px;height:96px;border-radius:50%;background:#fff;display:flex;flex-direction:column;
                  align-items:center;justify-content:center">
        <b style="font:700 30px 'Space Grotesk',sans-serif;color:#00692A">{m['score']}%</b><span class="label">Match</span>
      </div>
    </div>
  </div>
  <div style="background:#F2F7F3;border-radius:14px;padding:18px 20px;display:flex;flex-direction:column;gap:10px">
    <span class="title">Why you were matched</span>{reasons}
  </div>
  <div style="border:1px solid #DDE3DE;border-radius:14px;padding:18px 20px;display:flex;flex-direction:column;gap:14px">
    <span class="title">Score breakdown · {m['score']} / 100</span>{bars}
  </div>
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:22px">
    <div><div class="label">Interests &amp; hobbies</div>{pills(m['interests'])}</div>
    <div><div class="label">Looking to</div>{pills(m['goals'], 'green')}</div>
    <div><div class="label">Courses in common</div>{pills(m['common_courses'], 'box')}</div>
    <div><div class="label">Languages</div>{e(', '.join(m['languages']))}</div>
    <div><div class="label">Working style</div>{e(m['work_style'])}</div>
    <div><div class="label">Availability</div>{e(m['availability'])}</div>
  </div>
</div>"""


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: We did not change the code. Our first version also had a 'Contact' function;
#   Simone replaced it with his function 'answer'.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
#   (arrow buttons and 'Contact this person')
# What it does: Remembers which match is shown right now.
# ----------------------------------------------------------------------

def select_match(i):
    """Remember which suggestion is shown in the big card."""
    # Which suggestion card is shown in the big panel.
    st.session_state.match_idx = i


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Refactor the matching model on top of the database" (stored
#   suggestions, double opt-in).
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: The buttons 'Contact this person' and 'Not interested' on a suggestion.
# ----------------------------------------------------------------------

def answer(email, match, accept):
    """'Contact this person' (accept) or 'Not interested' (dismiss)."""
    try:
        with SessionLocal() as db:
            me = get_student_by_email(db, email)
            matched = respond(db, me.student_id, match["student_id"], accept)
    except SuggestionNotFound:
        st.toast("This suggestion is no longer available.")
        clear_cached_matches()
        return
    if matched:  # the other side had already said yes
        st.toast(f"You're now friends with {match['name']}! See **My friends**.", icon="🎉")
        clear_cached_matches()
    elif accept:  # waiting for the other side
        match["requested"] = True
    else:  # dismissed: remove the card from the list
        st.session_state.matches.remove(match)


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote our first version of this page, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: Simone rebuilt this page later with his top menu and his stored suggestions.
#   From our version come the idea of a matches page after 'Submit' and keeping the list in
#   memory.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
#   (matches screen)
# What it does: The suggestions page: menu on top, the list of suggestions, footer.
# ----------------------------------------------------------------------

def matches_page(user):
    """Suggestions page: one big card plus the list of all suggestions."""
    nav_bar(user, "matches")

    # Suggestions are stored in the database; the list is kept in the
    # session until the profile or an answer changes it.
    if "matches" not in st.session_state:
        st.session_state.matches = load_suggestions(user["email"])

    st.title("Your suggestions")
    suggestions_tab(user, st.session_state.matches)
    footer("Match scores are calculated from your profile.")


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Add a different page where users can see the visualisations of
#   the clustering and can interact with it to find other people", "add them as friend" and
#   "a page where the user can see all his friends"; the map based on our model, not PCA.
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: Shows the friends with their email (only after both said yes).
# ----------------------------------------------------------------------

def friend_list(friends):
    """Cards of all friends, with their email (shared only once both said yes)."""
    if not friends:
        st.info("No friends yet. When you and another student both say yes, they appear here.")
        return
    for m in friends:
        with st.container(border=True):
            st.html(match_card(m))
            if m["email"]:
                st.markdown(f"**Get in touch:** [{m['email']}](mailto:{m['email']})")
            else:
                st.caption("Test profile without an email address.")


# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote the layout in our first version, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: Simone made the function and the buttons 'Contact' and 'Not interested'.
# Idea comes from: Meli's demo page HSG-Connect.html (only a demo, not part of the real app)
#   (navigation and 'All matches' list)
# What it does: This function is Simone's. Only its layout comes from our first matches page: the
#   card with arrow buttons on the left and the list of all matches on the right.
# ----------------------------------------------------------------------

# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude rebuilt this
#   function on top of Fabio and Philip's layout.
# What I asked Claude (roughly): "Refactor the matching model on top of the database" (stored
#   suggestions, double opt-in).
# ----------------------------------------------------------------------

def suggestions_tab(user, matches):
    """Card viewer with ←/→, Contact / Not interested, and a clickable list on the right."""
    st.markdown(f'<span class="muted">{len(matches)} suggestions, ranked by your interests, courses, '
                f'availability and goals. You are matched when both of you say yes.</span>',
                unsafe_allow_html=True)
    if not matches:
        st.info("No suggestions right now. You only see students who share a language with you, and new "
                "students who fit you will appear here when they sign up. Adding more languages, courses or "
                "interests to your profile can help.")
        return

    n = len(matches)
    idx = min(st.session_state.get("match_idx", 0), n - 1)  # list may have shrunk
    m = matches[idx]

    left, right = st.columns([2.4, 1], gap="large")
    with left.container(border=True, key="match_card"):
        st.html(match_card(m))
        nav = st.columns([0.6, 0.9, 0.6, 3], vertical_alignment="center")
        nav[0].button("←", on_click=select_match, args=((idx - 1) % n,), width="stretch")
        nav[1].markdown(f'<div class="muted" style="text-align:center">{idx + 1} of {n}</div>', unsafe_allow_html=True)
        nav[2].button("→", on_click=select_match, args=((idx + 1) % n,), width="stretch")
        answer_col = nav[3].columns(2)
        answer_col[0].button("✓ Request sent" if m["requested"] else "💬 Contact this person",
                             key=f"contact_{m['student_id']}", type="secondary" if m["requested"] else "primary",
                             disabled=m["requested"], on_click=answer, args=(user["email"], m, True),
                             width="stretch")
        answer_col[1].button("Not interested", key=f"dismiss_{m['student_id']}", disabled=m["requested"],
                             on_click=answer, args=(user["email"], m, False), width="stretch")

    right.subheader("All suggestions")
    with right.container(key="match_list", height=1150, border=False):
        for i, other in enumerate(matches):
            st.button(f"**{other['name']}** · {other['score']}%  \n{other['programme']}", key=f"match_{i}",
                      type="primary" if i == idx else "secondary", on_click=select_match, args=(i,),
                      width="stretch")


# ------------------------------------------------------------
# My friends
# ------------------------------------------------------------

# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Add a different page where users can see the visualisations of
#   the clustering and can interact with it to find other people", "add them as friend" and
#   "a page where the user can see all his friends"; the map based on our model, not PCA.
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: The 'My friends' page: open requests, friends and sent requests.
# ----------------------------------------------------------------------

def friends_page(user):
    """Incoming requests (Accept / Decline), friends, and requests I sent."""
    nav_bar(user, "friends")
    st.title("My friends")
    with SessionLocal() as db:
        me = get_student_by_email(db, user["email"]).student_id
        incoming = get_incoming_requests(db, me)
        friends = get_matches(db, me)
        sent = get_sent_requests(db, me)

    st.subheader(f"Friend requests ({len(incoming)})")
    if not incoming:
        st.caption("No open friend requests.")
    for m in incoming:
        with st.container(border=True):
            st.html(match_card(m))
            a, b, _ = st.columns([1, 1, 3])
            a.button("✓ Accept", key=f"req_accept_{m['student_id']}", type="primary", width="stretch",
                     on_click=friend_action, args=(user["email"], m["student_id"], m["name"], True))
            b.button("Decline", key=f"req_decline_{m['student_id']}", width="stretch",
                     on_click=friend_action, args=(user["email"], m["student_id"], m["name"], False))

    st.subheader(f"Friends ({len(friends)})")
    friend_list(friends)

    st.subheader(f"Sent requests ({len(sent)})")
    if not sent:
        st.caption("No requests waiting for an answer.")
    for m in sent:
        st.markdown(f"**{html.escape(m['name'])}** · {html.escape(m['programme'])} · {m['score']}% match "
                    f"<span class='muted'>· waiting for an answer</span>", unsafe_allow_html=True)

    footer("You become friends when both of you say yes.")


# ------------------------------------------------------------
# Explore map
# ------------------------------------------------------------

# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026. Claude wrote this code.
# What I asked Claude (roughly): "Add a different page where users can see the visualisations of
#   the clustering and can interact with it to find other people", "add them as friend" and
#   "a page where the user can see all his friends"; the map based on our model, not PCA.
# What I changed: Nothing by hand.
# Idea comes from: Claude
# What it does: Everything below up to the entry point is the Explore map page: the chart,
#   filters, groups, 'Find people like me' and the list of selected students with 'Add as friend'.
# ----------------------------------------------------------------------

# Button text in the selection list, by relation to me.
STATUS_LABELS = {
    "friend": "Friends ✓",
    "request sent": "✓ Request sent",
    "wants to be your friend": "Accept friend request",
}


@st.fragment(run_every=3)
def wait_for_map(service):
    """Shown until the first map is ready; reruns the page when it is."""
    if service.current() is not None:
        st.rerun()
    if service.error is not None and not service.computing():
        st.error("The map could not be computed. Please try again later.")
        return
    st.info("🗺️ Preparing the map of all students… This takes about 40 seconds after the server starts. "
            "The page updates by itself.")


def select_people(ids, label):
    """Remember the selected students and a title for the selection list."""
    # The selection is kept in the session so it survives reruns.
    st.session_state.map_selection = {"ids": [int(i) for i in ids], "label": label}


def clear_selection():
    """Empty the selection list on the Explore map."""
    st.session_state.pop("map_selection", None)


def select_similar(email):
    """"Find people like me": my 20 best matches according to the model."""
    with SessionLocal() as db:
        ids = similar_to_me(db, get_student_by_email(db, email).student_id, n=20)
    select_people(ids, "The 20 students the matching model scores highest with you")


def _score_text(score):
    """Score as text, e.g. '52% match', or 'no shared language' when there is no score (NaN)."""
    return "no shared language" if pd.isna(score) else f"{int(score)}% match"


def explore_figure(points, color_by, group_names):
    """Plotly scatter of the map: one trace per group (or a score colour scale),
    rings for friends and requests, and a star for me. customdata holds
    the student id so a selection can be mapped back to students."""
    fig = go.Figure()
    others = points[points["status"] != "you"]

    def hover(df):
        """Hover text for each point: name, programme, group, score and interests."""
        return [f"<b>{html.escape(r.name)}</b><br>{html.escape(r.programme)}<br>{html.escape(r.group_name)}"
                f"<br><b>{_score_text(r.score)}</b><br>{html.escape(r.interest_text)}"
                for r in df.itertuples()]

    if color_by == "Group":
        for g, df in others.groupby("group"):
            fig.add_trace(go.Scattergl(
                x=df["x"], y=df["y"], mode="markers", name=group_names.get(g, f"Group {g + 1}"),
                marker=dict(size=7, color=GROUP_COLORS[g % len(GROUP_COLORS)], opacity=0.75),
                customdata=df["student_id"], hovertext=hover(df), hoverinfo="text"))
    else:
        df = others.sort_values("score", na_position="first")  # best matches drawn on top
        fig.add_trace(go.Scattergl(
            x=df["x"], y=df["y"], mode="markers", name="Students",
            marker=dict(size=7, color=df["score"].fillna(0), colorscale="Greens", cmin=0, cmax=100,
                        opacity=0.85, colorbar=dict(title="Match %", thickness=12)),
            customdata=df["student_id"], hovertext=hover(df), hoverinfo="text"))

    # Rings for the people I'm connected with.
    for status, symbol, color, label in [("friend", "circle-open", "#00692A", "Friends"),
                                         ("request sent", "diamond-open", "#C2410C", "Request sent"),
                                         ("wants to be your friend", "star-open", "#9C2B4A",
                                          "Wants to be your friend")]:
        df = others[others["status"] == status]
        if len(df):
            fig.add_trace(go.Scattergl(
                x=df["x"], y=df["y"], mode="markers", name=label,
                marker=dict(size=16, symbol=symbol, color=color, line=dict(width=2.5)),
                customdata=df["student_id"], hovertext=hover(df), hoverinfo="text"))

    me = points[points["status"] == "you"]
    fig.add_trace(go.Scatter(
        x=me["x"], y=me["y"], mode="markers+text", name="You", text=["You"], textposition="top center",
        textfont=dict(size=14, color="#15231B"),
        marker=dict(size=22, symbol="star", color="#FACC15", line=dict(width=1.5, color="#15231B")),
        customdata=me["student_id"], hoverinfo="text", hovertext=["You"]))

    fig.update_layout(height=620, margin=dict(l=0, r=0, t=10, b=0), dragmode="lasso",
                      plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF",
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(size=12)),
                      xaxis=dict(visible=False), yaxis=dict(visible=False, scaleanchor="x"))
    return fig


def selected_ids_from_chart(event):
    """Student ids of the points clicked or lassoed on the chart."""
    ids = []
    try:
        points = event["selection"]["points"]
    except (KeyError, TypeError):
        return ids
    for point in points:
        cd = point.get("customdata")
        if isinstance(cd, (list, tuple)):  # plotly may wrap it in a list
            cd = cd[0] if cd else None
        if cd is not None:
            ids.append(int(cd))
    return ids


def filter_points(points, chosen_groups, levels, interests, talk_only):
    """Apply the map filters. My own point is always kept."""
    keep = points["status"] == "you"
    shown = points
    if chosen_groups:
        shown = shown[shown["group"].isin(chosen_groups) | keep.loc[shown.index]]
    if levels:
        shown = shown[shown["study_level"].isin(levels) | keep.loc[shown.index]]
    if interests:
        wanted = set(interests)
        shown = shown[shown["interests"].map(lambda i: bool(wanted & set(i))) | keep.loc[shown.index]]
    if talk_only:
        shown = shown[shown["can_talk"] | keep.loc[shown.index]]
    return shown


def explore_page(user):
    """The Explore map: controls, the chart, group cards and the selection list."""
    nav_bar(user, "explore")
    st.title("Explore students")
    st.markdown('<span class="muted">Every dot is a student. Students are close to each other when the '
                'matching model gives them a high match score, and the colours show groups of students who '
                'fit together. Click a dot, or drag a lasso or box around several, to see who they are.</span>',
                unsafe_allow_html=True)

    service = layout_service()
    layout = service.current()
    if layout is None:
        wait_for_map(service)
        footer("The map is calculated from the same match scores as your suggestions.")
        return

    # Map data for this user is cached until a new layout is computed.
    key = (layout.computed_at, user["email"])
    cached = st.session_state.get("map_points")
    if cached is None or cached[0] != key:
        with SessionLocal() as db:
            me_id = get_student_by_email(db, user["email"]).student_id
            st.session_state.map_points = (key, map_points(db, layout, me_id))
    points = st.session_state.map_points[1]
    if points.empty:
        st.info("Your profile is not active, so you are not on the map.")
        return
    group_names = {g["id"]: g["name"] for g in layout.groups}
    me_row = points[points["status"] == "you"].iloc[0]

    # Controls
    c1, c2, c3, c4 = st.columns([1.4, 2, 1.4, 2])
    color_by = c1.segmented_control("Colour by", ["Group", "Match score with me"], default="Group",
                                    key="map_color") or "Group"
    chosen_groups = c2.multiselect("Groups", list(group_names), format_func=lambda g: group_names[g],
                                   placeholder="All groups", key="map_groups")
    levels = c3.multiselect("Study level", sorted(points["study_level"].unique()), placeholder="All levels",
                            key="map_levels")
    all_interests = sorted({i for row in points["interests"] for i in row})
    interests = c4.multiselect("Interests", all_interests, placeholder="Any interest", key="map_interests")
    talk_only = st.toggle("Only people I can talk to (shared language)", value=True, key="map_talk")
    shown = filter_points(points, chosen_groups, levels, interests, talk_only)

    map_col, side_col = st.columns([2.6, 1], gap="large")
    with map_col:
        event = st.plotly_chart(explore_figure(shown, color_by, group_names), key="explore_map",
                                on_select="rerun", selection_mode=("points", "box", "lasso"),
                                config={"displaylogo": False}, width="stretch")
        st.caption(f"{len(shown) - 1} students shown · map made from the match scores of "
                   f"{len(layout.ids)} students")
    # Only react to a new chart selection, so a group button or "Find people
    # like me" isn't overwritten by the old chart selection on the next rerun.
    chart_ids = tuple(sorted(set(selected_ids_from_chart(event)) - {int(me_row["student_id"])}))
    if chart_ids and chart_ids != st.session_state.get("last_chart_selection"):
        st.session_state.last_chart_selection = chart_ids
        select_people(chart_ids, f"{len(chart_ids)} selected on the map")

    with side_col:
        st.button("🔎 Find people like me", type="primary", width="stretch",
                  on_click=select_similar, args=(user["email"],))
        st.markdown('<div class="title" style="margin-top:12px">Groups</div>', unsafe_allow_html=True)
        for g in layout.groups:
            members = shown[(shown["group"] == g["id"]) & (shown["status"] != "you")]["student_id"].tolist()
            mine = int(me_row["group"]) == g["id"]
            with st.container(border=True):
                dot = GROUP_COLORS[g["id"] % len(GROUP_COLORS)]
                badge = (' <span class="pill green" style="font-size:11px;padding:2px 8px">your group</span>'
                         if mine else "")
                st.markdown(f'<span style="color:{dot}">●</span> **{html.escape(g["name"])}**{badge}',
                            unsafe_allow_html=True)
                st.caption(f"{g['size']} students · average match {g['avg_score']:.0f}% within the group")
                st.button("Select this group", key=f"group_{g['id']}", width="stretch", disabled=not members,
                          on_click=select_people, args=(members, f"Group: {g['name']}"))

    selection_panel(user, points)
    footer("The map is calculated from the same match scores as your suggestions.")


def selection_panel(user, points):
    """Selected students (top 50 by score) with an Add-as-friend button each."""
    selection = st.session_state.get("map_selection")
    if not selection:
        st.info("Select students on the map, pick a group, or use **Find people like me**.")
        return
    rows = points[points["student_id"].isin(selection["ids"]) & (points["status"] != "you")]
    rows = rows.sort_values(["score", "name"], ascending=[False, True], na_position="last").head(50)
    head = st.columns([4, 1], vertical_alignment="center")
    head[0].subheader(selection["label"])
    head[1].button("Clear selection", width="stretch", on_click=clear_selection)
    if rows.empty:
        st.caption("None of the selected students are on the map right now.")
        return
    if len(rows) == 50 and len(selection["ids"]) > 50:
        st.caption("Showing the 50 with the highest match score.")

    with SessionLocal() as db:
        me = get_student_by_email(db, user["email"]).student_id
        cards = {c["student_id"]: c for c in get_cards(db, me, rows["student_id"].tolist())}

    for r in rows.itertuples():
        card = cards.get(r.student_id)
        with st.container(border=True):
            cols = st.columns([3, 1, 1.6], vertical_alignment="center")
            reason = card["reasons"][0] if card and card["reasons"] else ""
            cols[0].markdown(f"**{html.escape(r.name)}** · {html.escape(r.programme)}  \n"
                             f"<span class='muted'>{html.escape(reason)}</span>", unsafe_allow_html=True)
            cols[1].markdown(f"**{_score_text(r.score)}**")
            if r.status in ("friend", "request sent"):
                cols[2].button(STATUS_LABELS[r.status], key=f"map_friend_{r.student_id}", disabled=True,
                               width="stretch")
            else:
                cols[2].button(STATUS_LABELS.get(r.status, "➕ Add as friend"), key=f"map_friend_{r.student_id}",
                               type="primary", width="stretch",
                               on_click=friend_action, args=(user["email"], int(r.student_id), r.name, True))
            if card:
                with st.expander("Show profile"):
                    st.html(match_card(card))


# ------------------------------------------------------------
# Entry point: Streamlit runs this file top to bottom on every click.
# ------------------------------------------------------------

# --- AI NOTE ----------------------------------------------------------
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Stay in Streamlit: after Submit, go to a matches page like in
#   the demo"
# What we changed: We did not change the code. Simone later added layout_service and the pages
#   'explore' and 'friends'.
# Idea comes from: Simone's first app.py (login check). Switching pages was Claude's idea.
# What it does: Decides what is shown: the login page if nobody is logged in, otherwise the
#   profile form for new students and the suggestions for returning students.
# ----------------------------------------------------------------------

setup_database()
layout_service()  # starts computing the Explore map in the background
st.html(CSS)

if not st.user.is_logged_in:
    login_screen()
else:
    user = {"email": st.user.email.lower(), "name": st.user.name or ""}
    profile = load_profile(user["email"])
    # New users start with the form, returning users with their suggestions.
    st.session_state.setdefault("page", "matches" if profile else "profile")
    page = st.session_state.page if profile else "profile"
    if page == "matches":
        matches_page(user)
    elif page == "explore":
        explore_page(user)
    elif page == "friends":
        friends_page(user)
    else:
        profile_page(user, profile)
