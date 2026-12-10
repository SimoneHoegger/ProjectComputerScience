# ############################################################
# ASSIGN COURSES TO EXISTING STUDENTS
# ############################################################
#
# This file assigns mandatory courses to student profiles that already exist in the database.
#
# The available courses depend on the student's study programme.
# The script randomly selects between 4 and 7 courses from the courses associated with that programme.
#
# The selected courses are stored in the student_courses
# association table, which connects individual students to their selected courses.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me develop a way to assign
#   mandatory courses to existing student profiles based on their
#   study programmes.
# My contribution: Selected the course catalogue for each study
#   programme and defined the assignment rules: each student
#   receives 4 to 7 randomly selected courses from their programme.
# What it does: Selects courses from the student's study programme
#   and saves the assignments in the database. It also includes
#   checks to preview possible assignments and avoid assigning
#   courses to students more than once.
# Docstrings added with Claude (Anthropic) on 10 December 2026, based on our own comments.
# ----------------------------------------------------------------------

# ------------------------------------------------------------
# 1. IMPORTS
# ------------------------------------------------------------

import random

# Provides the database session used to retrieve students, programmes and courses and to save the assignments.
from database.database import SessionLocal

# Imports the database models and association tables needed
# to connect students with their study programmes and courses.
from database.models import (
    Student,
    Programme,
    Course,
    student_courses,
    programme_courses
)

# ------------------------------------------------------------
# 2. GET MANDATORY COURSES FOR A PROGRAMME
# ------------------------------------------------------------
# Retrieve all courses that have been associated with a specific study programme.
#
# The programme_courses table connects study programmes with their available courses. 
# The Course table contains the actual course information.

def get_mandatory_courses(db, programme):
    """
    Returns all mandatory courses assigned to a specific programme.
    """

    available_courses = (
        db.query(Course)
        .join(
            programme_courses,
            Course.course_id == programme_courses.c.course_id
        )
        .filter(
            programme_courses.c.programme_id == programme.programme_id
        )
        .all()
    )

    return available_courses

# ------------------------------------------------------------
# 2a.CHECK MANDATORY COURSES PER PROGRAMME
# ------------------------------------------------------------
# Display how many courses are associated with each study programme in the database.
#
# This function only retrieves and displays information.
# It does not create or change any course assignments.

def check_courses_per_programme():
    """
    Checks how many mandatory courses are available
    for each programme without changing the database.
    """

    db = SessionLocal()

    try:
        programmes = db.query(Programme).all()

        print("\nMANDATORY COURSES PER PROGRAMME")
        print("=" * 50)

        for programme in programmes:
            courses = get_mandatory_courses(db, programme)

            print(
                f"{programme.programme_code}: "
                f"{len(courses)} mandatory courses"
            )

        print("=" * 50)

    finally:
        db.close()

# ------------------------------------------------------------
# 2b. DRY RUN - CHECK STUDENT COURSE ASSIGNMENTS
# ------------------------------------------------------------
# Simulate the course assignment process without saving any new assignments to the database.
#
# This makes it possible to check how many assignments could be created before running the actual assignment.
# Existing student-course assignments are left unchanged.

def dry_run_course_assignments():
    """
    Simulates course assignments without saving any changes.
    """

    db = SessionLocal()

    try:
        students = db.query(Student).all()

        students_with_courses = 0
        students_without_courses = 0
        students_without_mandatory_courses = 0
        total_possible_assignments = 0

        for student in students:

            # Check existing course assignments
            existing_assignments = (
                db.query(student_courses)
                .filter(
                    student_courses.c.student_id == student.student_id
                )
                .count()
            )

            if existing_assignments > 0:
                students_with_courses += 1
                continue

            students_without_courses += 1

            # Get the student's programme
            programme = (
                db.query(Programme)
                .filter(
                    Programme.programme_id == student.programme_id
                )
                .first()
            )

            if programme is None:
                raise ValueError(
                    f"Programme not found for student {student.student_id}"
                )

            # Get available mandatory courses
            available_courses = get_mandatory_courses(db, programme)

            if not available_courses:
                students_without_mandatory_courses += 1
                continue

            # Simulate the random course selection
            selected_courses = select_courses_for_student(
                available_courses
            )

            total_possible_assignments += len(selected_courses)

        print("\nDRY RUN RESULTS")
        print("=" * 50)
        print(f"Total students: {len(students)}")
        print(f"Students already assigned: {students_with_courses}")
        print(f"Students without assignments: {students_without_courses}")
        print(
            f"Students without mandatory courses: "
            f"{students_without_mandatory_courses}"
        )
        print(
            f"Possible new course assignments: "
            f"{total_possible_assignments}"
        )
        print("=" * 50)

    finally:
        # Close the database session without saving any changes
        db.close()

