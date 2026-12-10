"""Suggests fellow students and matches them when both say yes.

Score breakdown (0 to 100 points):
  Courses        30  shared courses        (full at 3)
  Interests      25  shared interests      (full at 3)
  Availability   20  shared time slots     (full at 4)
  Goals          15  shared goals          (full at 2)
  Working style  10  same style, or one of them likes both

Students without any common language are never suggested,
because they could not talk to each other.

How suggestions are made (no batch job over all students):

  profile saved -> fan_out(student)
      1. Find eligible candidates: active, not blocked, not already
         matched or decided, and shown in fewer than EXPOSURE_CAP
         other feeds (so popular profiles don't take over).
      2. Score them with score_pair and keep the best K.
      3. In one transaction: write K suggestions into the student's
         feed and the student into each of those K feeds, then trim
         every feed that was touched back to FEED_CAP.

  "Contact this person" / "Not interested" -> respond(...)
      Each side's suggestion is accepted or dismissed on its own.
      When both directions are accepted, the pair is stored in
      `matches` as (smaller id, larger id), so it exists only once.

Each suggestion stores its score breakdown and the final state,
so a ranker (e.g. logistic regression) can later be trained on it
and replace score_pair without changing anything else here.
"""

# ======================================================================
# AI USAGE AND SOURCES (part of Simone)
# ----------------------------------------------------------------------
# Who: The first version (Candidate, score_pair and the texts for the cards) came with Fabio's
#   upload on 6 December 2026, written by Claude in Fabio and Philip's chat. Simone rebuilt and
#   extended the file: stored suggestions (fan-out), double opt-in, friend requests, score_matrix.
# AI used: Claude (Anthropic), in Claude Code (VS Code), December 2026 (finished on 6 December 2026). Claude wrote the code.
# What I asked Claude (roughly): "Build a bidirectional, event-driven top-k (k = 10) recommendation
#   and double opt-in matching system: suggestions written when a student signs up, filters for
#   inactive and blocked students and exposure caps, bounded feeds, pending / accepted / dismissed
#   states and a matches table where each pair is stored only once." After Meli's database was in
#   the repo: "Refactor the matching model on top of the database."
#   Later: "Users should be able to add people from the map as friends; friends after both say yes."
# What I changed / decided: I kept Fabio and Philip's points scoring (score_pair). I decided that
#   'Contact this person' counts as saying yes, and that two students only become friends when both
#   say yes. I asked Claude for a list of acceptance criteria; the tests check them. I did not
#   edit the code by hand.
# Idea comes from: The task description above (top-k suggestions with double opt-in); the points
#   scoring from Fabio and Philip's version; the SQLAlchemy documentation (transactions).
# What it does: Finds the 10 best matches for a student when the profile is saved and shows the
#   two to each other, stores 'Contact' / 'Not interested', and makes them friends when both said
#   yes.
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

import json
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from database.models import (
    AvailabilitySlot,
    Course,
    Goal,
    Interest,
    Language,
    Programme,
    Student,
    SuggestionSource,
    SuggestionState,
    WorkStyleOptions,
    student_availability,
    student_courses,
    student_goals,
    student_interests,
    student_languages,
)
from logic.profiles import DAYS, TIME_SLOTS, WORK_STYLE_LABELS

# (label, maximum points, number of shared items for full points)
CATEGORIES = [
    ("Courses", 30, 3),
    ("Interests", 25, 3),
    ("Availability", 20, 4),
    ("Goals", 15, 2),
    ("Working style", 10, None),
]
CATEGORY_ATTR = {
    "Courses": "courses",
    "Interests": "interests",
    "Availability": "availability",
    "Goals": "goals",
}

K = 10              # suggestions written per new profile, in both directions
FEED_CAP = 30       # max pending suggestions in one student's feed
EXPOSURE_CAP = 25   # max feeds one student can be pending in
MIN_SCORE = 1       # don't suggest someone with nothing in common
MODEL_VERSION = "points-v1"  # stored with each suggestion, to tell models apart later

# SQLAlchemy stores enums by name ("PENDING"), so raw SQL uses these.
PENDING = SuggestionState.PENDING.name
ACCEPTED = SuggestionState.ACCEPTED.name
DISMISSED = SuggestionState.DISMISSED.name

