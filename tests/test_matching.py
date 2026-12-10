# Tests for suggestions (fan-out) and double opt-in matching.
# Each test runs on a temporary copy of the real database with its
# 2,000 generated students (see conftest.py). AC numbers refer to the
# acceptance criteria of the matching plan.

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
# What it does: Automatic checks of suggestions, double opt-in and friend requests.
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

import json
import threading

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from database.database import DATABASE_PATH
from database.migrate import migrate
from database.simulate_responses import simulate
from logic import matching
from logic.matching import (
    CATEGORIES, K, MODEL_VERSION, block, eligible_ids, fan_out, get_feed, get_matches,
    has_suggestions, load_candidates, respond, score_pair, set_active, top_k,
)


def rows(db, sql, **params):
    """Run SQL on the test database and return all rows."""
    return db.execute(text(sql), params).all()


def edge_state(db, viewer, candidate):
    """State of the suggestion viewer -> candidate, or None if there is none."""
    return db.execute(text("SELECT state FROM suggestions WHERE viewer_id = :v AND candidate_id = :c"),
                      {"v": viewer, "c": candidate}).scalar()


def match_rows(db):
    """All (student_a, student_b) pairs in the matches table."""
    return rows(db, "SELECT student_a, student_b FROM matches")


# ---------- Schema (AC2, AC3) ----------

def test_migration_adds_schema_and_keeps_data(engine):
    """The migration adds the new tables and column without changing the generated students, also when
    run twice."""
    tables = set(inspect(engine).get_table_names())
    assert {"suggestions", "matches", "student_blocks"} <= tables
    assert "is_active" in {c["name"] for c in inspect(engine).get_columns("students")}

    def counts(e):
        """Rows per student table, counting only the generated students."""
        with e.connect() as c:
            has_email = "email" in {col["name"] for col in inspect(c).get_columns("students")}
            generated = "SELECT student_id FROM students" + (" WHERE email IS NULL" if has_email else "")
            return {t: c.execute(text(f"SELECT count(*) FROM {t} WHERE student_id IN ({generated})")).scalar()
                    for t in ("students", "student_courses", "student_interests", "student_languages",
                              "student_goals", "student_availability")}

    original = create_engine(f"sqlite:///file:{DATABASE_PATH.as_posix()}?mode=ro&uri=true")
    assert counts(engine) == counts(original)
    assert counts(engine)["students"] == 2000
    migrate(engine)  # second run changes nothing
    assert counts(engine) == counts(original)
    original.dispose()


def test_match_pair_is_stored_once_in_canonical_order(db):
    """A match can only be stored as (smaller id, larger id), and only once."""
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO matches (student_a, student_b, created_at) VALUES (5, 3, CURRENT_TIMESTAMP)"))
    db.rollback()
    db.execute(text("INSERT INTO matches (student_a, student_b, created_at) VALUES (3, 5, CURRENT_TIMESTAMP)"))
    with pytest.raises(IntegrityError):
        db.execute(text("INSERT INTO matches (student_a, student_b, created_at) VALUES (3, 5, CURRENT_TIMESTAMP)"))
    db.rollback()


# ---------- Fan-out (AC4 - AC9) ----------

def test_fan_out_writes_k_suggestions_in_both_directions(db, new_student):
    """Saving a profile writes K suggestions into the new student's feed and the new student into those
    K feeds, with the same score."""
    me = new_student()
    suggested = fan_out(db, me)
    assert len(suggested) == K

    outbound = dict(rows(db, "SELECT candidate_id, score FROM suggestions WHERE viewer_id = :me "
                             "AND state = 'PENDING' AND source = 'OUTBOUND'", me=me))
    inbound = dict(rows(db, "SELECT viewer_id, score FROM suggestions WHERE candidate_id = :me "
                            "AND state = 'PENDING' AND source = 'INBOUND'", me=me))
    assert set(outbound) == set(inbound) == set(suggested)
    assert outbound == inbound  # same score in both directions
    assert has_suggestions(db, me)


def test_suggestions_are_the_best_scores_with_a_shared_language(db, new_student):
    """The suggestions are exactly the K highest scores among students who share a language."""
    me = new_student()
    suggested = fan_out(db, me)

    everyone = load_candidates(db)
    scored = []
    for sid, other in everyone.items():
        if sid != me and (r := score_pair(everyone[me], other)) is not None:
            scored.append((-r["score"], sid))
    expected = [sid for _, sid in sorted(scored)[:K]]
    assert suggested == expected
    for sid in suggested:
        assert everyone[me].languages & everyone[sid].languages


