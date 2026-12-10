# ############################################################
# ASSIGN STUDENT PREFERENCES
# ############################################################
# This file assigns random interests, languages, goals and availability slots to the 2'000 fictional student profiles.
#
# The student profiles already exist in the database.
# This script only adds the missing profile assignments.
#
# It does NOT:
# - Create new students.
# - Change existing student information.
# - Change existing course assignments.
# - Create new selection options.
#
# Each student receives assignments in all four categories.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# Docstrings added with Claude (Anthropic) on 10 December 2026, based on our own comments.
#
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me develop a way to assign
#   interests, languages, personal goals and availability to the
#   existing 2'000 student profiles. I also needed a predefined
#   language distribution across all students.
# My contribution: Defined the available preference categories
#   and selection rules. For example, students receive 2 to 5
#   interests, 1 to 3 goals and 2 to 6 availability slots.
#   I also defined the language distribution: 70% German and
#   English, 20% English only and 10% German, English and
#   additional languages.
# What it does: Randomly assigns preferences to each student
#   and saves them in the database. This completes the student
#   profiles with the information needed for the matching functionality.
# ----------------------------------------------------------------------

# ------------------------------------------------------------
# 1. IMPORTS
# ------------------------------------------------------------

import random

from database.database import SessionLocal

from database.models import (
    Student,
    Interest,
    Language,
    Goal,
    AvailabilitySlot,
    student_interests,
    student_languages,
    student_goals,
    student_availability
)


# ------------------------------------------------------------
# 2. CONFIGURATION
# ------------------------------------------------------------
# These settings define how many options each student receives.
# They can be adjusted later without changing the assignment logic below.
# ------------------------------------------------------------

MIN_INTERESTS = 2
MAX_INTERESTS = 5

MIN_GOALS = 1
MAX_GOALS = 3

MIN_AVAILABILITY_SLOTS = 2
MAX_AVAILABILITY_SLOTS = 6


# Language distribution across all student profiles:
# 70% speak German and English, so 1'400 Students out of 2'000.
# 20% speak English only, so 400 Students out of 2'000.
# 10% speak German, English and at least one additional language, so 200 Students out of 2'000.

GERMAN_ENGLISH_SHARE = 0.70
ENGLISH_ONLY_SHARE = 0.20

# The remaining 10% receive at least one additional language.


# ------------------------------------------------------------
# 3. LOAD AVAILABLE OPTIONS FROM THE DATABASE
# ------------------------------------------------------------
# The selection options were previously inserted by seed_db.py.
#
# This function retrieves all available options so that the script can randomly assign them to existing students.
# It also identifies the language records needed for the predefined language distribution.
# ------------------------------------------------------------

def load_profile_options(db):
    """Load all profile options (interests, languages, goals, availability) from the database."""

    interests = db.query(Interest).all()
    languages = db.query(Language).all()
    goals = db.query(Goal).all()
    availability_slots = db.query(AvailabilitySlot).all()

    # Identify the German and English language records.
    # The language names are compared without considering uppercase or lowercase letters.
    german = next(
        (language for language in languages
         if language.language_name.lower() == "german"),
        None
    )

    english = next(
        (language for language in languages
         if language.language_name.lower() == "english"),
        None
    )

    # All remaining languages can be used as additional languages for the multilingual student group
    additional_languages = [
        language for language in languages
        if language not in [german, english]
    ]

    # Make sure that all required selection options exist
    if not interests:
        raise ValueError("No interests found in the database.")

    if not goals:
        raise ValueError("No goals found in the database.")

    if not availability_slots:
        raise ValueError("No availability slots found in the database.")

    if german is None or english is None:
        raise ValueError(
            "Both German and English must exist in the language table."
        )

    if not additional_languages:
        raise ValueError(
            "No additional languages found in the database."
        )

    # Check whether enough options exist for the configured minimum and maximum number of assignments
    if len(interests) < MIN_INTERESTS:
        raise ValueError("Not enough interests available.")

    if len(goals) < MIN_GOALS:
        raise ValueError("Not enough goals available.")

    if len(availability_slots) < MIN_AVAILABILITY_SLOTS:
        raise ValueError("Not enough availability slots available.")

    return (
        interests,
        german,
        english,
        additional_languages,
        goals,
        availability_slots
    )


