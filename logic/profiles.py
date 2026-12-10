"""Reads the selectable options and creates, reads and updates
the profile of the logged-in student.

The frontend works with names ("Hiking", "German", ...),
not with database IDs. This module translates between the
two. A name that does not exist yet (typed in by the student)
is added to its table, so other students can select it
afterwards.
"""

# ======================================================================
# AI USAGE AND SOURCES (part of Fabio Schmid and Philip, written down for our group)
# ----------------------------------------------------------------------
# Who: This file came with Fabio's upload on 6 December 2026. The code is still the same. Simone
#   added a few short comments and docstrings on 9 December 2026.
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026.
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json". We also asked to rename backend/ to logic/.
# What we changed: Nothing. Fabio and Philip ran the app with it on Fabio's computer.
# Idea comes from: Claude. The database it works with was made by Meli.
# What it does: It is the translator between the profile form and the database: it gets the lists
#   for the form, reads a profile and saves it (and checks nothing is missing).
# These notes were written with Claude's help on 10 December 2026 and checked by us.
# ======================================================================

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.models import (
    AvailabilitySlot,
    Course,
    GenderOptions,
    Goal,
    Interest,
    Language,
    Programme,
    Student,
    StudyLevelOptions,
    WorkStyleOptions,
    programme_courses,
)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TIME_SLOTS = ["Morning", "Lunch break", "Afternoon", "Evening"]

# Order of programmes in the form: Assessment, then Bachelor, then Master.
STUDY_LEVEL_ORDER = {
    StudyLevelOptions.ASSESSMENT: 0,
    StudyLevelOptions.BACHELOR: 1,
    StudyLevelOptions.MASTER: 2,
}

# Labels shown in the form  <->  values stored in the database
GENDER_LABELS = {
    GenderOptions.FEMALE: "Woman",
    GenderOptions.MALE: "Man",
    GenderOptions.NON_BINARY: "Non-binary",
    GenderOptions.PREFER_NOT_TO_SAY: "Prefer not to say",
}
WORK_STYLE_LABELS = {
    WorkStyleOptions.ALONE: "Works better alone",
    WorkStyleOptions.GROUP: "Works better in a group",
    WorkStyleOptions.BOTH: "Both",
}

MAX_CUSTOM_NAME_LENGTH = 60  # for entries students type in themselves


class ProfileError(ValueError):
    """Raised when the submitted profile is incomplete or invalid."""


# Options for the profile form

def get_options(db: Session) -> dict:
    """Everything the profile form can offer: programmes, courses, interests, ..."""
    programmes = sorted(
        db.scalars(select(Programme)).all(),
        key=lambda p: (STUDY_LEVEL_ORDER[p.study_level], p.programme_name),
    )
    courses = db.scalars(
        select(Course).where(Course.is_active.is_(True)).order_by(Course.course_name)
    ).all()

    # Mandatory courses per programme.
    mandatory: dict[int, list[str]] = {}
    course_names = {c.course_id: c.course_name for c in courses}
    for programme_id, course_id in db.execute(select(programme_courses)).all():
        if course_id in course_names:
            mandatory.setdefault(programme_id, []).append(course_names[course_id])

    # Course names per study level, without duplicates.
    courses_by_level: dict[str, list[str]] = {}
    for c in courses:
        names = courses_by_level.setdefault(c.study_level.value, [])
        if c.course_name not in names:
            names.append(c.course_name)

    return {
        "programmes": [
            {
                "id": p.programme_id,
                "name": p.programme_name,
                "code": p.programme_code,
                "level": p.study_level.value,
                "mandatory_courses": sorted(mandatory.get(p.programme_id, [])),
            }
            for p in programmes
        ],
        "courses_by_level": courses_by_level,
        "interests": list(db.scalars(select(Interest.interest_name).order_by(Interest.interest_id))),
        "languages": list(db.scalars(select(Language.language_name).order_by(Language.language_id))),
        "goals": list(db.scalars(select(Goal.goal_name).order_by(Goal.goal_id))),
        "genders": list(GENDER_LABELS.values()),
        "work_styles": list(WORK_STYLE_LABELS.values()),
        "days": DAYS,
        "time_slots": TIME_SLOTS,
    }


# Read a profile

def get_student_by_email(db: Session, email: str) -> Student | None:
    """Find the student with this login email, or None if there is none."""
    # The Google login email links a user to their profile (stored lower-case).
    return db.scalars(select(Student).where(Student.email == email.strip().lower())).first()


