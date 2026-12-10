# Tests for the Explore map (logic/clustering.py). The map is built from
# the matching model's scores, so the main check is that score_matrix and
# score_pair agree. Most tests use the fast projector; one runs t-SNE.

# ======================================================================
# AI USAGE AND SOURCES (part of Simone)
# ----------------------------------------------------------------------
# Who: Simone, 6 December 2026.
# AI used: Claude (Anthropic), in Claude Code (VS Code). Claude wrote the tests together with the code they check.
# What I asked Claude (roughly): "Add a page with a visualisation of the clustering where users
#   can find other people", based on our matching model instead of PCA.
# What I changed / decided: I asked for acceptance criteria and ran the tests (python -m pytest).
#   I did not edit the code by hand.
# Idea comes from: Claude, based on the acceptance criteria.
# What it does: Automatic checks of the Explore map (groups, positions, privacy).
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

import random
import shutil

import numpy as np
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from database.database import DATABASE_PATH
from database.migrate import migrate
from logic.clustering import (
    GROUP_COUNTS, LayoutService, active_ids, compute_layout, map_points, place_new, active_candidates,
    similar_to_me,
)
from logic.matching import block, fan_out, load_candidates, score_matrix, score_pair, send_request, set_active
from logic.profiles import save_profile
from tests.conftest import PROFILE, reset_to_generated_students


@pytest.fixture(scope="module")
def base_file(tmp_path_factory):
    """A migrated copy with only the 2,000 generated students, shared by this module."""
    path = tmp_path_factory.mktemp("map") / "base.db"
    shutil.copy(DATABASE_PATH, path)
    engine = create_engine(f"sqlite:///{path}")
    migrate(engine)
    reset_to_generated_students(engine)
    engine.dispose()
    return path


@pytest.fixture(scope="module")
def layout(base_file):
    """One fast map of the base database, shared by the tests in this file."""
    engine = create_engine(f"sqlite:///{base_file}")
    with sessionmaker(bind=engine)() as db:
        result = compute_layout(db, projector="fast")
    engine.dispose()
    return result


@pytest.fixture
def engine(base_file, tmp_path):
    """Each test gets its own copy of the module's base database."""
    path = tmp_path / "test.db"
    shutil.copy(base_file, path)
    engine = create_engine(f"sqlite:///{path}")
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    """A database session on this test's copy."""
    with sessionmaker(bind=engine)() as session:
        yield session


def add_student(db, email, **changes):
    """Save a test profile (PROFILE plus `changes`) and return the student id."""
    return save_profile(db, email, {**PROFILE, **changes}).student_id


# ---------- The map is the model (AC2b) ----------

def test_score_matrix_equals_score_pair(db):
    """score_matrix gives exactly the same score as score_pair, also for students without a shared
    language."""
    loner = add_student(db, "loner@student.unisg.ch", languages=["Klingon"])
    people = load_candidates(db)
    ids = sorted(people)
    rng = random.Random(7)
    pairs = [tuple(rng.sample(ids, 2)) for _ in range(2000)] + [(loner, ids[0]), (ids[5], loner)]
    rows = sorted({a for a, _ in pairs})
    cols = sorted({b for _, b in pairs})
    scores, can_talk = score_matrix([people[i] for i in rows], [people[i] for i in cols])
    r, c = {sid: i for i, sid in enumerate(rows)}, {sid: i for i, sid in enumerate(cols)}
    for a, b in pairs:
        expected = score_pair(people[a], people[b])
        if expected is None:
            assert not can_talk[r[a], c[b]] and scores[r[a], c[b]] == 0
        else:
            assert can_talk[r[a], c[b]] and scores[r[a], c[b]] == expected["score"], (a, b)
    assert not can_talk[r[loner], c[ids[0]]]  # the language gate was exercised


# ---------- Groups and layout (AC1, AC2) ----------

def test_every_active_student_has_a_place_and_a_group(layout, db):
    """Every active student has a position and a group; the 5 to 9 groups have distinct names."""
    assert set(layout.ids) == active_ids(db)
    assert layout.xy.shape == (len(layout.ids), 2) and np.isfinite(layout.xy).all()
    assert len(layout.group) == len(layout.ids)
    assert min(GROUP_COUNTS) <= len(layout.groups) <= max(GROUP_COUNTS)
    assert sum(g["size"] for g in layout.groups) == len(layout.ids)
    names = [g["name"] for g in layout.groups]
    assert all(names) and len(set(names)) == len(names)
    assert all(0 <= g["avg_score"] <= 100 for g in layout.groups)