# ------------------------------------------------------------
# 4. CREATE THE LANGUAGE DISTRIBUTION
# ------------------------------------------------------------
# Every student must speak German or English.
#
# The distribution is created before assigning languages.
# This ensures that the intended percentages are respected across the complete group of students.
#
# The language profiles are:
# - German and English
# - English only
# - German, English and additional language(s)
# ------------------------------------------------------------

def create_language_distribution(number_of_students):
    """Create the list of language profiles for all students, following the predefined distribution."""

    german_english_count = round(
        number_of_students * GERMAN_ENGLISH_SHARE
    )

    english_only_count = round(
        number_of_students * ENGLISH_ONLY_SHARE
    )

    # All remaining students belong to the multilingual group
    additional_language_count = (
        number_of_students
        - german_english_count
        - english_only_count
    )

    language_profiles = (
        ["GERMAN_ENGLISH"] * german_english_count
        + ["ENGLISH_ONLY"] * english_only_count
        + ["GERMAN_ENGLISH_PLUS_OTHER"] * additional_language_count
    )

    # Shuffle the profiles so that the language groups are
    # distributed randomly instead of following student IDs.
    random.shuffle(language_profiles)

    return language_profiles


# ------------------------------------------------------------
# 5. ASSIGN PROFILE OPTIONS TO ONE STUDENT
# ------------------------------------------------------------
# This function randomly selects the options that one student receives in each profile category.
#
# random.sample() selects different options without duplicates.
# ------------------------------------------------------------

def create_student_preferences(
    language_profile,
    interests,
    german,
    english,
    additional_languages,
    goals,
    availability_slots
):
    """Randomly choose the profile options one student receives in each category."""

    # Randomly select between 2 and 5 interests
    selected_interests = random.sample(
        interests,
        k=random.randint(
            MIN_INTERESTS,
            min(MAX_INTERESTS, len(interests))
        )
    )

    # Assign languages according to the predefined language profile created for this student.
    if language_profile == "GERMAN_ENGLISH":

        selected_languages = [german, english]

    elif language_profile == "ENGLISH_ONLY":

        selected_languages = [english]

    else:

        # Multilingual students always speak German and English
        # They also receive one or two additional languages
        number_of_additional_languages = random.randint(
            1,
            min(2, len(additional_languages))
        )

        selected_languages = (
            [german, english]
            + random.sample(
                additional_languages,
                k=number_of_additional_languages
            )
        )

    # Randomly select between 1 and 3 goals
    selected_goals = random.sample(
        goals,
        k=random.randint(
            MIN_GOALS,
            min(MAX_GOALS, len(goals))
        )
    )

    # Randomly select between 2 and 6 availability slots
    selected_availability = random.sample(
        availability_slots,
        k=random.randint(
            MIN_AVAILABILITY_SLOTS,
            min(MAX_AVAILABILITY_SLOTS, len(availability_slots))
        )
    )

    return (
        selected_interests,
        selected_languages,
        selected_goals,
        selected_availability
    )


# ------------------------------------------------------------
# 6. ASSIGN PREFERENCES TO ALL EXISTING STUDENTS
# ------------------------------------------------------------
# This is the main function of the script.
#
# It loads the existing students, checks whether assignments
# have already been created, generates the random selections
# and saves all assignments in the database.
# ------------------------------------------------------------

