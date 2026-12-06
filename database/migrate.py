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

from sqlalchemy import inspect, text

from database.database import Base, engine
from database import models  # noqa: F401  (registers all tables)


def migrate(target_engine=engine):
    # Create any table that does not exist yet.
    Base.metadata.create_all(bind=target_engine)

    columns = {c["name"] for c in inspect(target_engine).get_columns("students")}

    with target_engine.begin() as conn:
        if "email" not in columns:
            conn.execute(text("ALTER TABLE students ADD COLUMN email VARCHAR"))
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
