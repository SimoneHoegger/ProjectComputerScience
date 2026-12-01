
# ============================================================
# SEED DATABASE - HSG CONNECT
# ============================================================
# This file inserts the predefined selection options into the
# database.
#
# These options will later be displayed in the student profile
# form, allowing students to select their interests, languages,
# goals and availability.
# ============================================================

from database.database import SessionLocal
from database.models import (
    Interest,
    Language,
    Goal,
    AvailabilitySlot
)


# ------------------------------------------------------------
# 1. DEFINE INTEREST OPTIONS
# ------------------------------------------------------------

interests = [
    "Hiking",
    "Football",
    "Music",
    "Photography",
    "Cooking",
    "Startups",
    "Chess",
    "Skiing",
    "Reading",
    "Gaming",
    "Travel",
    "Volunteering"
]


# ------------------------------------------------------------
# 2. DEFINE LANGUAGE OPTIONS
# ------------------------------------------------------------

languages = [
    "English",
    "German",
    "French",
    "Italian",
    "Spanish",
    "Mandarin"
]


# ------------------------------------------------------------
# 3. DEFINE GOAL OPTIONS
# ------------------------------------------------------------

goals = [
    "Study together",
    "Grab a coffee",
    "Do sport",
    "Go out",
    "Language exchange",
    "Group projects"
]


# ------------------------------------------------------------
# 4. DEFINE AVAILABILITY OPTIONS
# ------------------------------------------------------------

days = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday"
]

time_slots = [
    "Morning",
    "Lunch break",
    "Afternoon",
    "Evening"
]


# ------------------------------------------------------------
# 5. INSERT OPTIONS INTO THE DATABASE
# ------------------------------------------------------------

# Open a database session.
# The session allows us to add and retrieve database records.
db = SessionLocal()

try:

    # Insert interests if they do not already exist.
    for interest_name in interests:
        existing_interest = db.query(Interest).filter_by(
            interest_name=interest_name
        ).first()

        if existing_interest is None:
            db.add(Interest(interest_name=interest_name))


    # Insert languages if they do not already exist.
    for language_name in languages:
        existing_language = db.query(Language).filter_by(
            language_name=language_name
        ).first()

        if existing_language is None:
            db.add(Language(language_name=language_name))


    # Insert goals if they do not already exist.
    for goal_name in goals:
        existing_goal = db.query(Goal).filter_by(
            goal_name=goal_name
        ).first()

        if existing_goal is None:
            db.add(Goal(goal_name=goal_name))


    # Insert all combinations of days and time slots.
    for day in days:
        for time_slot in time_slots:

            existing_slot = db.query(AvailabilitySlot).filter_by(
                day=day,
                time_slot=time_slot
            ).first()

            if existing_slot is None:
                db.add(
                    AvailabilitySlot(
                        day=day,
                        time_slot=time_slot
                    )
                )


    # Save all new records to the database.
    db.commit()

    print("HSG Connect selection options inserted successfully!")


except Exception:

    # Undo all changes if an error occurs.
    db.rollback()
    raise


finally:

    # Always close the database session when finished.
    db.close()