# Avatar colour is picked from the student id, so it never changes.
AVATAR_COLORS = ["#2F5D8A", "#8A3E00", "#6B3E8C", "#00692A", "#9C2B4A", "#3D5A3F", "#5A4A1E", "#1F5F6B"]
DAY_SHORT = {d: d[:3] for d in DAYS}


# ------------------------------------------------------------
# Scoring
# ------------------------------------------------------------

@dataclass
class Candidate:
    """One student as the model sees it. The sets hold option ids from the database."""

    student_id: int
    first_name: str
    last_name: str
    age: int
    semester: int
    exchange_student: bool
    work_style: WorkStyleOptions
    programme_name: str
    study_level: str
    email: str | None = None
    courses: set[int] = field(default_factory=set)
    interests: set[int] = field(default_factory=set)
    languages: set[int] = field(default_factory=set)
    goals: set[int] = field(default_factory=set)
    availability: set[int] = field(default_factory=set)


def load_candidates(db: Session, ids: set[int] | None = None) -> dict[int, Candidate]:
    """Loads students with all their selections (6 queries). `ids` limits which students.

    Selects plain columns instead of ORM objects: building 2,000 Student
    objects is what made this slow.
    """
    # A short IN list is fast; for a long one, loading everything and
    # dropping the rest in Python is faster.
    use_in = ids is not None and len(ids) <= 500
    query = select(
        Student.student_id, Student.first_name, Student.last_name, Student.age, Student.semester,
        Student.exchange_student, Student.work_style, Student.email,
        Programme.programme_name, Programme.study_level,
    ).join(Programme, Student.programme_id == Programme.programme_id)
    if use_in:
        query = query.where(Student.student_id.in_(ids))
    candidates = {
        r.student_id: Candidate(
            student_id=r.student_id,
            first_name=r.first_name,
            last_name=r.last_name,
            age=r.age,
            semester=r.semester,
            exchange_student=r.exchange_student,
            work_style=r.work_style,
            programme_name=r.programme_name,
            study_level=r.study_level.value,
            email=r.email,
        )
        for r in db.execute(query).all()
        if ids is None or r.student_id in ids
    }
    links = {
        "courses": student_courses.c.course_id,
        "interests": student_interests.c.interest_id,
        "languages": student_languages.c.language_id,
        "goals": student_goals.c.goal_id,
        "availability": student_availability.c.slot_id,
    }
    for attr, column in links.items():
        query = select(column.table.c.student_id, column)
        if use_in:
            query = query.where(column.table.c.student_id.in_(ids))
        for student_id, option_id in db.execute(query).all():  # .all() is much faster than row-by-row
            if student_id in candidates:
                getattr(candidates[student_id], attr).add(option_id)
    return candidates


def work_styles_fit(a: WorkStyleOptions, b: WorkStyleOptions) -> bool:
    """True if two working styles fit: the same style, or one of them is 'both'."""
    return a == b or WorkStyleOptions.BOTH in (a, b)


def score_pair(me: Candidate, other: Candidate) -> dict | None:
    """Points per category, or None if the two share no language."""
    if not me.languages & other.languages:
        return None
    breakdown = []
    for label, max_points, full_at in CATEGORIES:
        if label == "Working style":
            points = max_points if work_styles_fit(me.work_style, other.work_style) else 0
        else:
            attr = CATEGORY_ATTR[label]
            shared = len(getattr(me, attr) & getattr(other, attr))
            # e.g. interests: 25 points * (2 shared / 3 needed) = 17 points
            points = round(max_points * min(shared / full_at, 1.0))
        breakdown.append({"category": label, "points": points, "max": max_points})
    return {"score": sum(b["points"] for b in breakdown), "breakdown": breakdown}


