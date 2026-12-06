# Tests for the database logic behind the Streamlit app. They run
# against a temporary copy of database/hsg_connect.db, so the real
# database is never changed.  Run with:  python -m pytest

import pytest

from logic.matching import fan_out, get_feed
from logic.profiles import ProfileError, get_options, get_student_by_email, save_profile
from tests.conftest import PROFILE

EMAIL = "alex.baumann@student.unisg.ch"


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


def test_suggestions(db):
    me = save_profile(db, EMAIL, PROFILE)
    assert fan_out(db, me.student_id)
    feed = get_feed(db, me.student_id)
    assert 0 < len(feed) <= 10
    scores = [m["score"] for m in feed]
    assert scores == sorted(scores, reverse=True)
    top = feed[0]
    assert top["score"] == sum(b["points"] for b in top["breakdown"])
    assert [b["max"] for b in top["breakdown"]] == [30, 25, 20, 15, 10]
    assert set(top["languages"]) & {"German", "English"}
    assert top["reasons"]
    assert top["requested"] is False