def test_groups_match_better_inside_than_between(layout, db):
    """Students in the same group match better with each other than with students of other groups."""
    people = load_candidates(db)
    sample = layout.ids[::4]  # 500 students keep this quick
    scores, _ = score_matrix([people[i] for i in sample], [people[i] for i in sample])
    groups = np.array([layout.group[layout.index[i]] for i in sample])
    same = groups[:, None] == groups[None, :]
    np.fill_diagonal(same, False)
    different = groups[:, None] != groups[None, :]
    assert scores[same].mean() > scores[different].mean() + 5


def test_full_tsne_layout(base_file):
    """The real t-SNE map can be computed for all 2,000 students."""
    engine = create_engine(f"sqlite:///{base_file}")
    with sessionmaker(bind=engine)() as db:
        result = compute_layout(db, projector="tsne")
    engine.dispose()
    assert result.projector == "tsne"
    assert result.xy.shape == (2000, 2) and np.isfinite(result.xy).all()


# ---------- Page data (AC1, AC4, AC5) ----------

def test_map_points_statuses_scores_and_privacy(layout, db):
    """The map data shows my relation to each student and the model score, contains no emails, and
    leaves out inactive and blocked students."""
    me = add_student(db, "me@student.unisg.ch")
    suggested = fan_out(db, me)
    sent, friend, gone_inactive, gone_blocked = [i for i in layout.ids if i not in suggested][:4]
    asks_me = suggested[0]
    send_request(db, me, sent)
    send_request(db, asks_me, me)
    send_request(db, me, friend)
    send_request(db, friend, me)
    set_active(db, gone_inactive, False)
    block(db, gone_blocked, me)

    points = map_points(db, layout, me).set_index("student_id")
    assert "email" not in points.columns
    assert points.loc[me, "status"] == "you"
    assert points.loc[sent, "status"] == "request sent"
    assert points.loc[asks_me, "status"] == "wants to be your friend"
    assert points.loc[friend, "status"] == "friend"
    assert points.loc[suggested[1], "status"] == "suggested"
    assert gone_inactive not in points.index and gone_blocked not in points.index

    people = load_candidates(db)
    for sid in layout.ids[:200]:
        if sid in points.index:
            assert points.loc[sid, "score"] == score_pair(people[me], people[sid])["score"]


def test_new_student_is_placed_next_to_best_matches_without_recompute(layout, db):
    """A new student is placed inside the map next to their best matches, without computing a new map."""
    me = add_student(db, "new@student.unisg.ch")
    candidates = active_candidates(db)
    placed = place_new(layout, candidates)
    assert set(placed) == {me}
    x, y, group = placed[me]
    lo, hi = layout.xy.min(axis=0), layout.xy.max(axis=0)
    assert lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]

    best = similar_to_me(db, me, n=10)
    best_groups = [int(layout.group[layout.index[i]]) for i in best]
    assert group in best_groups
    centre = layout.xy[[layout.index[i] for i in best]].mean(axis=0)
    assert np.hypot(x - centre[0], y - centre[1]) < 0.05 * np.ptp(layout.xy, axis=0).max()


def test_similar_to_me_is_the_model_ranking(db):
    """'Find people like me' returns exactly the model's top 20."""
    me = add_student(db, "me@student.unisg.ch")
    people = load_candidates(db)
    ranked = sorted((-score_pair(people[me], p)["score"], sid) for sid, p in people.items()
                    if sid != me and score_pair(people[me], p) is not None)
    assert similar_to_me(db, me, n=20) == [sid for _, sid in ranked[:20]]


# ---------- Background computation (AC3, AC4) ----------

def test_layout_service_recomputes_in_background_only_when_stale(engine, db):
    """The map is recomputed in the background only once enough students are new; the old map is served
    meanwhile."""
    service = LayoutService(sessionmaker(bind=engine), projector="fast", stale_fraction=0.0005)
    assert service.current() is None
    service.start()
    first = service.wait(120)
    assert first is not None and len(first.ids) == 2000
    assert service.refresh_if_stale(db) is False  # nothing new

    add_student(db, "a@student.unisg.ch")
    add_student(db, "b@student.unisg.ch")  # 2 of 2,002 > 0.05 %
    assert service.refresh_if_stale(db) is True
    assert service.current() is first          # old map served meanwhile
    second = service.wait(120)
    assert second is not first and len(second.ids) == 2002