# ------------------------------------------------------------
# 3. RANDOMLY SELECT COURSES FOR A STUDENT
# ------------------------------------------------------------
# Select a random number of courses from the courses available
# for a student's study programme.
#
# The function selects between 4 and 7 courses.
# If fewer than 4 courses are available, all available courses are selected instead.

def select_courses_for_student(available_courses):
    """
    Randomly selects between 4 and 7 mandatory courses.
    If a programme has fewer than 4 mandatory courses,
    all available courses are selected.
    """

    # Return an empty list if the programme has no available courses
    if not available_courses:
        return []

    # Determine the minimum and maximum number of courses
    # that can be selected based on the available course count
    min_courses = min(4, len(available_courses))
    max_courses = min(7, len(available_courses))

    # Randomly determine how many courses to select
    number_of_courses = random.randint(min_courses, max_courses)

    # Select courses without duplicates
    selected_courses = random.sample(
        available_courses,
        number_of_courses
    )

    return selected_courses

# ------------------------------------------------------------
# 4. ASSIGN COURSES TO AN EXISTING STUDENT
# ------------------------------------------------------------
# Assign courses to one student based on their study programme.
#
# Students who already have course assignments are skipped.
# The selected courses are inserted into the student_courses association table, connecting the student with each course.

def assign_courses_to_student(db, student):
    """
    Assigns randomly selected mandatory courses
    to an existing student based on their programme.
    """

    # Check whether the student already has course assignments
    existing_assignments = (
        db.query(student_courses)
        .filter(
            student_courses.c.student_id == student.student_id
        )
        .count()
    )

    # Skip students who already have course assignments
    if existing_assignments > 0:
        return 0

    # Get the student's programme
    programme = (
        db.query(Programme)
        .filter(Programme.programme_id == student.programme_id)
        .first()
    )

    # Stop if the student's programme cannot be found
    if programme is None:
        raise ValueError(
            f"No programme found for student {student.student_id} "
            f"with programme_id {student.programme_id}"
        )

    # Get all mandatory courses for this programme
    available_courses = get_mandatory_courses(db, programme)

    # Randomly select between 4 and 7 courses
    selected_courses = select_courses_for_student(available_courses)

    # Save the selected courses in the student_courses table
    for course in selected_courses:
        db.execute(
            student_courses.insert().values(
                student_id=student.student_id,
                course_id=course.course_id
            )
        )

    return len(selected_courses)

# ------------------------------------------------------------
# 5. ASSIGN COURSES TO ALL EXISTING STUDENTS
# ------------------------------------------------------------
# Run the assignment process for every student in the database.
#
# Students who already have course assignments are skipped.
# All new assignments are saved together when the database session is committed.

def assign_courses_to_all_students():
    """
    Assigns mandatory courses to all existing students
    and saves the assignments in the database.
    """

    db = SessionLocal()

    try:
        # Get all existing students
        students = db.query(Student).all()

        print(f"Found {len(students)} students.")

        total_assignments = 0

        # Process each student
        for student in students:
            number_of_courses = assign_courses_to_student(db, student)
            total_assignments += number_of_courses

        # Save all course assignments
        db.commit()

        print("Course assignment completed successfully.")
        print(f"Students processed: {len(students)}")
        print(f"Course assignments created: {total_assignments}")

    except Exception as error:
        # Undo all changes if something goes wrong
        db.rollback()
        print(f"Error while assigning courses: {error}")
        raise

    finally:
        # Always close the database connection
        db.close()


# ------------------------------------------------------------
# 6. RUN THE COURSE ASSIGNMENT SCRIPT
# ------------------------------------------------------------
# The assignment process starts only when this file is executed directly.
#
# Importing functions from this file in another script does not automatically assign courses to students.
# ------------------------------------------------------------

if __name__ == "__main__":
    assign_courses_to_all_students()