def assign_student_preferences():
    """Main function: assign random profile options to all existing students and save them."""

    # Open a database session to read and write database records
    db = SessionLocal()

    try:

        # Load all existing student profiles
        students = db.query(Student).all()

        if not students:
            raise ValueError(
                "No student profiles found. Generate students first."
            )

        # Check whether preference assignments already exist
        # This prevents the script from accidentally assigning the same categories a second time.
        association_tables = [
            student_interests,
            student_languages,
            student_goals,
            student_availability
        ]

        for association_table in association_tables:

            existing_assignments = db.execute(
                association_table.select()
            ).first()

            if existing_assignments is not None:
                raise ValueError(
                    "Profile preference assignments already exist. "
                    "The script has been stopped to prevent duplicates."
                )

        # Load the available options from the database
        (
            interests,
            german,
            english,
            additional_languages,
            goals,
            availability_slots
        ) = load_profile_options(db)

        # Create the language distribution for all students
        language_profiles = create_language_distribution(
            len(students)
        )

        # Prepare lists containing all assignments
        # Each list will later be inserted into its association table
        interest_assignments = []
        language_assignments = []
        goal_assignments = []
        availability_assignments = []

        # Process every existing student individually
        # Each student receives one language profile from the shuffled distribution created above
        for student, language_profile in zip(
            students,
            language_profiles
        ):

            # Generate random preferences for this student
            (
                selected_interests,
                selected_languages,
                selected_goals,
                selected_availability
            ) = create_student_preferences(
                language_profile,
                interests,
                german,
                english,
                additional_languages,
                goals,
                availability_slots
            )

            # Create the database links between the student and each selected interest
            for interest in selected_interests:
                interest_assignments.append({
                    "student_id": student.student_id,
                    "interest_id": interest.interest_id
                })

            # Create the database links between the student and each selected language
            for language in selected_languages:
                language_assignments.append({
                    "student_id": student.student_id,
                    "language_id": language.language_id
                })

            # Create the database links between the student and each selected goal
            for goal in selected_goals:
                goal_assignments.append({
                    "student_id": student.student_id,
                    "goal_id": goal.goal_id
                })

            # Create the database links between the student and each selected availability slot
            for slot in selected_availability:
                availability_assignments.append({
                    "student_id": student.student_id,
                    "slot_id": slot.slot_id
                })

        # Insert all generated assignments into their respective
        # association tables.
        db.execute(student_interests.insert(), interest_assignments)
        db.execute(student_languages.insert(), language_assignments)
        db.execute(student_goals.insert(), goal_assignments)
        db.execute(student_availability.insert(), availability_assignments)

        # Save all four categories together.
        # If an error occurs before the commit, the transaction
        # can be rolled back without saving partial assignments.
        db.commit()

        # Display a summary of the generated assignments.
        print("========================================")
        print("PROFILE PREFERENCES ASSIGNED SUCCESSFULLY")
        print("========================================")

        print(f"Students processed: {len(students)}")
        print(f"Interest assignments: {len(interest_assignments)}")
        print(f"Language assignments: {len(language_assignments)}")
        print(f"Goal assignments: {len(goal_assignments)}")
        print(f"Availability assignments: {len(availability_assignments)}")

        print("----------------------------------------")
        print("LANGUAGE DISTRIBUTION")
        print("----------------------------------------")

        print(
            f"German + English: "
            f"{language_profiles.count('GERMAN_ENGLISH')}"
        )

        print(
            f"English only: "
            f"{language_profiles.count('ENGLISH_ONLY')}"
        )

        print(
            f"German + English + additional languages: "
            f"{language_profiles.count('GERMAN_ENGLISH_PLUS_OTHER')}"
        )

        print("========================================")

    except Exception:

        # Undo all database changes if an error occurs.
        # This prevents incomplete or inconsistent assignments.
        db.rollback()
        raise

    finally:

        # Always close the database session after the operation.
        db.close()


# ------------------------------------------------------------
# 7. RUN THE ASSIGNMENT SCRIPT
# ------------------------------------------------------------
# This condition ensures that the assignment function only
# runs when this file is executed directly from the terminal.
# It does not run automatically when another file imports it.
# ------------------------------------------------------------

if __name__ == "__main__":
    assign_student_preferences()
