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

# ======================================================================
# AI USAGE AND SOURCES (part of Simone)
# ----------------------------------------------------------------------
# Who: Simone, 6 December 2026.
# AI used: Claude (Anthropic), in Claude Code (VS Code). Claude wrote the code.
# What I asked Claude (roughly): "Build a bidirectional, event-driven top-k (k = 10) recommendation
#   and double opt-in matching system: suggestions written when a student signs up, filters for
#   inactive and blocked students and exposure caps, bounded feeds, pending / accepted / dismissed
#   states and a matches table where each pair is stored only once." After Meli's database was in
#   the repo: "Refactor the matching model on top of the database."
#   Claude suggested this script as part of that work.
# What I changed / decided: I kept it as a development tool. I did not edit the code by hand.
# Idea comes from: Claude
# What it does: Lets the 2,000 generated students answer their suggestions, so matches can be
#   tried out without other real users.
# These notes were written with Claude's help on 10 December 2026 and checked by Simone.
# ======================================================================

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
    """Let the generated students answer their open suggestions, like clicks in the app.

    Returns how many were accepted, dismissed and how many new matches were made.
    `seed` makes the result repeatable.
    """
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
