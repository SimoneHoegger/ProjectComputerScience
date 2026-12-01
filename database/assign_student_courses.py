# ============================================================
# HSG CONNECT - ASSIGN COURSES TO EXISTING STUDENTS
# ============================================================
# This script randomly assigns mandatory courses to students
# who already exist in the database.
# ============================================================


# ------------------------------------------------------------
# 1. IMPORTS
# ------------------------------------------------------------

import random

from database.database import SessionLocal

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
# Check MANDATORY COURSES PER PROGRAMME
# ------------------------------------------------------------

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
# DRY RUN - CHECK STUDENT COURSE ASSIGNMENTS
# ------------------------------------------------------------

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
        db.close()

# ------------------------------------------------------------
# 3. RANDOMLY SELECT COURSES FOR A STUDENT
# ------------------------------------------------------------

def select_courses_for_student(available_courses):
    """
    Randomly selects between 4 and 7 mandatory courses.
    If a programme has fewer than 4 mandatory courses,
    all available courses are selected.
    """

    if not available_courses:
        return []

    # Determine the minimum and maximum number of courses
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
# 6. MAIN
# ------------------------------------------------------------

if __name__ == "__main__":
    assign_courses_to_all_students()