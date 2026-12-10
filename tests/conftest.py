"""Shared test setup. Every test runs on its own temporary copy of
database/hsg_connect.db, so the real database is never changed."""

# ======================================================================
# AI USAGE AND SOURCES (part of Simone)
# ----------------------------------------------------------------------
# Who: Simone, 6 December 2026.
# AI used: Claude (Anthropic), in Claude Code (VS Code). Claude wrote the tests together with the code they check.
# What I asked Claude (roughly): "Build a bidirectional, event-driven top-k (k = 10) recommendation
#   and double opt-in matching system: suggestions written when a student signs up, filters for
#   inactive and blocked students and exposure caps, bounded feeds, pending / accepted / dismissed
#   states and a matches table where each pair is stored only once." After Meli's database was in
#   the repo: "Refactor the matching model on top of the database."
# What I changed / decided: I asked for acceptance criteria and ran the tests (python -m pytest).
#   I did not edit the code by hand.
# Idea comes from: Claude, based on the acceptance criteria.
# What it does: Shared setup for all tests: each test gets its own copy of the database.
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

import shutil

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from database.database import DATABASE_PATH
from database.migrate import migrate
from logic.profiles import save_profile

PROFILE = {
    "name": "Alex Baumann",
    "age": 22,
    "gender": "Man",
    "programme_id": 10,
    "semester": 3,
    "exchange_student": False,
    "work_style": "Works better in a group",
    "interests": ["Hiking", "Startups", "Bouldering"],
    "languages": ["German", "English"],
    "courses": ["Introduction to Programming", "My Own Seminar"],
    "days": ["Tuesday", "Thursday"],
    "time_slots": ["Lunch break", "Afternoon"],
    "goals": ["Study together", "Grab a coffee"],
}


STUDENT_LINK_TABLES = ("student_courses", "student_interests", "student_languages",
                       "student_goals", "student_availability")


def reset_to_generated_students(engine) -> None:
    """Removes everything the running app adds (real users, suggestions,
    friends, blocks) from the test copy, so tests always start from the
    2,000 generated students, however much the app has been used."""
    with engine.begin() as conn:
        for table in ("suggestions", "matches", "student_blocks", "contact_requests"):
            conn.execute(text(f"DELETE FROM {table}"))
        real = "SELECT student_id FROM students WHERE email IS NOT NULL"
        for table in STUDENT_LINK_TABLES:
            conn.execute(text(f"DELETE FROM {table} WHERE student_id IN ({real})"))
        conn.execute(text("DELETE FROM students WHERE email IS NOT NULL"))


@pytest.fixture
def engine(tmp_path):
    """A fresh copy of the database for one test, migrated and reset to the 2,000 generated students."""
    db_file = tmp_path / "test.db"
    shutil.copy(DATABASE_PATH, db_file)
    engine = create_engine(f"sqlite:///{db_file}")
    migrate(engine)
    reset_to_generated_students(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    """A database session on the test copy."""
    with sessionmaker(bind=engine)() as session:
        yield session


@pytest.fixture
def new_student(db):
    """Saves a real (logged-in) student and returns their id."""
    def make(email="alex.baumann@student.unisg.ch", **changes):
        """Save a profile (PROFILE plus `changes`) for this email and return the student id."""
        return save_profile(db, email, {**PROFILE, **changes}).student_id
    return make
