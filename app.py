"""HSG Connect: find fellow HSG students to study, eat or do sport with.

Run with `streamlit run app.py`. Google login is configured in
.streamlit/secrets.toml. All database logic lives in logic/, this file
only builds the pages.
"""

import base64
import html
from pathlib import Path

import streamlit as st

from logic.contacts import set_contact
from logic.matching import find_matches
from logic.profiles import ProfileError, get_options, get_student_by_email, profile_to_dict, save_profile
from database.database import SessionLocal
from database.migrate import migrate

st.set_page_config(page_title="HSG Connect", page_icon="👥", layout="wide")

LOGO = Path(__file__).parent / "assets" / "hsg-logo.png"

# Fonts and colours taken from the frontend demo.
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
</style>"""


@st.cache_resource
def setup_database():
    # Adds the email column and the contact_requests table to an existing
    # database. Runs once per server start and never deletes data.
    migrate()


@st.cache_data(ttl=600)
def load_options():
    with SessionLocal() as db:
        return get_options(db)


def load_profile(email):
    with SessionLocal() as db:
        student = get_student_by_email(db, email)
        return profile_to_dict(student) if student else None


def load_matches(email):
    with SessionLocal() as db:
        return find_matches(db, get_student_by_email(db, email).student_id)


def show_page(page):
    st.session_state.page = page


def log_out():
    st.session_state.clear()
    st.logout()


def footer(text):
    logo = base64.b64encode(LOGO.read_bytes()).decode()
    st.html(f'<div style="display:flex;justify-content:space-between;align-items:center;margin-top:24px;'
            f'padding-top:16px;border-top:1px solid #DDE3DE"><img src="data:image/png;base64,{logo}" width="64">'
            f'<span class="muted" style="font-size:13px">{text}</span></div>')


def login_screen():
    st.header("This app is private.")
    st.subheader("Please log in.")
    st.button("Log in with Google", on_click=st.login, type="primary")


def profile_page(user, profile):
    p = profile or {}
    st.header(f"Welcome, {p.get('name') or user['name']}!")
    st.button("Log out", on_click=log_out)
    if profile:
        st.info("You already submitted your profile. You can update it below.")
        st.button("Back to my matches", on_click=show_page, args=("matches",))

    opts = load_options()
    programmes = {prog["id"]: prog for prog in opts["programmes"]}
    all_courses = sorted({c for courses in opts["courses_by_level"].values() for c in courses})

    def choices(label, options, key, placeholder="Choose or type your own"):
        # Students may add their own entries. Those already in their profile
        # have to be in the option list as well.
        selected = p.get(key, [])
        return st.multiselect(label, options + [s for s in selected if s not in options], default=selected,
                              accept_new_options=True, placeholder=placeholder)

    def index_of(options, value):
        return options.index(value) if value in options else None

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

    if submitted:
        data = dict(name=name, age=age, gender=gender, programme_id=programme_id, semester=semester,
                    exchange_student=exchange == "Yes", work_style=work_style, interests=interests,
                    languages=languages, courses=courses, days=days, time_slots=time_slots, goals=goals)
        try:
            with SessionLocal() as db:
                save_profile(db, user["email"], data)
        except ProfileError as e:
            st.error(str(e))
        else:
            load_options.clear()  # new entries become selectable for everyone
            st.session_state.pop("matches", None)
            st.session_state.match_idx = 0
            show_page("matches")
            st.rerun()

    footer("HSG Connect · for HSG students only")


def pills(items, style=""):
    if not items:
        return '<span class="muted">None</span>'
    return "".join(f'<span class="pill {style}">{html.escape(i)}</span>' for i in items)


def match_card(m):
    e = html.escape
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


def select_match(i):
    st.session_state.match_idx = i


def toggle_contact(email, match):
    with SessionLocal() as db:
        me = get_student_by_email(db, email)
        match["contacted"] = set_contact(db, me.student_id, match["student_id"], not match["contacted"])


def matches_page(user):
    top = st.columns([4, 1.2, 1], vertical_alignment="center")
    top[0].markdown("### 👥 HSG Connect")
    top[1].button("✎ Edit my profile", on_click=show_page, args=("profile",), width="stretch")
    top[2].button("Log out", on_click=log_out, width="stretch")

    # Matching runs over all 2,000 profiles, so the result is kept until
    # the profile changes.
    if "matches" not in st.session_state:
        st.session_state.matches = load_matches(user["email"])
    matches = st.session_state.matches

    st.title("Your potential matches")
    st.markdown(f'<span class="muted">{len(matches)} matches, ranked by your interests, courses, '
                f'availability and goals.</span>', unsafe_allow_html=True)
    if not matches:
        st.info("No matches yet: nobody shares a language with you. Try adding more languages to your profile.")
        return

    n = len(matches)
    idx = min(st.session_state.get("match_idx", 0), n - 1)
    m = matches[idx]

    left, right = st.columns([2.4, 1], gap="large")
    with left.container(border=True, key="match_card"):
        st.html(match_card(m))
        nav = st.columns([0.6, 0.9, 0.6, 3], vertical_alignment="center")
        nav[0].button("←", on_click=select_match, args=((idx - 1) % n,), width="stretch")
        nav[1].markdown(f'<div class="muted" style="text-align:center">{idx + 1} of {n}</div>', unsafe_allow_html=True)
        nav[2].button("→", on_click=select_match, args=((idx + 1) % n,), width="stretch")
        nav[3].button("✓ Request sent" if m["contacted"] else "💬 Contact this person",
                      key=f"contact_{m['student_id']}", type="secondary" if m["contacted"] else "primary",
                      on_click=toggle_contact, args=(user["email"], m), width="stretch")

    right.subheader("All matches")
    with right.container(key="match_list", height=1150, border=False):
        for i, other in enumerate(matches):
            st.button(f"**{other['name']}** · {other['score']}%  \n{other['programme']}", key=f"match_{i}",
                      type="primary" if i == idx else "secondary", on_click=select_match, args=(i,),
                      width="stretch")

    footer("Match scores are calculated from your profile.")


setup_database()
st.html(CSS)

if not st.user.is_logged_in:
    login_screen()
else:
    user = {"email": st.user.email.lower(), "name": st.user.name or ""}
    profile = load_profile(user["email"])
    # New users start with the form, returning users with their matches.
    st.session_state.setdefault("page", "matches" if profile else "profile")
    if st.session_state.page == "matches" and profile:
        matches_page(user)
    else:
        profile_page(user, profile)