def test_inactive_blocked_and_self_are_never_suggested(db, new_student):
    """Inactive students, blocked students (both directions) and the student themself are never suggested."""
    me = new_student()
    first, second, third = [cid for cid, _ in top_k(db, me)][:3]
    set_active(db, first, False)
    block(db, second, me)          # blocked by them
    block(db, me, third)           # blocked by me
    suggested = fan_out(db, me)
    assert len(suggested) == K
    assert not {me, first, second, third} & set(suggested)
    assert not {me, first, second, third} & eligible_ids(db, me)


def test_exposure_cap(db, new_student, monkeypatch):
    """A student is shown in at most EXPOSURE_CAP feeds at a time."""
    monkeypatch.setattr(matching, "EXPOSURE_CAP", 1)
    first = new_student("one@student.unisg.ch")
    second = new_student("two@student.unisg.ch")
    a = fan_out(db, first)
    b = fan_out(db, second)
    assert a and b
    assert not set(a) & set(b)     # first's suggestions are already shown once
    # (first may still be in b: with identical profiles, first's single
    # allowed inbound edge went into second's feed and is only refreshed.)
    worst = db.execute(text("SELECT max(n) FROM (SELECT count(*) n FROM suggestions "
                            "WHERE state = 'PENDING' GROUP BY candidate_id)")).scalar()
    assert worst <= 1


def test_feed_cap_keeps_suggestions_the_other_side_accepted(db, monkeypatch):
    """When a feed is trimmed, a suggestion the other side already accepted is kept, even with a low score."""
    monkeypatch.setattr(matching, "FEED_CAP", 3)
    viewer = 1
    with matching._write_transaction(db):
        for candidate, score in zip(range(2, 7), (10, 20, 30, 40, 50)):
            matching._upsert_suggestion(db, viewer, candidate, score, "{}", matching.SuggestionSource.INBOUND)
        # Student 2 (lowest score) has already said yes to the viewer.
        matching._upsert_suggestion(db, 2, viewer, 10, "{}", matching.SuggestionSource.OUTBOUND)
        db.execute(text("UPDATE suggestions SET state = 'ACCEPTED' WHERE viewer_id = 2"))
        matching._trim_feed(db, viewer)
    kept = {r[0] for r in rows(db, "SELECT candidate_id FROM suggestions WHERE viewer_id = 1")}
    assert kept == {2, 5, 6}


def test_feeds_stay_bounded_after_many_signups(db, new_student):
    """After several sign-ups no feed is longer than FEED_CAP and nobody is shown more than
    EXPOSURE_CAP times."""
    for i in range(6):
        fan_out(db, new_student(f"s{i}@student.unisg.ch"))
    assert db.execute(text("SELECT max(n) FROM (SELECT count(*) n FROM suggestions "
                           "WHERE state = 'PENDING' GROUP BY viewer_id)")).scalar() <= matching.FEED_CAP
    assert db.execute(text("SELECT max(n) FROM (SELECT count(*) n FROM suggestions "
                           "WHERE state = 'PENDING' GROUP BY candidate_id)")).scalar() <= matching.EXPOSURE_CAP


def test_fan_out_is_all_or_nothing(db, new_student, monkeypatch):
    """If the fan-out fails halfway, no suggestion is written, but the saved profile stays."""
    me = new_student()
    calls = []

    def failing_trim(session, viewer):
        """Stand-in for _trim_feed that fails on the third call."""
        calls.append(viewer)
        if len(calls) == 3:
            raise RuntimeError("boom")

    monkeypatch.setattr(matching, "_trim_feed", failing_trim)
    with pytest.raises(RuntimeError):
        fan_out(db, me)
    assert db.execute(text("SELECT count(*) FROM suggestions")).scalar() == 0
    assert db.execute(text("SELECT 1 FROM students WHERE student_id = :me"), {"me": me}).scalar() == 1


def test_resave_refreshes_pending_but_not_answered_suggestions(db, new_student):
    """Saving the profile again updates open suggestions but leaves answered ones unchanged."""
    me = new_student()
    accepted, dismissed, pending = fan_out(db, me)[:3]
    respond(db, me, accepted, True)
    respond(db, me, dismissed, False)
    db.execute(text("UPDATE suggestions SET score = 0 WHERE viewer_id = :me"), {"me": me})
    db.commit()

    new_student(goals=["Study together"])  # profile update
    fan_out(db, me)
    scores = dict(rows(db, "SELECT candidate_id, score FROM suggestions WHERE viewer_id = :me", me=me))
    states = dict(rows(db, "SELECT candidate_id, state FROM suggestions WHERE viewer_id = :me", me=me))
    assert scores[pending] > 0
    assert scores[accepted] == 0 and states[accepted] == "ACCEPTED"
    assert scores[dismissed] == 0 and states[dismissed] == "DISMISSED"


