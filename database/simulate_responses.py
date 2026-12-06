# ============================================================
# SIMULATE ANSWERS OF THE TEST PROFILES - HSG CONNECT (dev only)
# ============================================================
# The 2,000 generated students never log in, so they never click
# "Contact this person". Without this script no real user can get
# a match while testing.
#
# For every open suggestion in the feed of a generated student
# (a student without email), the generated student answers:
# accept with a probability that grows with the match score,
# otherwise dismiss. Answers go through logic.matching.respond,
# exactly like clicks in the app, so matches are created when the
# real user has accepted too (now or later).
#
# The answers are also labelled examples for training a ranker.
#
# Run:  python -m database.simulate_responses [--seed 1]
# Uses the database from database/database.py (or HSG_CONNECT_DB).
# ============================================================

import argparse
import random

from sqlalchemy import text
from sqlalchemy.orm import Session

from database.database import SessionLocal
from database.migrate import migrate
from logic.matching import PENDING, respond


def accept_probability(score: int) -> float:
    """20 % at score 0, rising to 90 % at score 100."""
    return 0.2 + 0.7 * max(0, min(score, 100)) / 100


def simulate(db: Session, seed: int | None = None) -> dict:
    rng = random.Random(seed)
    counts = {"accepted": 0, "dismissed": 0, "matches": 0}
    open_suggestions = db.execute(text("""
        SELECT g.viewer_id, g.candidate_id, g.score
        FROM suggestions g JOIN students s ON s.student_id = g.viewer_id
        WHERE s.email IS NULL AND g.state = :pending
        ORDER BY g.viewer_id, g.candidate_id
    """), {"pending": PENDING}).all()
    for viewer, candidate, score in open_suggestions:
        accept = rng.random() < accept_probability(score)
        if respond(db, viewer, candidate, accept):
            counts["matches"] += 1
        counts["accepted" if accept else "dismissed"] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=None, help="for repeatable results")
    args = parser.parse_args()
    migrate()
    with SessionLocal() as session:
        c = simulate(session, args.seed)
    print(f"Test profiles answered: {c['accepted']} accepted, {c['dismissed']} dismissed. "
          f"New matches: {c['matches']}.")
