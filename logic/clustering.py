"""The Explore map: groups of students and a 2D map, built from the
matching model itself.

There is no separate feature space. For every pair of active students
the model's match score (score_pair, 0-100 points) is computed with
score_matrix, and

  - closeness between two students = score / 100
  - distance between two students  = 1 - score / 100
    (1 for students without a shared language)

Groups: spectral clustering on the closeness (K-means on the leading
eigenvectors of the closeness graph), for 5 to 9 groups; the number with
the best silhouette score is kept. Each group is named
after the interests, goals and courses that are much more common in it
than among all students.

Map: t-SNE on the distances, so students the model would match well end
up close together. t-SNE takes about 40 s for 2,000 students, so the map
is computed in a background thread (LayoutService) and kept in memory.
Students who join later are placed at once next to the students the
model scores highest with them (place_new). Once more than 5 % of the
students are new, the map is recomputed in the background.

HSG_CONNECT_MAP=fast uses a spectral embedding of the same scores
instead of t-SNE (about 1 s). Meant for tests and development.

Suggestions are not affected by any of this; see logic/matching.py.
"""

# ======================================================================
# AI USAGE AND SOURCES (part of Simone)
# ----------------------------------------------------------------------
# Who: Simone, 6 December 2026. The whole file is new.
# AI used: Claude (Anthropic), in Claude Code (VS Code). Claude wrote the code.
# What I asked Claude (roughly): "Add a different page where users can see the visualisations of
#   the clustering and can interact with it to find other people." Claude's first plan used PCA;
#   I asked: "Generate the visualisation based on the actual model we used instead of PCA."
# What I changed / decided: The map and the groups are built from the match scores of our model
#   (no PCA). t-SNE, computed in the background when the server starts and kept in memory.
#   I did not edit the code by hand.
# Idea comes from: scikit-learn documentation (spectral clustering, t-SNE, silhouette score).
# What it does: Puts students into groups and places them on a 2D map, so that students our
#   model would match well are close together. Used by the Explore map page in app.py.
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

import logging
import math
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np
import pandas as pd

# Without this, scikit-learn (joblib) starts a subprocess on Windows to count
# physical CPU cores the first time K-means runs, which takes about 4 s.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))

from sklearn.cluster import KMeans  # noqa: E402  (must come after the line above)
from sklearn.manifold import TSNE, spectral_embedding  # noqa: E402
from sklearn.metrics import silhouette_score  # noqa: E402
from sqlalchemy import text
from sqlalchemy.orm import Session

from logic.matching import Candidate, _lookup_names, load_candidates, relations, score_matrix

GROUP_COUNTS = range(5, 10)    # try 5 to 9 groups
NAME_ITEMS = 3                 # items in a group name
NAME_MIN_SHARE = 0.3           # an item must be shared by >= 30 % of the group
NEIGHBOURS = 10                # used to place students who joined later
STALE_FRACTION = 0.05          # recompute once > 5 % of students are new


@dataclass
class Layout:
    """One computed map. Row i of xy and group belongs to student ids[i]."""

    ids: list[int]                 # students on the map, row order
    xy: np.ndarray                 # (n, 2) positions
    group: np.ndarray              # (n,) group index per student
    groups: list[dict]             # per group: id, name, size, avg_score
    projector: str                 # "tsne" or "fast"
    seconds: float                 # how long the computation took
    computed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        """Build the lookup student id -> row number."""
        self.index = {sid: i for i, sid in enumerate(self.ids)}


# ------------------------------------------------------------
# Building the map
# ------------------------------------------------------------

def active_ids(db: Session) -> set[int]:
    """Ids of all active students (only they are on the map)."""
    return {r[0] for r in db.execute(text("SELECT student_id FROM students WHERE is_active = 1"))}


def active_candidates(db: Session) -> dict[int, Candidate]:
    """All active students, loaded with their selections for the model."""
    return load_candidates(db, active_ids(db))