def profile_to_dict(student: Student) -> dict:
    """The profile in the shape the form uses (names, not database ids)."""
    slots = student.availability
    return {
        "student_id": student.student_id,
        "name": f"{student.first_name} {student.last_name}".strip(),
        "age": student.age,
        "gender": GENDER_LABELS[student.gender],
        "semester": student.semester,
        "exchange_student": student.exchange_student,
        "work_style": WORK_STYLE_LABELS[student.work_style],
        "programme_id": student.programme_id,
        "courses": sorted(c.course_name for c in student.courses),
        "interests": sorted(i.interest_name for i in student.interests),
        "languages": sorted(l.language_name for l in student.languages),
        "goals": sorted(g.goal_name for g in student.goals),
        # Availability is stored as (day, time) slots; the form asks for days and times separately.
        "days": [d for d in DAYS if any(s.day == d for s in slots)],
        "time_slots": [t for t in TIME_SLOTS if any(s.time_slot == t for s in slots)],
    }


# Save a profile

def _clean_names(values) -> list[str]:
    """Trims names, drops empty ones and duplicates (case-insensitive)."""
    seen, result = set(), []
    for value in values or []:
        name = " ".join(str(value).split())
        if not name:
            continue
        if len(name) > MAX_CUSTOM_NAME_LENGTH:
            raise ProfileError(f'"{name[:20]}..." is too long (max {MAX_CUSTOM_NAME_LENGTH} characters).')
        if name.lower() not in seen:
            seen.add(name.lower())
            result.append(name)
    return result


def _get_or_create(db: Session, model, name_column, names, **create_extra):
    """Finds rows by name (case-insensitive) and creates the missing ones.

    `create_extra` holds values that are only used for new rows,
    e.g. the study level of a new course.
    """
    rows = []
    for name in names:
        row = db.scalars(select(model).where(func.lower(name_column) == name.lower())).first()
        if row is None:
            row = model(**{name_column.key: name}, **create_extra)
            db.add(row)
            db.flush()
        rows.append(row)
    return rows


def _split_name(full_name: str) -> tuple[str, str]:
    """Split a full name into first name and last name."""
    # "Anna Maria Muster" -> ("Anna", "Maria Muster")
    parts = " ".join((full_name or "").split()).split(" ", 1)
    first = parts[0] if parts else ""
    last = parts[1] if len(parts) > 1 else ""
    return first, last


def save_profile(db: Session, email: str, data: dict) -> Student:
    """Creates the student for this email, or updates the existing one."""
    first_name, last_name = _split_name(data.get("name", ""))
    interests = _clean_names(data.get("interests"))
    languages = _clean_names(data.get("languages"))
    goals = _clean_names(data.get("goals"))
    courses = _clean_names(data.get("courses"))
    days = [d for d in DAYS if d in (data.get("days") or [])]
    time_slots = [t for t in TIME_SLOTS if t in (data.get("time_slots") or [])]

    # Form labels -> database values (None if the label is unknown).
    gender = {v: k for k, v in GENDER_LABELS.items()}.get(data.get("gender"))
    work_style = {v: k for k, v in WORK_STYLE_LABELS.items()}.get(data.get("work_style"))
    programme = db.get(Programme, data.get("programme_id")) if data.get("programme_id") else None

    try:
        age = int(data.get("age"))
        semester = int(data.get("semester"))
    except (TypeError, ValueError):
        age = semester = None

    # Collect all problems, so the student sees them in one message.
    missing = []
    if not first_name or not last_name:
        missing.append("first and last name")
    if age is None or not 16 <= age <= 99:
        missing.append("age (16 to 99)")
    if gender is None:
        missing.append("gender")
    if programme is None:
        missing.append("degree programme")
    if semester is None or not 1 <= semester <= 20:
        missing.append("semester")
    if work_style is None:
        missing.append("working style")
    if not isinstance(data.get("exchange_student"), bool):
        missing.append("exchange student (yes or no)")
    if not interests:
        missing.append("at least one interest")
    if not languages:
        missing.append("at least one language")
    if not days or not time_slots:
        missing.append("availability (days and time of day)")
    if not goals:
        missing.append("at least one reason why you are looking for friends")
    if missing:
        raise ProfileError("Please fill in: " + ", ".join(missing) + ".")

    # Update the existing profile, or create one for a new user.
    student = get_student_by_email(db, email)
    if student is None:
        student = Student(email=email.strip().lower())
        db.add(student)

    student.first_name = first_name
    student.last_name = last_name
    student.age = age
    student.gender = gender
    student.semester = semester
    student.exchange_student = data["exchange_student"]
    student.work_style = work_style
    student.programme_id = programme.programme_id

    student.interests = _get_or_create(db, Interest, Interest.interest_name, interests)
    student.languages = _get_or_create(db, Language, Language.language_name, languages)
    student.goals = _get_or_create(db, Goal, Goal.goal_name, goals)
    # Existing courses are reused by name; new ones get the study level
    # of the student's programme.
    student.courses = _get_or_create(
        db, Course, Course.course_name, courses,
        study_level=programme.study_level,
    )
    # Every combination of the chosen days and times of day.
    student.availability = list(db.scalars(
        select(AvailabilitySlot).where(
            AvailabilitySlot.day.in_(days),
            AvailabilitySlot.time_slot.in_(time_slots),
        )
    ))

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(student)
    return student
