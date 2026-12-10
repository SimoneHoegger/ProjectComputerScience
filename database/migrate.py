# ============================================================
# SCHEMA MIGRATION - HSG CONNECT
# ============================================================
# Brings an existing hsg_connect.db up to date with models.py
# without deleting any data.
#
# Changes handled here:
# - students.email (added so a Google login can be linked to
#   exactly one student profile), plus a unique index on it.
# - students.is_active (inactive students are not suggested).
# - new tables (contact_requests, student_blocks, suggestions,
#   matches) are created by create_all.
#
# Safe to run any number of times. The app runs it on start.
# Run manually with:  python -m database.migrate
# ============================================================

# ======================================================================
# AI USAGE AND SOURCES (part of Fabio Schmid and Philip, written down for our group)
# ----------------------------------------------------------------------
# Who: The first version came with Fabio's upload on 6 December 2026. Simone later added the
#   is_active column and new tables.
# AI used: Claude (Anthropic) wrote this code for us, 4 to 6 December 2026. (first version)
# What we asked Claude (roughly): "Connect the Streamlit app to the existing database instead of
#   profiles.json"
# What we changed: Nothing.
# Idea comes from: Claude's suggestion to update the existing database, so the profiles Meli made
#   are kept.
# What it does: Adds what the app needs to the existing database (for example the email for the
#   Google login) without deleting anything.
# These notes were written with Claude's help on 10 December 2026 and checked by us.
# ======================================================================

from sqlalchemy import inspect, text

from database.database import Base, engine
from database import models  # noqa: F401  (registers all tables)


def migrate(target_engine=engine):
    """Add missing tables and columns to the database. Safe to run many times."""
    # Create any table that does not exist yet.
    Base.metadata.create_all(bind=target_engine)

    columns = {c["name"] for c in inspect(target_engine).get_columns("students")}

    with target_engine.begin() as conn:
        if "email" not in columns:
            conn.execute(text("ALTER TABLE students ADD COLUMN email VARCHAR"))
        # --- AI NOTE (Simone) ------------------------------------------------
        # AI used: Claude (Anthropic), in Claude Code (VS Code), 6 December 2026 (Simone's part of this file: is_active).
        # What I asked Claude (roughly): part of "Refactor the matching model on top of the database".
        # What it does: Adds the is_active column to an existing database.
        # ----------------------------------------------------------------------

        if "is_active" not in columns:
            conn.execute(text(
                "ALTER TABLE students ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"
            ))

        # SQLite allows several NULLs in a unique index, so all
        # synthetic profiles (without email) stay valid.
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_students_email ON students (email)"
        ))


if __name__ == "__main__":
    migrate()
    print("HSG Connect database schema is up to date.")