def score_matrix(rows: list[Candidate], cols: list[Candidate]) -> tuple[np.ndarray, np.ndarray]:
    """score_pair for every (row, col) pair at once, as matrices.

    Returns (scores, can_talk): integer points 0-100 and whether the two
    share a language (where they don't, score_pair returns None and the
    score here is 0). Shared counts are matrix products; the points per
    category use exactly the formula of score_pair, so both always agree
    (tests/test_clustering.py checks this). Used by the Explore map.
    """
    def one_hot(attr: str) -> tuple[np.ndarray, np.ndarray]:
        """0/1 matrices for one category: one row per student, one column per option."""
        # One row per student, one column per option, 1 where selected.
        # Then (rows @ cols.T)[i, j] = number of options i and j share.
        vocab = {v: i for i, v in enumerate(sorted({x for c in rows + cols for x in getattr(c, attr)}))}

        def encode(people):
            """Matrix with a 1 where a student selected an option."""
            m = np.zeros((len(people), len(vocab)))
            for r, person in enumerate(people):
                for x in getattr(person, attr):
                    m[r, vocab[x]] = 1.0
            return m

        return encode(rows), encode(cols)

    scores = np.zeros((len(rows), len(cols)))
    for label, max_points, full_at in CATEGORIES:
        if label == "Working style":
            # work_styles_fit, vectorized: same style, or one of them likes both.
            a = np.array([p.work_style.name for p in rows], dtype=object)[:, None]
            b = np.array([p.work_style.name for p in cols], dtype=object)[None, :]
            both = WorkStyleOptions.BOTH.name
            scores += np.where((a == b) | (a == both) | (b == both), max_points, 0)
        else:
            a, b = one_hot(CATEGORY_ATTR[label])
            shared = a @ b.T
            # Same operations in the same order as score_pair; numpy and
            # Python both round halves to even.
            scores += np.round(max_points * np.minimum(shared / full_at, 1.0))
    a, b = one_hot("languages")
    can_talk = (a @ b.T) > 0
    return np.where(can_talk, scores, 0).astype(int), can_talk


# ------------------------------------------------------------
# Texts for the match card
# ------------------------------------------------------------

def _plural(n: int, word: str) -> str:
    """Number with a noun, e.g. '1 course' or '3 courses'."""
    return f"{n} {word}" + ("" if n == 1 else "s")


def _reasons(me: Candidate, other: Candidate, names: dict) -> list[str]:
    """Up to 3 short sentences on what the two have in common, most important first."""
    reasons = []
    shared_courses = me.courses & other.courses
    if shared_courses:
        if len(shared_courses) == 1:
            reasons.append(f"You both take {names['courses'][next(iter(shared_courses))]}")
        else:
            reasons.append(f"You share {_plural(len(shared_courses), 'course')} this semester")
    shared_interests = sorted(names["interests"][i] for i in me.interests & other.interests)
    if shared_interests:
        reasons.append("You both like " + _join(shared_interests[:3]))
    shared_goals = sorted(names["goals"][g] for g in me.goals & other.goals)
    if shared_goals:
        reasons.append("Both looking to " + _join([g.lower() for g in shared_goals[:2]]))
    shared_slots = me.availability & other.availability
    if shared_slots:
        days = sorted({names["slots"][s][0] for s in shared_slots}, key=DAYS.index)
        reasons.append("Free at the same time on " + _join([DAY_SHORT[d] for d in days[:3]]))
    if me.work_style == other.work_style and me.work_style != WorkStyleOptions.BOTH:
        reasons.append("Same working style: " + WORK_STYLE_LABELS[me.work_style].lower())
    shared_languages = sorted(names["languages"][l] for l in me.languages & other.languages)
    if shared_languages:
        reasons.append("You can talk in " + _join(shared_languages[:3]))
    return reasons[:3]


