# ############################################################
# This file inserts the predefined selection options into the database
#
# These options will later be displayed in the student profile form, allowing students to select their:
# - interests
# - languages
# - goals
# - availability
#
# The script checks whether each option already exists before inserting it.
# This prevents duplicate entries when the script is run more than once.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me add the options that
#   students can choose from when creating their profiles.
# My contribution: Defined the available options for each
#   category. For example, students can choose from 12 interests,
#   6 languages and 6 personal goals. I also defined 28 availability
#   options by combining 7 days with 4 time periods.
# What it does: Saves the predefined options such as interests, languages,
#   goals and availability options into the database. It checks
#   whether each option already exists before adding it, so
#   running the script again does not create duplicates.
# ----------------------------------------------------------------------

# Import the function that opens a connection to the database
from database.database import SessionLocal

# Import the database tables in which the selection options are stored
from database.models import (
    Interest,
    Language,
    Goal,
    AvailabilitySlot
)


# ------------------------------------------------------------
# DEFINE INTEREST OPTIONS
# ------------------------------------------------------------
# These are the interests students can choose from when creating their profiles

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
# DEFINE LANGUAGE OPTIONS
# ------------------------------------------------------------
# These are the languages students can select to indicate which languages they speak

languages = [
    "English",
    "German",
    "French",
    "Italian",
    "Spanish",
    "Mandarin"
]


# ------------------------------------------------------------
# DEFINE GOAL OPTIONS
# ------------------------------------------------------------
# These options describe why students are looking to connect with other students

goals = [
    "Study together",
    "Grab a coffee",
    "Do sport",
    "Go out",
    "Language exchange",
    "Group projects"
]


# ------------------------------------------------------------
# DEFINE AVAILABILITY OPTIONS
# ------------------------------------------------------------
# Students can indicate when they are available to meet
#
# Every weekday is combined with every time period below
# This creates 28 possible combinations in total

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
# INSERT OPTIONS INTO THE DATABASE
# ------------------------------------------------------------

# Open a database session
# The session allows us to add and retrieve database records
db = SessionLocal()

try:

    # Insert interests if they do not already exist
    for interest_name in interests:
        existing_interest = db.query(Interest).filter_by(
            interest_name=interest_name
        ).first()

        if existing_interest is None:
            db.add(Interest(interest_name=interest_name))


    # Insert languages if they do not already exist
    for language_name in languages:
        existing_language = db.query(Language).filter_by(
            language_name=language_name
        ).first()

        if existing_language is None:
            db.add(Language(language_name=language_name))


    # Insert goals if they do not already exist
    for goal_name in goals:
        existing_goal = db.query(Goal).filter_by(
            goal_name=goal_name
        ).first()

        if existing_goal is None:
            db.add(Goal(goal_name=goal_name))


    # Create every possible combination of weekday and time period
    for day in days:
        for time_slot in time_slots:

            # Check whether this exact combination already exists
            existing_slot = db.query(AvailabilitySlot).filter_by(
                day=day,
                time_slot=time_slot
            ).first()

             # Only add the combination if it is not already stored
            if existing_slot is None:
                db.add(
                    AvailabilitySlot(
                        day=day,
                        time_slot=time_slot
                    )
                )

    # Save all newly added options permanently in the database.
    db.commit()

    print("HSG Connect selection options inserted successfully!")


except Exception:

    # If an error occurs, undo all changes made during this session
    # This prevents the database from being left with only some of the intended records inserted
    db.rollback()
    raise


finally:

    # Always close the database session when finished sucessfully or when an error occurs
    db.close()
