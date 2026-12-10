# ############################################################
# CHECK DATABASE
# ############################################################
# This file checks the completeness and consistency of the database.
#
# It performs read-only checks. It does NOT:
# - Insert new records
# - Update existing records
# - Delete records
#
# The checks cover:
# 1. Database record counts
# 2. Profile completeness
# 3. Language distribution
# 4. Age and semester ranges
# 5. Course assignments
# 6. Duplicate profile assignments
# 7. Student distribution across study levels and programmes

# The script is used to verify that the database was populated
# correctly by the other database scripts.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# AI used: ChatGPT (OpenAI), as a support tool during the
#   development of HSG Connect.
# What I asked ChatGPT (roughly): Help me develop checks to
#   verify that the generated student profiles and database
#   assignments are complete and consistent.
# My contribution: Defined what needed to be checked and
#   established the expected values. For example, all 2'000
#   students should have complete profiles, the language
#   distribution should be 70% German and English, 20% English
#   only and 10% multilingual, and the study level distribution
#   should be 506 Assessment, 688 Bachelor and 806 Master students.
# What it does: Checks database record counts, profile
#   completeness, language distribution, age and semester
#   ranges, course assignments and duplicate entries. It also
#   displays whether the data quality checks have passed.
# ----------------------------------------------------------------------

# ------------------------------------------------------------
# 1. IMPORTS
# ------------------------------------------------------------

from sqlalchemy import and_, func, select

from database.database import SessionLocal

from database.models import (
    Interest,
    Language,
    Goal,
    AvailabilitySlot,
    Programme,
    Course,
    Student,
    StudyLevelOptions,
    programme_courses,
    student_courses,
    student_interests,
    student_languages,
    student_goals,
    student_availability
)


# ------------------------------------------------------------
# 2. CONFIGURATION
# ------------------------------------------------------------
# These values represent the synthetic profile rules used by
# the HSG Connect profile generator.
#
# They are not official HSG admission or study regulations.
# The checks compare the generated database records against these predefined values.
# ------------------------------------------------------------

LANGUAGE_DISTRIBUTION = {
    "GERMAN_ENGLISH": 0.70,
    "ENGLISH_ONLY": 0.20,
    "GERMAN_ENGLISH_PLUS_OTHER": 0.10
}

PROFILE_RANGES = {
    StudyLevelOptions.ASSESSMENT: {
        "age": (17, 25),
        "semester": (1, 4)
    },
    StudyLevelOptions.BACHELOR: {
        "age": (19, 30),
        "semester": (1, 10)
    },
    StudyLevelOptions.MASTER: {
        "age": (21, 35),
        "semester": (1, 8)
    }
}


# ------------------------------------------------------------
# 3. HELPER FUNCTIONS
# ------------------------------------------------------------
# These functions perform recurring database checks.
# Keeping them separate avoids repeating the same queries throughout the main script.

def count_students_with_assignments(db, association_table):
    """
    Count the number of unique students with at least one
    assignment in a many-to-many association table.
    """

    return db.execute(
        select(
            func.count(
                func.distinct(association_table.c.student_id)
            )
        )
    ).scalar_one()


def count_assignments(db, association_table):
    """
    Count all records in a many-to-many association table.
    """

    return db.execute(
        select(func.count()).select_from(association_table)
    ).scalar_one()


def count_duplicate_assignments(db, association_table, option_column):
    """
    Find duplicate student-option combinations.

    A duplicate means that the same student is linked to the
    same option more than once.
    """

    duplicate_groups = (
        db.query(
            association_table.c.student_id,
            association_table.c[option_column],
            func.count().label("assignment_count")
        )
        .group_by(
            association_table.c.student_id,
            association_table.c[option_column]
        )
        .having(func.count() > 1)
        .all()
    )

    return len(duplicate_groups)


def print_check(description, passed, details=""):
    """
    Display the result of an individual database check.
    """

    status = "PASS" if passed else "FAIL"

    print(f"[{status}] {description}")

    if details:
        print(f"       {details}")


# ------------------------------------------------------------
# 4. OPEN DATABASE SESSION
# ------------------------------------------------------------
# A database session is needed to retrieve the records and execute the checks.
db = SessionLocal()