def _closeness_and_distance(people: list[Candidate]) -> tuple[np.ndarray, np.ndarray]:
    """n x n matrices from the model scores: closeness for clustering, distance for t-SNE."""
    scores, can_talk = score_matrix(people, people)
    closeness = scores / 100.0               # 0 where no shared language
    np.fill_diagonal(closeness, 1.0)         # everyone is fully close to themselves
    distance = np.where(can_talk, 1.0 - closeness, 1.0)
    np.fill_diagonal(distance, 0.0)
    return closeness, distance


def _spectral_coordinates(closeness: np.ndarray) -> np.ndarray:
    """Leading eigenvectors of the closeness graph (what spectral clustering
    uses). Computed once and shared by all group counts and the fast map."""
    return spectral_embedding(closeness, n_components=max(GROUP_COUNTS), drop_first=False, random_state=0)


def _find_groups(coords: np.ndarray, distance: np.ndarray) -> np.ndarray:
    """Spectral clustering: K-means on the first k spectral coordinates, for
    each k in GROUP_COUNTS; keeps the k with the best silhouette score."""
    n = len(coords)
    if n < 3:
        return np.zeros(n, dtype=int)
    best_labels, best_quality = None, -math.inf
    for k in GROUP_COUNTS:
        if k >= n:
            break
        labels = KMeans(k, n_init=10, random_state=0).fit_predict(coords[:, :k])
        if len(set(labels)) < 2:  # silhouette needs at least 2 groups
            continue
        # Silhouette: how much closer students are to their own group than to
        # the nearest other group (-1 to 1, higher is better).
        quality = silhouette_score(distance, labels, metric="precomputed")
        if quality > best_quality:
            best_labels, best_quality = labels, quality
    return best_labels if best_labels is not None else np.zeros(n, dtype=int)


def _project(coords: np.ndarray, distance: np.ndarray, projector: str) -> np.ndarray:
    """2D positions: t-SNE on the model distances, or the fast spectral shortcut."""
    n = len(distance)
    if n < 3:
        return np.zeros((n, 2))
    if projector == "fast":
        return coords[:, 1:3]   # first two non-trivial spectral coordinates
    return TSNE(2, metric="precomputed", init="random", random_state=0,
                perplexity=min(30.0, (n - 1) / 3)).fit_transform(distance)


def _name_groups(people: list[Candidate], labels: np.ndarray, closeness: np.ndarray, names: dict) -> list[dict]:
    """Name = the items whose share in the group is highest compared to all students."""
    kinds = [("interests", "interests"), ("goals", "goals"), ("courses", "courses")]
    n = len(people)
    # How many students overall have each item (to compare the groups against).
    overall = {}
    for attr, _ in kinds:
        for p in people:
            for item in getattr(p, attr):
                overall[(attr, item)] = overall.get((attr, item), 0) + 1

    groups, used = [], set()
    for g in sorted(set(labels.tolist())):
        members = [p for p, label in zip(people, labels) if label == g]
        counts = {}
        for attr, _ in kinds:
            for p in members:
                for item in getattr(p, attr):
                    counts[(attr, item)] = counts.get((attr, item), 0) + 1
        # Rank items by "lift": share in this group / share among all students.
        ranked = sorted(
            (key for key, c in counts.items() if c / len(members) >= NAME_MIN_SHARE),
            key=lambda key: (-(counts[key] / len(members)) / (overall[key] / n), -counts[key], key),
        )
        words = [names[attr][item] for attr, item in ranked]
        name = " · ".join(words[:NAME_ITEMS]) or f"Group {g + 1}"
        extra = NAME_ITEMS
        while name in used and extra < len(words):   # keep names distinct
            extra += 1
            name = " · ".join(words[:extra])
        if name in used:
            name = f"{name} ({g + 1})"
        used.add(name)

        # Average model score between members (diagonal of 1s left out).
        idx = np.flatnonzero(labels == g)
        block = closeness[np.ix_(idx, idx)]
        pairs = len(idx) * (len(idx) - 1)
        avg = float((block.sum() - len(idx)) / pairs * 100) if pairs else 0.0
        groups.append({"id": int(g), "name": name, "size": len(members), "avg_score": round(avg, 1)})
    return groups