# ---------- Double opt-in (AC11 - AC16) ----------

def test_match_needs_both_sides(db, new_student):
    """A match is made only when both say yes, exactly once, and then friends see each other's email."""
    me = new_student()
    other = fan_out(db, me)[0]

    assert respond(db, me, other, True) is False
    assert edge_state(db, me, other) == "ACCEPTED"
    assert match_rows(db) == []

    assert respond(db, other, me, True) is True
    assert match_rows(db) == [(min(me, other), max(me, other))]
    assert respond(db, other, me, True) is False   # answering again changes nothing
    assert respond(db, me, other, True) is False
    assert len(match_rows(db)) == 1

    assert [m["student_id"] for m in get_matches(db, me)] == [other]
    assert get_matches(db, me)[0]["email"] is None          # generated profile
    assert get_matches(db, other)[0]["email"] == "alex.baumann@student.unisg.ch"
    assert other not in {m["student_id"] for m in get_feed(db, me)}


def test_simultaneous_accepts_create_one_match(engine, db, new_student):
    """Two students accepting each other at the same moment create exactly one match."""
    me = new_student()
    other = fan_out(db, me)[0]
    Session = sessionmaker(bind=engine)
    barrier = threading.Barrier(2)
    results, errors = [], []

    def accept(viewer, candidate):
        """Accept in its own session, at the same moment as the other thread."""
        try:
            with Session() as session:
                barrier.wait()
                results.append(respond(session, viewer, candidate, True))
        except Exception as e:  # pragma: no cover - reported below
            errors.append(e)

    threads = [threading.Thread(target=accept, args=pair) for pair in ((me, other), (other, me))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert sorted(results) == [False, True]
    assert len(match_rows(db)) == 1


def test_dismissal_is_final(db, new_student):
    """After 'Not interested' the two can't match and are never suggested to each other again."""
    me = new_student()
    other = fan_out(db, me)[0]
    assert respond(db, other, me, False) is False
    assert respond(db, me, other, True) is False
    assert match_rows(db) == []
    assert other not in fan_out(db, me)
    assert other not in eligible_ids(db, me) and me not in eligible_ids(db, other)


def test_trimmed_reverse_suggestion_is_restored_on_accept(db, new_student):
    """If the other side's suggestion was trimmed, accepting puts it back so they can still answer."""
    me = new_student()
    other = fan_out(db, me)[0]
    db.execute(text("DELETE FROM suggestions WHERE viewer_id = :o AND candidate_id = :me"),
               {"o": other, "me": me})
    db.commit()

    respond(db, me, other, True)
    source = db.execute(text("SELECT source FROM suggestions WHERE viewer_id = :o AND candidate_id = :me"),
                        {"o": other, "me": me}).scalar()
    assert source == "RECIPROCAL" and edge_state(db, other, me) == "PENDING"
    assert respond(db, other, me, True) is True


def test_unknown_suggestion_raises(db, new_student):
    """Answering a suggestion that is not in the feed raises SuggestionNotFound."""
    me = new_student()
    with pytest.raises(matching.SuggestionNotFound):
        respond(db, me, 1, True)


def test_block_removes_suggestions_and_match(db, new_student):
    """Blocking removes the match, and the pair is not suggested again."""
    me = new_student()
    other = fan_out(db, me)[0]
    respond(db, me, other, True)
    respond(db, other, me, True)
    block(db, me, other)
    assert match_rows(db) == []
    assert other not in fan_out(db, me)


def test_features_are_logged_for_training(db, new_student):
    """Each suggestion stores its points per category and the model version (training data)."""
    fan_out(db, new_student())
    for score, features, model in rows(db, "SELECT score, features, model_version FROM suggestions"):
        f = json.loads(features)
        assert list(f) == [label for label, _, _ in CATEGORIES]
        assert sum(f.values()) == score
        assert model == MODEL_VERSION


# ---------- Feed and dev script ----------

def test_feed_marks_sent_requests_and_hides_dismissed(db, new_student):
    """The feed marks accepted suggestions as 'Request sent' and leaves out dismissed ones."""
    me = new_student()
    a, b = fan_out(db, me)[:2]
    respond(db, me, a, True)
    respond(db, me, b, False)
    feed = {m["student_id"]: m for m in get_feed(db, me)}
    assert feed[a]["requested"] is True
    assert b not in feed
    assert len(feed) == K - 1


def test_simulated_answers_create_matches(db, new_student):
    """The simulation script lets generated students answer, and their yes creates matches."""
    me = new_student()
    for other in fan_out(db, me):
        respond(db, me, other, True)
    counts = simulate(db, seed=1)
    assert counts["accepted"] + counts["dismissed"] == K
    assert counts["matches"] == counts["accepted"] > 0
    assert len(get_matches(db, me)) == counts["matches"]


# ---------- Friend requests from the Explore map (plan 2: AC8 - AC11) ----------

from logic.matching import (  # noqa: E402
    answer_request, get_incoming_requests, get_sent_requests, incoming_request_ids, send_request,
    sent_request_ids,
)


def someone_not_suggested(db, me):
    """Any student who is not in my feed and is not me."""
    suggested = set(rows_ids(db, "SELECT candidate_id FROM suggestions WHERE viewer_id = :me", me=me))
    return next(sid for sid in range(1, 2001) if sid not in suggested and sid != me)


def rows_ids(db, sql, **params):
    """First column of all rows, as a list."""
    return [r[0] for r in rows(db, sql, **params)]


def test_send_request_to_anyone_creates_explore_and_reciprocal_edges(db, new_student):
    """'Add as friend' works for anyone: it stores an explore edge, and the request reaches the other
    student without my email."""
    me = new_student()
    fan_out(db, me)
    other = someone_not_suggested(db, me)

    assert send_request(db, me, other) is False
    mine = rows(db, "SELECT source, state FROM suggestions WHERE viewer_id = :me AND candidate_id = :o",
                me=me, o=other)
    assert mine == [("EXPLORE", "ACCEPTED")]          # new enum value, stored without a migration
    assert edge_state(db, other, me) == "PENDING"      # shows up in their suggestions
    assert incoming_request_ids(db, other) == [me]
    assert sent_request_ids(db, me) == [other]
    assert [c["student_id"] for c in get_sent_requests(db, me)] == [other]
    assert "email" not in get_incoming_requests(db, other)[0]


def test_mutual_requests_make_friends_exactly_once(db, new_student):
    """Requests in both directions make one friendship; repeating them changes nothing."""
    me = new_student()
    other = 42
    assert send_request(db, me, other) is False
    assert send_request(db, other, me) is True
    assert send_request(db, me, other) is False
    assert send_request(db, other, me) is False
    assert match_rows(db) == [(min(me, other), max(me, other))]
    assert [m["student_id"] for m in get_matches(db, me)] == [other]
    assert incoming_request_ids(db, me) == [] and sent_request_ids(db, me) == []


def test_send_request_refused_for_self_blocked_and_inactive(db, new_student):
    """Friend requests to yourself, to blocked students and to inactive students are refused."""
    me = new_student()
    with pytest.raises(LookupError):
        send_request(db, me, me)
    block(db, 7, me)
    with pytest.raises(LookupError):
        send_request(db, me, 7)
    set_active(db, 8, False)
    with pytest.raises(LookupError):
        send_request(db, me, 8)
    assert match_rows(db) == []


def test_my_own_dismissal_is_overridden_by_a_request(db, new_student):
    """Sending a request after 'Not interested' changes my answer to yes."""
    me = new_student()
    other = fan_out(db, me)[0]
    respond(db, me, other, False)
    send_request(db, me, other)
    assert edge_state(db, me, other) == "ACCEPTED"


def test_other_sides_dismissal_is_not_revealed_and_gives_no_friendship(db, new_student):
    """If the other side said no, my request looks like any open request and no friendship is made."""
    me = new_student()
    other = fan_out(db, me)[0]
    respond(db, other, me, False)          # they said no earlier
    assert send_request(db, me, other) is False
    assert match_rows(db) == []
    assert sent_request_ids(db, me) == [other]   # looks like any open request
    assert incoming_request_ids(db, other) == []


def test_answer_request_works_without_an_edge_in_my_feed(db, new_student):
    """Accept and Decline work even when the request is no longer in my feed."""
    me = new_student()
    for asker in (11, 12):
        send_request(db, asker, me)
        db.execute(text("DELETE FROM suggestions WHERE viewer_id = :me AND candidate_id = :a"),
                   {"me": me, "a": asker})
        db.commit()
    assert set(incoming_request_ids(db, me)) == {11, 12}

    assert answer_request(db, me, 11, False) is False
    assert edge_state(db, me, 11) == "DISMISSED"
    assert answer_request(db, me, 12, True) is True
    assert incoming_request_ids(db, me) == []
    assert [m["student_id"] for m in get_matches(db, me)] == [12]
