# Tests for the database logic behind the Streamlit app. They run
# against a temporary copy of database/hsg_connect.db, so the real
# database is never changed.  Run with:  python -m pytest

# ======================================================================
# AI USAGE AND SOURCES (part of Fabio Schmid and Philip, written down for our group)
# ----------------------------------------------------------------------
# Who: test_options, test_save_and_update_profile, test_existing_course_is_reused and
#   test_validation came with Fabio's upload on 6 December 2026 and are unchanged.
#   test_suggestions was written by Simone.
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026. (the four tests from
#   Fabio's upload)
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json" (Claude added tests for it)
# What we changed: Nothing.
# Idea comes from: Claude
# What it does: Automatic checks that saving a profile works. Run them with: python -m pytest
# These notes were written with Claude's help on 10 December 2026 and checked by us.
# ======================================================================

import pytest

from logic.matching import fan_out, get_feed
from logic.profiles import ProfileError, get_options, get_student_by_email, save_profile
from tests.conftest import PROFILE

EMAIL = "alex.baumann@student.unisg.ch"


def test_options(db):
    """The form gets the expected lists (programmes, hobbies, languages, times)."""
    o = get_options(db)
    assert len(o["programmes"]) == 26
    assert "Hiking" in o["interests"] and "Mandarin" in o["languages"]
    assert o["time_slots"] == ["Morning", "Lunch break", "Afternoon", "Evening"]


def test_save_and_update_profile(db):
    """A profile can be saved and later updated."""
    student = save_profile(db, EMAIL, PROFILE)
    assert get_student_by_email(db, EMAIL).student_id == student.student_id
    names = {c.course_name for c in student.courses}
    assert names == {"Introduction to Programming", "My Own Seminar"}
    assert len(student.availability) == 4  # 2 days x 2 time slots
    assert "Bouldering" in get_options(db)["interests"]  # own entry now selectable

    updated = save_profile(db, EMAIL, dict(PROFILE, age=23))
    assert updated.student_id == student.student_id and updated.age == 23


def test_existing_course_is_reused(db):
    """A course that already exists is not created a second time."""
    before = len(get_options(db)["courses_by_level"]["Master"])
    save_profile(db, EMAIL, dict(PROFILE, programme_id=20, courses=["Introduction to Programming"]))
    assert len(get_options(db)["courses_by_level"]["Master"]) == before


def test_validation(db):
    """Missing fields give a clear error message."""
    with pytest.raises(ProfileError) as e:
        save_profile(db, EMAIL, dict(PROFILE, name="Alex", languages=[], gender=None))
    msg = str(e.value)
    assert "first and last name" in msg and "language" in msg and "gender" in msg


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), 6 December 2026. Claude wrote this test.
# What I asked Claude (roughly): "Refactor the matching model on top of the database."
# What I changed: Nothing.
# Idea comes from: Claude
# What it does: Checks that a new student gets suggestions with correct scores.
# ----------------------------------------------------------------------

def test_suggestions(db):
    """A new student gets at most 10 suggestions, best first, with a correct score breakdown."""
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