def _join(items: list[str]) -> str:
    """Join words like in a sentence: ['a', 'b', 'c'] -> 'a, b and c'."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _availability_text(slot_ids: set[int], names: dict) -> str:
    """Availability as short text, e.g. 'Tue & Thu · lunch break and afternoon'."""
    if not slot_ids:
        return "Not specified"
    slots = [names["slots"][s] for s in slot_ids]
    days = sorted({d for d, _ in slots}, key=DAYS.index)
    times = sorted({t for _, t in slots}, key=TIME_SLOTS.index)
    day_text = _join([DAY_SHORT[d] for d in days]).replace(" and ", " & ")
    return day_text + " · " + _join([t.lower() for t in times])


def _lookup_names(db: Session) -> dict:
    """id -> display name for every option, to turn Candidate sets into text."""
    return {
        "courses": dict(db.execute(select(Course.course_id, Course.course_name)).all()),
        "interests": dict(db.execute(select(Interest.interest_id, Interest.interest_name)).all()),
        "languages": dict(db.execute(select(Language.language_id, Language.language_name)).all()),
        "goals": dict(db.execute(select(Goal.goal_id, Goal.goal_name)).all()),
        "slots": {
            s.slot_id: (s.day, s.time_slot) for s in db.scalars(select(AvailabilitySlot))
        },
    }


def _card(me: Candidate, other: Candidate, result: dict, names: dict) -> dict:
    """Everything the app shows about one suggested or matched student."""
    return {
        "student_id": other.student_id,
        "name": f"{other.first_name} {other.last_name[:1]}.",
        "initials": (other.first_name[:1] + other.last_name[:1]).upper(),
        "color": AVATAR_COLORS[other.student_id % len(AVATAR_COLORS)],
        "age": other.age,
        "programme": f"{other.study_level} · {other.programme_name}",
        "semester": other.semester,
        "exchange_student": other.exchange_student,
        "score": result["score"],
        "breakdown": result["breakdown"],
        "reasons": _reasons(me, other, names),
        "interests": sorted(names["interests"][i] for i in other.interests),
        "goals": sorted(names["goals"][g] for g in other.goals),
        "common_courses": sorted(names["courses"][c] for c in me.courses & other.courses),
        "languages": sorted(names["languages"][l] for l in other.languages),
        "work_style": WORK_STYLE_LABELS[other.work_style],
        "availability": _availability_text(other.availability, names),
    }


# ------------------------------------------------------------
# Candidate generation
# ------------------------------------------------------------

@contextmanager
def _write_transaction(db: Session):
    """Runs the block in a BEGIN IMMEDIATE transaction on `db`.

    Any open transaction of `db` is committed first. The write lock is
    taken before the first read, so another writer can't change the
    rows we read (exposure counts, the other side's answer) before we
    commit. See database/database.py.
    """
    db.commit()
    db.connection(execution_options={"sqlite_immediate": True})
    try:
        yield
    except BaseException:
        db.rollback()
        raise
    db.commit()


def eligible_ids(db: Session, me_id: int) -> set[int]:
    """Students who may be suggested to `me_id` (scoring not applied yet)."""
    rows = db.execute(text("""
        SELECT s.student_id FROM students s
        WHERE s.is_active = 1
          AND s.student_id <> :me
          -- blocked in either direction
          AND NOT EXISTS (SELECT 1 FROM student_blocks b
                          WHERE (b.blocker_id = :me AND b.blocked_id = s.student_id)
                             OR (b.blocker_id = s.student_id AND b.blocked_id = :me))
          -- already matched
          AND NOT EXISTS (SELECT 1 FROM matches m
                          WHERE m.student_a = min(:me, s.student_id)
                            AND m.student_b = max(:me, s.student_id))
          -- one side already accepted or dismissed the other
          AND NOT EXISTS (SELECT 1 FROM suggestions g
                          WHERE g.state <> :pending
                            AND ((g.viewer_id = :me AND g.candidate_id = s.student_id)
                              OR (g.viewer_id = s.student_id AND g.candidate_id = :me)))
          -- exposure cap: feeds (other than mine) this student is pending in
          AND (SELECT count(*) FROM suggestions g
               WHERE g.candidate_id = s.student_id AND g.state = :pending
                 AND g.viewer_id <> :me) < :cap
    """), {"me": me_id, "pending": PENDING, "cap": EXPOSURE_CAP})
    return {r[0] for r in rows}


def top_k(db: Session, me_id: int, k: int = K) -> list[tuple[int, dict]]:
    """The k best eligible students for `me_id`: [(student_id, score result)]."""
    eligible = eligible_ids(db, me_id)
    candidates = load_candidates(db, eligible | {me_id})
    me = candidates.get(me_id)
    if me is None:
        return []
    scored = []
    for cid in eligible:
        result = score_pair(me, candidates[cid])
        if result is not None and result["score"] >= MIN_SCORE:
            scored.append((result, cid))
    # Best score first; the lower id wins a tie so the order is stable.
    scored.sort(key=lambda r: (-r[0]["score"], r[1]))
    return [(cid, result) for result, cid in scored[:k]]


# ------------------------------------------------------------
# Writing suggestions
# ------------------------------------------------------------

def _features(result: dict) -> str:
    """Points per category as JSON, stored with each suggestion as training data for a later ranker."""
    return json.dumps({b["category"]: b["points"] for b in result["breakdown"]})


def _upsert_suggestion(db: Session, viewer: int, candidate: int, score: int, features: str,
                       source: SuggestionSource) -> None:
    """Adds a pending suggestion, or refreshes the score of one that is still pending."""
    db.execute(text("""
        INSERT INTO suggestions
            (viewer_id, candidate_id, score, state, source, features, model_version, created_at, updated_at)
        VALUES (:v, :c, :score, :pending, :source, :features, :model, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        ON CONFLICT (viewer_id, candidate_id) DO UPDATE SET
            score = excluded.score,
            features = excluded.features,
            model_version = excluded.model_version,
            updated_at = CURRENT_TIMESTAMP
        WHERE suggestions.state = :pending
    """), {"v": viewer, "c": candidate, "score": score, "pending": PENDING, "source": source.name,
           "features": features, "model": MODEL_VERSION})


def _trim_feed(db: Session, viewer: int) -> None:
    """Keeps at most FEED_CAP pending suggestions in a feed.

    Kept first: suggestions where the other side already accepted
    (dropping them would make the match impossible), then by score,
    then the newest.
    """
    db.execute(text("""
        DELETE FROM suggestions
        WHERE viewer_id = :v AND state = :pending AND candidate_id IN (
            SELECT s.candidate_id FROM suggestions s
            LEFT JOIN suggestions r ON r.viewer_id = s.candidate_id AND r.candidate_id = s.viewer_id
            WHERE s.viewer_id = :v AND s.state = :pending
            ORDER BY coalesce(r.state = :accepted, 0) DESC, s.score DESC,
                     s.created_at DESC, s.candidate_id
            LIMIT -1 OFFSET :cap)
    """), {"v": viewer, "pending": PENDING, "accepted": ACCEPTED, "cap": FEED_CAP})


def fan_out(db: Session, me_id: int, k: int = K) -> list[int]:
    """Writes `me_id`'s best k suggestions into both feeds. Call after a profile is saved.

    Returns the suggested student ids. All or nothing: on an error no
    suggestion is written (the saved profile is not affected).
    """
    with _write_transaction(db):
        active = db.execute(
            text("SELECT is_active FROM students WHERE student_id = :id"), {"id": me_id}
        ).scalar()
        if not active:
            return []
        neighbours = top_k(db, me_id, k)
        # The exposure cap applies to me as well: after a profile update I
        # am only added to new feeds while I'm pending in < EXPOSURE_CAP.
        exposure = db.execute(text("""
            SELECT count(*) FROM suggestions WHERE candidate_id = :me AND state = :pending
        """), {"me": me_id, "pending": PENDING}).scalar()
        for cid, result in neighbours:
            features = _features(result)
            # They go into my feed (outbound) ...
            _upsert_suggestion(db, me_id, cid, result["score"], features, SuggestionSource.OUTBOUND)
            # ... and I go into theirs (inbound), unless I am already shown too often.
            already_there = db.execute(text("""
                SELECT 1 FROM suggestions WHERE viewer_id = :c AND candidate_id = :me
            """), {"c": cid, "me": me_id}).first() is not None
            if already_there or exposure < EXPOSURE_CAP:
                _upsert_suggestion(db, cid, me_id, result["score"], features, SuggestionSource.INBOUND)
                exposure += not already_there
                _trim_feed(db, cid)
        _trim_feed(db, me_id)
        return [cid for cid, _ in neighbours]


def has_suggestions(db: Session, me_id: int) -> bool:
    """Whether a fan-out ever ran for or reached this student."""
    return db.execute(
        text("SELECT 1 FROM suggestions WHERE viewer_id = :id LIMIT 1"), {"id": me_id}
    ).first() is not None


# ------------------------------------------------------------
# Double opt-in
# ------------------------------------------------------------

class SuggestionNotFound(LookupError):
    """The student is not (or no longer) in the viewer's feed."""


def _can_show(db: Session, viewer: int, candidate: int) -> bool:
    """True if both students are active and neither has blocked the other."""
    return db.execute(text("""
        SELECT 1 FROM students v JOIN students c ON c.student_id = :c
        WHERE v.student_id = :v AND v.is_active = 1 AND c.is_active = 1
          AND NOT EXISTS (SELECT 1 FROM student_blocks b
                          WHERE (b.blocker_id = :v AND b.blocked_id = :c)
                             OR (b.blocker_id = :c AND b.blocked_id = :v))
    """), {"v": viewer, "c": candidate}).first() is not None


def _set_state(db: Session, viewer: int, candidate: int, state: str) -> None:
    """Set the answer (pending / accepted / dismissed) of one direction, viewer -> candidate."""
    db.execute(text("""
        UPDATE suggestions SET state = :state, updated_at = CURRENT_TIMESTAMP
        WHERE viewer_id = :v AND candidate_id = :c
    """), {"state": state, "v": viewer, "c": candidate})


def _accept(db: Session, viewer: int, candidate: int, score: int, features: str) -> bool:
    """Marks viewer -> candidate as accepted; creates the match if the other side
    accepted too. Returns True if a match was created. Runs inside a write transaction."""
    _set_state(db, viewer, candidate, ACCEPTED)
    reverse = db.execute(text("""
        SELECT state FROM suggestions WHERE viewer_id = :c AND candidate_id = :v
    """), {"v": viewer, "c": candidate}).scalar()

    if reverse == ACCEPTED:
        # Both sides said yes. The (min, max) primary key and the
        # CHECK in models.py make sure the pair is stored only once.
        inserted = db.execute(text("""
            INSERT INTO matches (student_a, student_b, score, created_at)
            VALUES (min(:v, :c), max(:v, :c), :score, CURRENT_TIMESTAMP)
            ON CONFLICT (student_a, student_b) DO NOTHING
        """), {"v": viewer, "c": candidate, "score": score})
        return inserted.rowcount == 1

    if reverse is None and _can_show(db, candidate, viewer):
        # The other side's suggestion was trimmed from their feed (or
        # never written). Give them the chance to answer.
        _upsert_suggestion(db, candidate, viewer, score, features, SuggestionSource.RECIPROCAL)
        _trim_feed(db, candidate)
    return False


def respond(db: Session, viewer: int, candidate: int, accept: bool) -> bool:
    """Accepts or dismisses a pending suggestion. Returns True if this created a match.

    Decisions are final: answering a second time changes nothing.
    """
    with _write_transaction(db):
        row = db.execute(text("""
            SELECT state, score, features FROM suggestions
            WHERE viewer_id = :v AND candidate_id = :c
        """), {"v": viewer, "c": candidate}).first()
        if row is None:
            raise SuggestionNotFound(f"Student {candidate} is not in the feed of student {viewer}.")
        if row.state != PENDING:
            return False
        if not accept:
            _set_state(db, viewer, candidate, DISMISSED)
            return False
        return _accept(db, viewer, candidate, row.score, row.features)


# ------------------------------------------------------------
# Friend requests (Explore map and My friends page)
# ------------------------------------------------------------
# A friend request is the same thing as accepting a suggestion: it sets
# my edge me -> other to accepted. Friends = rows in `matches`.

def _ensure_edge(db: Session, viewer: int, candidate: int):
    """Returns viewer -> candidate (state, score, features), creating it as an
    `explore` edge with the current model score if it doesn't exist."""
    row = db.execute(text("""
        SELECT state, score, features FROM suggestions WHERE viewer_id = :v AND candidate_id = :c
    """), {"v": viewer, "c": candidate}).first()
    if row is not None:
        return row
    people = load_candidates(db, {viewer, candidate})
    result = score_pair(people[viewer], people[candidate])
    score = result["score"] if result else 0
    features = _features(result) if result else json.dumps({label: 0 for label, _, _ in CATEGORIES})
    _upsert_suggestion(db, viewer, candidate, score, features, SuggestionSource.EXPLORE)
    return db.execute(text("""
        SELECT state, score, features FROM suggestions WHERE viewer_id = :v AND candidate_id = :c
    """), {"v": viewer, "c": candidate}).first()


def send_request(db: Session, me: int, other: int) -> bool:
    """'Add as friend'. Returns True if this made us friends (they had already said yes).

    Allowed for any active, non-blocked student, also outside my suggestions
    and regardless of the exposure cap, because I asked explicitly. My own
    earlier 'Not interested' is overridden. If the other side said no
    earlier, nothing reveals it: the request just stays 'sent'.
    """
    with _write_transaction(db):
        if me == other or not _can_show(db, me, other):
            raise LookupError("You can't add this student as a friend.")
        row = _ensure_edge(db, me, other)
        if row.state == ACCEPTED:
            return False  # already sent (or already friends)
        return _accept(db, me, other, row.score, row.features)


def answer_request(db: Session, me: int, other: int, accept: bool) -> bool:
    """Accept or decline a friend request from `other`. Returns True if we're now friends."""
    if accept:
        return send_request(db, me, other)
    with _write_transaction(db):
        row = _ensure_edge(db, me, other)
        if row.state == PENDING:
            _set_state(db, me, other, DISMISSED)
        return False


# SQL snippets shared by the queries below; {o} is the other student's id column.
_NOT_BLOCKED = """NOT EXISTS (SELECT 1 FROM student_blocks b
                   WHERE (b.blocker_id = :me AND b.blocked_id = {o})
                      OR (b.blocker_id = {o} AND b.blocked_id = :me))"""
_NOT_FRIENDS = """NOT EXISTS (SELECT 1 FROM matches m
                   WHERE m.student_a = min(:me, {o}) AND m.student_b = max(:me, {o}))"""


def incoming_request_ids(db: Session, me: int) -> list[int]:
    """Students who said yes to me and whom I haven't answered yet, newest first."""
    return [r[0] for r in db.execute(text(f"""
        SELECT g.viewer_id FROM suggestions g
        JOIN students s ON s.student_id = g.viewer_id AND s.is_active = 1
        WHERE g.candidate_id = :me AND g.state = :accepted
          AND NOT EXISTS (SELECT 1 FROM suggestions mine
                          WHERE mine.viewer_id = :me AND mine.candidate_id = g.viewer_id
                            AND mine.state <> :pending)
          AND {_NOT_FRIENDS.format(o="g.viewer_id")}
          AND {_NOT_BLOCKED.format(o="g.viewer_id")}
        ORDER BY g.updated_at DESC, g.viewer_id
    """), {"me": me, "accepted": ACCEPTED, "pending": PENDING})]


def sent_request_ids(db: Session, me: int) -> list[int]:
    """Students I said yes to who are not my friends (yet), newest first."""
    return [r[0] for r in db.execute(text(f"""
        SELECT g.candidate_id FROM suggestions g
        JOIN students s ON s.student_id = g.candidate_id AND s.is_active = 1
        WHERE g.viewer_id = :me AND g.state = :accepted
          AND {_NOT_FRIENDS.format(o="g.candidate_id")}
          AND {_NOT_BLOCKED.format(o="g.candidate_id")}
        ORDER BY g.updated_at DESC, g.candidate_id
    """), {"me": me, "accepted": ACCEPTED})]


def friend_ids(db: Session, me: int) -> list[int]:
    """My friends' ids, newest first. A match row stores me as student_a or student_b."""
    return [r[0] for r in db.execute(text("""
        SELECT CASE WHEN student_a = :me THEN student_b ELSE student_a END
        FROM matches WHERE :me IN (student_a, student_b) ORDER BY created_at DESC
    """), {"me": me})]


def relations(db: Session, me: int) -> dict[int, str]:
    """My relation to other students, for the map: friend / request sent /
    wants to be your friend / suggested. Students not listed: none."""
    status = {}
    for (cid,) in db.execute(text("SELECT candidate_id FROM suggestions WHERE viewer_id = :me AND state = :p"),
                             {"me": me, "p": PENDING}):
        status[cid] = "suggested"
    for sid in incoming_request_ids(db, me):
        status[sid] = "wants to be your friend"
    for sid in sent_request_ids(db, me):
        status[sid] = "request sent"
    for sid in friend_ids(db, me):
        status[sid] = "friend"
    return status


def get_incoming_requests(db: Session, me: int) -> list[dict]:
    """Cards of students waiting for my answer (My friends page)."""
    return _cards_for(db, me, incoming_request_ids(db, me))


def get_sent_requests(db: Session, me: int) -> list[dict]:
    """Cards of students I asked who haven't answered yet."""
    return _cards_for(db, me, sent_request_ids(db, me))


def block(db: Session, blocker: int, blocked: int) -> None:
    """Blocks a student: removes pending suggestions both ways and any match."""
    with _write_transaction(db):
        params = {"a": blocker, "b": blocked}
        db.execute(text("""
            INSERT INTO student_blocks (blocker_id, blocked_id, created_at)
            VALUES (:a, :b, CURRENT_TIMESTAMP) ON CONFLICT DO NOTHING
        """), params)
        db.execute(text("""
            DELETE FROM suggestions WHERE state = :pending
              AND ((viewer_id = :a AND candidate_id = :b) OR (viewer_id = :b AND candidate_id = :a))
        """), {**params, "pending": PENDING})
        db.execute(text("""
            DELETE FROM matches WHERE student_a = min(:a, :b) AND student_b = max(:a, :b)
        """), params)


def set_active(db: Session, student_id: int, active: bool) -> None:
    """Deactivating also removes the student from everyone else's pending feeds."""
    with _write_transaction(db):
        db.execute(text("UPDATE students SET is_active = :a WHERE student_id = :id"),
                   {"a": active, "id": student_id})
        if not active:
            db.execute(text("DELETE FROM suggestions WHERE candidate_id = :id AND state = :pending"),
                       {"id": student_id, "pending": PENDING})
    db.expire_all()  # Student objects already loaded in this session must re-read is_active


# ------------------------------------------------------------
# Reading feeds and matches for the app
# ------------------------------------------------------------

def get_feed(db: Session, me_id: int) -> list[dict]:
    """Open suggestions for `me_id`, best first.

    Includes suggestions `me_id` already accepted that are not a match
    yet (shown as "Request sent"); dismissed ones are left out. Scores
    and reasons are recomputed from the current profiles.
    """
    rows = db.execute(text("""
        SELECT g.candidate_id, g.state FROM suggestions g
        JOIN students s ON s.student_id = g.candidate_id AND s.is_active = 1
        WHERE g.viewer_id = :me AND g.state IN (:pending, :accepted)
          AND NOT EXISTS (SELECT 1 FROM matches m
                          WHERE m.student_a = min(:me, g.candidate_id)
                            AND m.student_b = max(:me, g.candidate_id))
    """), {"me": me_id, "pending": PENDING, "accepted": ACCEPTED}).all()
    if not rows:
        return []
    candidates = load_candidates(db, {me_id} | {r.candidate_id for r in rows})
    me = candidates.get(me_id)
    if me is None:
        return []
    names = _lookup_names(db)

    feed = []
    for r in rows:
        other = candidates.get(r.candidate_id)
        result = score_pair(me, other) if other else None
        if result is None:  # e.g. a language was removed since
            continue
        feed.append({**_card(me, other, result, names), "requested": r.state == ACCEPTED})
    feed.sort(key=lambda m: (-m["score"], m["name"], m["student_id"]))
    return feed


def _cards_for(db: Session, me_id: int, other_ids: list[int], with_email: bool = False) -> list[dict]:
    """Cards for the given students, in the given order. Emails only if asked
    (friends only)."""
    if not other_ids:
        return []
    candidates = load_candidates(db, {me_id} | set(other_ids))
    me = candidates.get(me_id)
    if me is None:
        return []
    names = _lookup_names(db)
    cards = []
    for oid in other_ids:
        other = candidates.get(oid)
        if other is None:
            continue
        result = score_pair(me, other) or {
            "score": 0,
            "breakdown": [{"category": label, "points": 0, "max": m} for label, m, _ in CATEGORIES],
        }
        card = _card(me, other, result, names)
        if with_email:
            card["email"] = other.email
        cards.append(card)
    return cards


def get_cards(db: Session, me_id: int, other_ids: list[int]) -> list[dict]:
    """Cards (score, breakdown, reasons, ...) for any students, without emails.
    Used for the people selected on the Explore map."""
    return _cards_for(db, me_id, other_ids)


def get_matches(db: Session, me_id: int) -> list[dict]:
    """My friends (mutual matches), newest first, with their email."""
    return _cards_for(db, me_id, friend_ids(db, me_id), with_email=True)