def compute_layout(db: Session, projector: str | None = None) -> Layout:
    """Groups and 2D map of all active students, from the model's match scores."""
    projector = projector or os.environ.get("HSG_CONNECT_MAP", "tsne")
    # Steps: scores -> closeness/distance -> spectral coordinates -> groups
    # -> 2D positions -> group names.
    started = time.perf_counter()
    candidates = active_candidates(db)
    ids = sorted(candidates)
    people = [candidates[i] for i in ids]
    closeness, distance = _closeness_and_distance(people)
    if len(people) >= 3:
        coords = _spectral_coordinates(closeness)
    else:
        coords = np.zeros((len(people), max(GROUP_COUNTS)))
    labels = _find_groups(coords, distance)
    xy = _project(coords, distance, projector)
    groups = _name_groups(people, labels, closeness, _lookup_names(db))
    return Layout(ids=ids, xy=np.asarray(xy, dtype=float), group=np.asarray(labels, dtype=int),
                  groups=groups, projector=projector, seconds=time.perf_counter() - started)


def place_new(layout: Layout, candidates: dict[int, Candidate]) -> dict[int, tuple[float, float, int]]:
    """Positions for students who are not on the map yet: next to the
    NEIGHBOURS students the model scores highest with them. Their group is
    the one with the highest total score among those neighbours."""
    new = [candidates[i] for i in sorted(candidates) if i not in layout.index]
    on_map = [sid for sid in layout.ids if sid in candidates]
    if not new or not on_map:
        return {}
    rows = np.array([layout.index[sid] for sid in on_map])
    scores, _ = score_matrix(new, [candidates[sid] for sid in on_map])
    span = float(np.ptp(layout.xy, axis=0).max()) or 1.0
    placed = {}
    for i, person in enumerate(new):
        top = np.argsort(-scores[i], kind="stable")[:NEIGHBOURS]  # best-scoring students on the map
        neighbours = rows[top]
        x, y = layout.xy[neighbours].mean(axis=0)
        # small fixed offset so new students don't sit exactly on top of each other
        angle = person.student_id * 2.399963  # golden angle, spreads them evenly
        x += math.cos(angle) * span * 0.01
        y += math.sin(angle) * span * 0.01
        totals = {}
        for row, s in zip(neighbours, scores[i][top]):
            g = int(layout.group[row])
            totals[g] = totals.get(g, 0) + int(s)
        group = max(sorted(totals), key=lambda g: totals[g])
        placed[person.student_id] = (float(x), float(y), group)
    return placed


# ------------------------------------------------------------
# Data for the page
# ------------------------------------------------------------

def _blocked_with(db: Session, me_id: int) -> set[int]:
    """Students I blocked or who blocked me; they are hidden from each other on the map."""
    return {r[0] for r in db.execute(text("""
        SELECT CASE WHEN blocker_id = :me THEN blocked_id ELSE blocker_id END
        FROM student_blocks WHERE :me IN (blocker_id, blocked_id)
    """), {"me": me_id})}