try:

    # --------------------------------------------------------
    # 5. COUNT DATABASE RECORDS
    # --------------------------------------------------------
    # Count the records in the main database tables and the
    # connections stored in the association tables.
    #
    # These numbers provide an overview of the database and
    # help identify missing or unexpectedly empty tables.

    interest_count = db.query(Interest).count()
    language_count = db.query(Language).count()
    goal_count = db.query(Goal).count()
    availability_count = db.query(AvailabilitySlot).count()

    programme_count = db.query(Programme).count()
    course_count = db.query(Course).count()
    student_count = db.query(Student).count()

    programme_course_count = db.execute(
        select(func.count()).select_from(programme_courses)
    ).scalar_one()

    student_course_count = count_assignments(
        db,
        student_courses
    )

    students_with_courses = count_students_with_assignments(
        db,
        student_courses
    )

    # Calculate the minimum and maximum number of courses
    # assigned to an individual student.
    course_counts_per_student = (
        db.query(
            student_courses.c.student_id,
            func.count(student_courses.c.course_id).label(
                "course_count"
            )
        )
        .group_by(student_courses.c.student_id)
        .subquery()
    )

    min_courses_per_student = db.query(
        func.min(course_counts_per_student.c.course_count)
    ).scalar()

    max_courses_per_student = db.query(
        func.max(course_counts_per_student.c.course_count)
    ).scalar()


    # --------------------------------------------------------
    # 6. COUNT STUDENTS PER STUDY LEVEL
    # --------------------------------------------------------
    # Count how many students belong to each study level.
    #
    # The study level is stored in the Programme table, so the Student and Programme tables must be joined.

    assessment_count = db.query(Student).join(Programme).filter(
        Programme.study_level == StudyLevelOptions.ASSESSMENT
    ).count()

    bachelor_count = db.query(Student).join(Programme).filter(
        Programme.study_level == StudyLevelOptions.BACHELOR
    ).count()

    master_count = db.query(Student).join(Programme).filter(
        Programme.study_level == StudyLevelOptions.MASTER
    ).count()


    # --------------------------------------------------------
    # 7. COUNT STUDENTS PER PROGRAMME
    # --------------------------------------------------------
    # Count how many students belong to each individual study programme.
    #
    # An outer join is used so that programmes without any
    # assigned students are also included in the result.

    programme_distribution = db.query(
        Programme,
        func.count(Student.student_id)
    ).outerjoin(
        Student,
        Student.programme_id == Programme.programme_id
    ).group_by(
        Programme.programme_id
    ).order_by(
        Programme.study_level,
        Programme.programme_name
    ).all()


    # --------------------------------------------------------
    # 8. CHECK PROFILE COMPLETENESS
    # --------------------------------------------------------
    # Check whether every student has the required profile
    # information and at least one assignment in each preference category.

    # Count students with a value in each individual field.

    students_with_age = db.query(Student).filter(
        Student.age.isnot(None)
    ).count()

    students_with_gender = db.query(Student).filter(
        Student.gender.isnot(None)
    ).count()

    students_with_semester = db.query(Student).filter(
        Student.semester.isnot(None)
    ).count()

    students_with_work_style = db.query(Student).filter(
        Student.work_style.isnot(None)
    ).count()

    students_with_exchange_status = db.query(Student).filter(
        Student.exchange_student.isnot(None)
    ).count()

    students_with_programme = db.query(Student).filter(
        Student.programme_id.isnot(None)
    ).count()

    # Count students with at least one assignment in each
    # many-to-many association table.

    students_with_interests = count_students_with_assignments(
        db,
        student_interests
    )

    students_with_languages = count_students_with_assignments(
        db,
        student_languages
    )

    students_with_goals = count_students_with_assignments(
        db,
        student_goals
    )

    students_with_availability = count_students_with_assignments(
        db,
        student_availability
    )

    # Count all assignments in the profile association tables.
    # These numbers represent individual connections, not the number of students.

    interest_assignment_count = count_assignments(
        db,
        student_interests
    )

    language_assignment_count = count_assignments(
        db,
        student_languages
    )

    goal_assignment_count = count_assignments(
        db,
        student_goals
    )

    availability_assignment_count = count_assignments(
        db,
        student_availability
    )


    # --------------------------------------------------------
    # 9. CHECK LANGUAGE DISTRIBUTION
    # --------------------------------------------------------
    # Every student must speak German or English.
    #
    # The expected distribution is:
    # - 70% German and English
    # - 20% English only
    # - 10% German, English and additional languages
    # --------------------------------------------------------

    student_ids = [
        student.student_id
        for student in db.query(Student.student_id).all()
    ]

    # Create an empty language set for every student.
    languages_per_student = {
        student_id: set()
        for student_id in student_ids
    }

    # Retrieve all assigned languages.
    language_rows = db.query(
        student_languages.c.student_id,
        Language.language_name
    ).join(
        Language,
        Language.language_id == student_languages.c.language_id
    ).all()

    # Add each assigned language to the corresponding student.
    for student_id, language_name in language_rows:

        languages_per_student[student_id].add(
            language_name.strip().lower()
        )

    german_english_count = 0
    english_only_count = 0
    german_english_plus_other_count = 0
    invalid_language_count = 0

    for student_id, assigned_languages in languages_per_student.items():

        speaks_german = "german" in assigned_languages
        speaks_english = "english" in assigned_languages

        additional_languages = assigned_languages - {
            "german",
            "english"
        }

        if speaks_german and speaks_english and not additional_languages:

            german_english_count += 1

        elif speaks_english and not speaks_german and not additional_languages:

            english_only_count += 1

        elif (
            speaks_german
            and speaks_english
            and len(additional_languages) in [1, 2]
        ):

            german_english_plus_other_count += 1

        else:

            # This includes students without a language,
            # students without German or English, and students
            # with an unexpected language combination.
            invalid_language_count += 1

    expected_german_english = round(
        student_count * LANGUAGE_DISTRIBUTION["GERMAN_ENGLISH"]
    )

    expected_english_only = round(
        student_count * LANGUAGE_DISTRIBUTION["ENGLISH_ONLY"]
    )

    expected_german_english_plus_other = (
        student_count
        - expected_german_english
        - expected_english_only
    )


    # --------------------------------------------------------
    # 10. CHECK AGE AND SEMESTER RANGES
    # --------------------------------------------------------
    # Each study level has its own configured synthetic range.
    #
    # Students outside these ranges are counted as invalid.
    # --------------------------------------------------------

    student_profiles = db.query(
        Student,
        Programme.study_level
    ).join(
        Programme,
        Student.programme_id == Programme.programme_id
    ).all()

    invalid_age_students = []
    invalid_semester_students = []

    for student, study_level in student_profiles:

        allowed_ranges = PROFILE_RANGES.get(study_level)

        # Skip range checks if a programme has an unexpected
        # study level that is not defined in the configuration.
        if allowed_ranges is None:
            continue

        minimum_age, maximum_age = allowed_ranges["age"]
        minimum_semester, maximum_semester = (
            allowed_ranges["semester"]
        )

        if not minimum_age <= student.age <= maximum_age:

            invalid_age_students.append(student.student_id)

        if not minimum_semester <= student.semester <= maximum_semester:

            invalid_semester_students.append(student.student_id)

    # --------------------------------------------------------
    # 11. CHECK COURSE ASSIGNMENTS
    # --------------------------------------------------------
    # Every assigned course must be linked to the student's
    # own degree programme through programme_courses.
    #
    # This query finds assignments for which no matching
    # programme-course combination exists.
    #
    # The outer join makes it possible to identify assignments
    # without a matching programme-course link.
    # --------------------------------------------------------

    invalid_course_assignments = db.execute(
        select(func.count())
        .select_from(
            student_courses
            .join(
                Student,
                Student.student_id == student_courses.c.student_id
            )
            .outerjoin(
                programme_courses,
                and_(
                    programme_courses.c.programme_id
                    == Student.programme_id,
                    programme_courses.c.course_id
                    == student_courses.c.course_id
                )
            )
        )
        .where(
            programme_courses.c.course_id.is_(None)
        )
    ).scalar_one()


    # --------------------------------------------------------
    # 12. CHECK DUPLICATE ASSIGNMENTS
    # --------------------------------------------------------
    # The association tables use composite primary keys.
    # These checks provide an additional confirmation that
    # no student-option combination appears more than once.
    # --------------------------------------------------------

    duplicate_checks = {
        "Interests": count_duplicate_assignments(
            db, student_interests, "interest_id"
        ),
        "Languages": count_duplicate_assignments(
            db, student_languages, "language_id"
        ),
        "Goals": count_duplicate_assignments(
            db, student_goals, "goal_id"
        ),
        "Availability": count_duplicate_assignments(
            db, student_availability, "slot_id"
        ),
        "Courses": count_duplicate_assignments(
            db, student_courses, "course_id"
        )
    }


    # --------------------------------------------------------
    # 13. DISPLAY DATABASE RECORD COUNTS
    # --------------------------------------------------------
    # Print the total number of records and assignments retrieved in the earlier checks.

    print("========================================")
    print("HSG CONNECT - DATABASE CHECK")
    print("========================================")

    print(f"Interests: {interest_count}")
    print(f"Languages: {language_count}")
    print(f"Goals: {goal_count}")
    print(f"Availability slots: {availability_count}")

    print(f"Programmes: {programme_count}")
    print(f"Courses: {course_count}")
    print(f"Programme-Course Assignments: {programme_course_count}")

    print(f"Student-Course Assignments: {student_course_count}")
    print(f"Students with assigned courses: {students_with_courses}")
    print(f"Minimum courses per student: {min_courses_per_student}")
    print(f"Maximum courses per student: {max_courses_per_student}")

    print(f"Students: {student_count}")


    # --------------------------------------------------------
    # 14. DISPLAY PROFILE COMPLETENESS
    # --------------------------------------------------------
    # Show how many students have a value in each profile field or at least one assignment in each preference category.
    print("\nProfile completeness:")
    print("----------------------------------------")

    print(f"Age: {students_with_age} / {student_count}")
    print(f"Gender: {students_with_gender} / {student_count}")
    print(f"Semester: {students_with_semester} / {student_count}")
    print(f"Work style: {students_with_work_style} / {student_count}")

    print(
        f"Exchange student status: "
        f"{students_with_exchange_status} / {student_count}"
    )

    print(f"Degree programme: {students_with_programme} / {student_count}")

    print(f"Interests: {students_with_interests} / {student_count}")
    print(f"Languages: {students_with_languages} / {student_count}")
    print(f"Goals: {students_with_goals} / {student_count}")
    print(f"Courses: {students_with_courses} / {student_count}")
    print(f"Availability: {students_with_availability} / {student_count}")

    print("----------------------------------------")


    # --------------------------------------------------------
    # 15. DISPLAY TOTAL PROFILE ASSIGNMENTS
    # --------------------------------------------------------
    # Show the total number of individual connections in each
    # profile preference association table.

    print("\nTotal profile assignments:")

    print(f"Interest assignments: {interest_assignment_count}")
    print(f"Language assignments: {language_assignment_count}")
    print(f"Goal assignments: {goal_assignment_count}")
    print(f"Availability assignments: {availability_assignment_count}")


    # --------------------------------------------------------
    # 16. DISPLAY LANGUAGE DISTRIBUTION
    # --------------------------------------------------------
    # Compare the actual number of students in each language
    # group with the expected number.
    # --------------------------------------------------------
    print("\nLanguage distribution:")
    print("----------------------------------------")

    print(
        f"German + English: "
        f"{german_english_count} "
        f"(expected: {expected_german_english})"
    )

    print(
        f"English only: "
        f"{english_only_count} "
        f"(expected: {expected_english_only})"
    )

    print(
        f"German + English + additional languages: "
        f"{german_english_plus_other_count} "
        f"(expected: {expected_german_english_plus_other})"
    )

    print(f"Invalid language profiles: {invalid_language_count}")


    # --------------------------------------------------------
    # 17. DISPLAY STUDY LEVEL DISTRIBUTION
    # --------------------------------------------------------
    # Show the number of students in each study level and
    # compare it with the expected synthetic distribution.

    print("\nStudents per study level:")

    print(f"Assessment: {assessment_count} (expected: 506)")
    print(f"Bachelor: {bachelor_count} (expected: 688)")
    print(f"Master: {master_count} (expected: 806)")


    # --------------------------------------------------------
    # 18. DISPLAY PROGRAMME DISTRIBUTION
    # --------------------------------------------------------
    # Show how many students are assigned to each programme.
    # Programmes without students are also displayed.

    print("\nStudents per programme:")

    for programme, count in programme_distribution:

        print(
            f"{programme.study_level.value} | "
            f"{programme.programme_code} | "
            f"{programme.programme_name}: {count}"
        )


    # --------------------------------------------------------
    # 19. DISPLAY ALL PROGRAMMES
    # --------------------------------------------------------
    # List every programme stored in the database.
    # This makes it possible to check the programme names,
    # codes and study levels independently of student counts.

    print("\nAll programmes in database:")

    programmes = db.query(Programme).all()

    for programme in programmes:

        print(
            programme.study_level,
            programme.programme_code,
            programme.programme_name
        )


    # --------------------------------------------------------
    # 20. DISPLAY DATA QUALITY CHECKS
    # --------------------------------------------------------
    # Every check returns either PASS or FAIL.
    # The final result indicates whether all checks passed.
    # --------------------------------------------------------

    print("\nDATA QUALITY CHECKS")
    print("========================================")

    all_checks_passed = True

    # Check whether every student has a complete profile.
    completeness_counts = [
        students_with_age,
        students_with_gender,
        students_with_semester,
        students_with_work_style,
        students_with_exchange_status,
        students_with_programme,
        students_with_interests,
        students_with_languages,
        students_with_goals,
        students_with_courses,
        students_with_availability
    ]

    completeness_passed = all(
        count == student_count
        for count in completeness_counts
    )

    print_check(
        "All student profiles are complete",
        completeness_passed
    )

    all_checks_passed &= completeness_passed

    # Check that the language groups match the intended
    # distribution and that no invalid language profiles exist.
    language_distribution_passed = (
        german_english_count == expected_german_english
        and english_only_count == expected_english_only
        and german_english_plus_other_count
        == expected_german_english_plus_other
        and invalid_language_count == 0
    )

    print_check(
        "Language distribution is correct",
        language_distribution_passed,
        (
            f"German + English: {german_english_count}, "
            f"English only: {english_only_count}, "
            f"Multilingual: {german_english_plus_other_count}, "
            f"Invalid: {invalid_language_count}"
        )
    )

    all_checks_passed &= language_distribution_passed

    # Check that all student ages are within their configured
    # study-level ranges.
    age_check_passed = len(invalid_age_students) == 0

    print_check(
        "All student ages are within the configured ranges",
        age_check_passed,
        f"Invalid students: {len(invalid_age_students)}"
    )

    all_checks_passed &= age_check_passed

    # Check that all semesters are within their configured
    # study-level ranges.
    semester_check_passed = len(invalid_semester_students) == 0

    print_check(
        "All semesters are within the configured ranges",
        semester_check_passed,
        f"Invalid students: {len(invalid_semester_students)}"
    )

    all_checks_passed &= semester_check_passed

    # Check that every assigned course belongs to the student's
    # degree programme.
    course_check_passed = invalid_course_assignments == 0

    print_check(
        "All courses belong to the student's degree programme",
        course_check_passed,
        f"Invalid course assignments: {invalid_course_assignments}"
    )

    all_checks_passed &= course_check_passed

    # Check for duplicate assignments in every association table.
    for category, duplicate_count in duplicate_checks.items():

        duplicate_check_passed = duplicate_count == 0

        print_check(
            f"No duplicate {category.lower()} assignments",
            duplicate_check_passed,
            f"Duplicate combinations: {duplicate_count}"
        )

        all_checks_passed &= duplicate_check_passed

    # Check whether all students have at least one assigned course.
    course_completeness_passed = (
        students_with_courses == student_count
    )

    print_check(
        "Every student has at least one assigned course",
        course_completeness_passed
    )

    all_checks_passed &= course_completeness_passed

    # Check whether the study level distribution matches
    # the expected synthetic profile distribution.
    study_level_passed = (
        assessment_count == 506
        and bachelor_count == 688
        and master_count == 806
    )

    print_check(
        "Study level distribution matches expectations",
        study_level_passed
    )

    all_checks_passed &= study_level_passed

    # Display the final result.
    print("----------------------------------------")

    if all_checks_passed:

        print("RESULT: ALL DATA QUALITY CHECKS PASSED")

    else:

        print("RESULT: SOME DATA QUALITY CHECKS FAILED")

    print("========================================")


finally:

    # Always close the database session after checking
    db.close()
