import json
from pathlib import Path

import streamlit as st

PROFILES_FILE = Path(__file__).parent / "profiles.json"

GENDERS = ["Female", "Male", "Non-binary", "Prefer not to say", "Other"]
WORKING_STYLES = ["Alone", "In a group", "Both / no preference"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TIME_SLOTS = ["Morning", "Afternoon", "Evening"]
LANGUAGES = ["English", "German", "Italian", "French", "Spanish", "Other"]


def load_profiles() -> dict:
    if PROFILES_FILE.exists():
        return json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    return {}


def save_profile(user_id: str, profile: dict) -> None:
    profiles = load_profiles()
    profiles[user_id] = profile
    PROFILES_FILE.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")


def split_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def login_screen():
    st.header("This app is private.")
    st.subheader("Please log in.")
    st.button("Log in with Google", on_click=st.login)


def profile_form(user_id: str, existing: dict):
    st.subheader("Tell us about yourself")

    with st.form("profile_form"):
        interests = st.text_area(
            "Interests / hobbies (comma-separated)",
            value=", ".join(existing.get("interests", [])),
            placeholder="e.g. football, photography, coding",
        )

        col1, col2 = st.columns(2)
        with col1:
            age = st.number_input("Age", min_value=16, max_value=99, value=existing.get("age", 20), step=1)
        with col2:
            gender = st.selectbox(
                "Gender",
                GENDERS,
                index=GENDERS.index(existing["gender"]) if existing.get("gender") in GENDERS else None,
                placeholder="Select...",
            )

        col3, col4 = st.columns(2)
        with col3:
            degree = st.text_input(
                "Degree programme",
                value=existing.get("degree_programme", ""),
                placeholder="e.g. BSc Computer Science",
            )
        with col4:
            semester = st.number_input(
                "Semester", min_value=1, max_value=20, value=existing.get("semester", 1), step=1
            )

        working_style = st.radio(
            "Preferred working style",
            WORKING_STYLES,
            index=WORKING_STYLES.index(existing["working_style"]) if existing.get("working_style") in WORKING_STYLES else 0,
            horizontal=True,
        )

        courses = st.text_area(
            "Courses you are taking (comma-separated)",
            value=", ".join(existing.get("courses", [])),
            placeholder="e.g. Statistics, Databases, Marketing",
        )

        languages = st.multiselect(
            "Languages you speak",
            LANGUAGES,
            default=[l for l in existing.get("languages", []) if l in LANGUAGES],
        )

        st.markdown("**Availability**")
        avail_days = st.multiselect(
            "Days", DAYS, default=[d for d in existing.get("availability", {}).get("days", []) if d in DAYS]
        )
        avail_times = st.multiselect(
            "Time of day",
            TIME_SLOTS,
            default=[t for t in existing.get("availability", {}).get("times", []) if t in TIME_SLOTS],
        )

        exchange = st.radio(
            "Are you an exchange student?",
            ["No", "Yes"],
            index=1 if existing.get("exchange_student") else 0,
            horizontal=True,
        )

        submitted = st.form_submit_button("Submit", type="primary")

    if submitted:
        missing = []
        if not split_list(interests):
            missing.append("interests/hobbies")
        if gender is None:
            missing.append("gender")
        if not degree.strip():
            missing.append("degree programme")
        if not languages:
            missing.append("languages")
        if not avail_days or not avail_times:
            missing.append("availability")

        if missing:
            st.error("Please fill in: " + ", ".join(missing))
            return

        save_profile(
            user_id,
            {
                "name": st.user.name,
                "interests": split_list(interests),
                "age": int(age),
                "gender": gender,
                "degree_programme": degree.strip(),
                "semester": int(semester),
                "working_style": working_style,
                "courses": split_list(courses),
                "languages": languages,
                "availability": {"days": avail_days, "times": avail_times},
                "exchange_student": exchange == "Yes",
            },
        )
        st.success("Thanks! Your profile has been saved.")


if not st.user.is_logged_in:
    login_screen()
else:
    st.header(f"Welcome, {st.user.name}!")
    st.button("Log out", on_click=st.logout)

    user_id = st.user.email or st.user.sub
    existing = load_profiles().get(user_id, {})
    if existing:
        st.info("You already submitted your profile — you can update it below.")
    profile_form(user_id, existing)