def map_points(db: Session, layout: Layout, me_id: int) -> pd.DataFrame:
    """One row per active, non-blocked student, for the chart and the lists.
    Contains no emails."""
    candidates = active_candidates(db)
    for sid in _blocked_with(db, me_id):
        candidates.pop(sid, None)
    me = candidates.get(me_id)
    if me is None:
        return pd.DataFrame()

    placed = place_new(layout, candidates)  # students who joined after the map was built
    ids = sorted(candidates)
    people = [candidates[i] for i in ids]
    scores, can_talk = score_matrix([me], people)  # my score with everyone, one row
    status = relations(db, me_id)                  # friend / request sent / ...
    names = _lookup_names(db)
    group_names = {g["id"]: g["name"] for g in layout.groups}

    records = []
    for col, sid in enumerate(ids):
        p = candidates[sid]
        if sid in layout.index:
            row = layout.index[sid]
            x, y, group = float(layout.xy[row, 0]), float(layout.xy[row, 1]), int(layout.group[row])
        else:
            x, y, group = placed[sid]
        interests = sorted(names["interests"][i] for i in p.interests)
        talk = bool(can_talk[0, col])
        records.append({
            "student_id": sid,
            "x": x,
            "y": y,
            "group": group,
            "group_name": group_names.get(group, f"Group {group + 1}"),
            "name": f"{p.first_name} {p.last_name[:1]}.",
            "programme": f"{p.study_level} · {p.programme_name}",
            "study_level": p.study_level,
            "interests": interests,
            "interest_text": ", ".join(interests[:3]),
            "score": int(scores[0, col]) if talk and sid != me_id else None,
            "can_talk": talk,
            "status": "you" if sid == me_id else status.get(sid, "none"),
        })
    return pd.DataFrame.from_records(records)


def similar_to_me(db: Session, me_id: int, n: int = 20) -> list[int]:
    """The n students the model scores highest with me (exactly the model's ranking)."""
    candidates = active_candidates(db)
    me = candidates.get(me_id)
    if me is None:
        return []
    blocked = _blocked_with(db, me_id)
    others = [c for sid, c in sorted(candidates.items()) if sid != me_id and sid not in blocked]
    if not others:
        return []
    scores, can_talk = score_matrix([me], others)
    ranked = sorted((-int(s), c.student_id) for s, t, c in zip(scores[0], can_talk[0], others) if t)
    return [sid for _, sid in ranked[:n]]


# ------------------------------------------------------------
# Background computation
# ------------------------------------------------------------

class LayoutService:
    """Keeps the current map in memory and recomputes it in a background thread.

    current() never waits: it returns the latest map, or None while the
    first one is being computed.
    """

    def __init__(self, session_factory, projector: str | None = None, stale_fraction: float = STALE_FRACTION):
        """Set up the service. Nothing is computed until start() is called."""
        self._session_factory = session_factory
        self._projector = projector
        self._stale_fraction = stale_fraction
        self._layout: Layout | None = None
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.error: Exception | None = None

    def current(self) -> Layout | None:
        """The latest map, or None while the first one is being computed. Never waits."""
        # Swapping self._layout is atomic, so readers never see half a map.
        return self._layout

    def computing(self) -> bool:
        """True while a background computation is running."""
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Starts a background computation unless one is already running."""
        with self._lock:
            if self.computing():
                return
            self._thread = threading.Thread(target=self._run, name="explore-map", daemon=True)
            self._thread.start()

    def wait(self, timeout: float | None = None) -> Layout | None:
        """Wait until the running computation ends (used by tests) and return the map."""
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        return self._layout

    def refresh_if_stale(self, db: Session) -> bool:
        """Starts a recompute once more than STALE_FRACTION of active students
        are not on the map. Returns True if one was started."""
        layout = self._layout
        if layout is None:
            self.start()
            return True
        active = active_ids(db)
        new = len(active - set(layout.index))
        if active and new > self._stale_fraction * len(active):
            self.start()
            return True
        return False

    def _run(self) -> None:
        """Compute the map in the background thread with its own session; on an error keep the old map."""
        try:
            with self._session_factory() as db:
                layout = compute_layout(db, self._projector)
            self._layout = layout
            self.error = None
            logging.info("Explore map computed in %.1f s (%d students, %d groups, %s)",
                         layout.seconds, len(layout.ids), len(layout.groups), layout.projector)
        except Exception as e:  # keep serving the previous map
            self.error = e
            logging.exception("Computing the Explore map failed")
