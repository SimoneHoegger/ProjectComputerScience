# Tests for the database logic behind the Streamlit app. They run
# against a temporary copy of database/hsg_connect.db, so the real
# database is never changed.  Run with:  python -m pytest

import shutil

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from logic.contacts import set_contact
from logic.matching import find_matches
from logic.profiles import ProfileError, get_options, get_student_by_email, save_profile
from database.database import DATABASE_PATH
from database.migrate import migrate

EMAIL = "alex.baumann@student.unisg.ch"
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


@pytest.fixture
def db(tmp_path):
    db_file = tmp_path / "test.db"
    shutil.copy(DATABASE_PATH, db_file)
    engine = create_engine(f"sqlite:///{db_file}")
    migrate(engine)
    with sessionmaker(bind=engine)() as session:
        yield session


def test_options(db):
    o = get_options(db)
    assert len(o["programmes"]) == 26
    assert "Hiking" in o["interests"] and "Mandarin" in o["languages"]
    assert o["time_slots"] == ["Morning", "Lunch break", "Afternoon", "Evening"]


def test_save_and_update_profile(db):
    student = save_profile(db, EMAIL, PROFILE)
    assert get_student_by_email(db, EMAIL).student_id == student.student_id
    names = {c.course_name for c in student.courses}
    assert names == {"Introduction to Programming", "My Own Seminar"}
    assert len(student.availability) == 4  # 2 days x 2 time slots
    assert "Bouldering" in get_options(db)["interests"]  # own entry now selectable

    updated = save_profile(db, EMAIL, dict(PROFILE, age=23))
    assert updated.student_id == student.student_id and updated.age == 23


def test_existing_course_is_reused(db):
    before = len(get_options(db)["courses_by_level"]["Master"])
    save_profile(db, EMAIL, dict(PROFILE, programme_id=20, courses=["Introduction to Programming"]))
    assert len(get_options(db)["courses_by_level"]["Master"]) == before


def test_validation(db):
    with pytest.raises(ProfileError) as e:
        save_profile(db, EMAIL, dict(PROFILE, name="Alex", languages=[], gender=None))
    msg = str(e.value)
    assert "first and last name" in msg and "language" in msg and "gender" in msg


def test_matches(db):
    me = save_profile(db, EMAIL, PROFILE)
    matches = find_matches(db, me.student_id)
    assert 0 < len(matches) <= 20
    scores = [m["score"] for m in matches]
    assert scores == sorted(scores, reverse=True)
    top = matches[0]
    assert top["score"] == sum(b["points"] for b in top["breakdown"])
    assert [b["max"] for b in top["breakdown"]] == [30, 25, 20, 15, 10]
    assert set(top["languages"]) & {"German", "English"}
    assert top["reasons"]


def test_contact_requests(db):
    me = save_profile(db, EMAIL, PROFILE)
    target = find_matches(db, me.student_id)[0]["student_id"]
    assert set_contact(db, me.student_id, target, True) is True
    assert set_contact(db, me.student_id, target, True) is True  # no duplicate
    assert next(m for m in find_matches(db, me.student_id) if m["student_id"] == target)["contacted"]
    assert set_contact(db, me.student_id, target, False) is False
    with pytest.raises(LookupError):
        set_contact(db, me.student_id, 999999, True)
