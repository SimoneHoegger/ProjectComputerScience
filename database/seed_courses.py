############################################################
# This file inserts the predefined courses into the database and connects them to their corresponding study programmes.
#
# Each course is stored only once in the Courses table.
# The Programme-Course association table records which courses belong to which study programmes.
#
# This allows the app to keep course information separate from programme information while still linking them together.
############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# Docstrings added with Claude (Anthropic) on 10 December 2026, based on our own comments.
#
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me develop a way to import
#   the courses of the different HSG study programmes into the
#   database and link each course to the correct programme.
# My contribution: Collected the courses from courses.unisg.ch
#   and sorted them by study programme.
# What it does: Imports the predefined courses into the database
#   and connects them to their corresponding study programmes 
#   e.g. "ASSESSMENT-ES" has the course "Business Administration" as a mandatory course.
#   It also prevents courses and programme assignments from
#   being stored more than once.
# ----------------------------------------------------------------------

# Import the database session
from database.database import SessionLocal

# Import the database tables and study level options needed
# to create courses and connect them to study programmes
from database.models import (
    Programme,
    Course,
    StudyLevelOptions,
    programme_courses
)



# This function makes sure that a course exists in the database and is connected to the correct study programme.
#
# It receives:
# - db: The active database session.
# - programme_code: The abbreviation of the study programme.
# - course_name: The name of the course.
# - study_level: The study level of the course.
#
# If the course or its programme assignment already exists, it is not added again.
def add_course_to_programme(db, programme_code, course_name, study_level):
    """Make sure a course exists and is connected to the given study programme (no duplicates)."""

    # Find the study programme using its abbreviation
    programme = db.query(Programme).filter(
        Programme.programme_code == programme_code
    ).first()

    # Stop the processif the programme does not exist or acnnot be found
    # A course must be linked to an existing study programme
    if programme is None:
        raise ValueError(f"Programme not found: {programme_code}")

    # Check if the course already exists at the same study level
    course = db.query(Course).filter(
        Course.course_name == course_name,
        Course.study_level == study_level
    ).first()

    # Create the course if it does not exist yet
    if course is None:
        course = Course(
            course_name=course_name,
            hsg_course_id=None,
            study_level=study_level
        )
        db.add(course)
        db.flush()

    # Check if the course is already linked to this programme
    existing_assignment = db.execute(
        programme_courses.select().where(
            programme_courses.c.programme_id == programme.programme_id,
            programme_courses.c.course_id == course.course_id
        )
    ).first()

    # Create the assignment if it does not exist
    if existing_assignment is None:
        db.execute(
            programme_courses.insert().values(
                programme_id=programme.programme_id,
                course_id=course.course_id
            )
        )


# ============================================================
# 1. ASSESSMENT COURSES
# ============================================================
# This section lists the courses assigned to each Assessment programme.
#
# Each entry contains the programme abbreviation, its study
# level and a list of courses belonging to that programme.

COURSES = [
    {
        "programme_code": "ASSESSMENT-ES",
        "study_level": StudyLevelOptions.ASSESSMENT,
        "courses": [
            "Business Administration",
            "Economics",
            "Law I",
            "Political Science",
            "Mathematics with Statistics",
            "Accountancy"
        ]
    },
    {
        "programme_code": "ASSESSMENT-IA",
        "study_level": StudyLevelOptions.ASSESSMENT,
        "courses": [
            "Business Administration",
            "Economics",
            "Law I",
            "Political Science I",
            "Political Science II",
            "Mathematics with Statistics",
            "Accountancy"
        ]
    },
    {
        "programme_code": "ASSESSMENT-LAW",
        "study_level": StudyLevelOptions.ASSESSMENT,
        "courses": [
            "Business Administration",
            "Economics",
            "Law I",
            "Law II",
            "Political Science",
            "Accountancy"
        ]
    },
    {
        "programme_code": "ASSESSMENT-CS",
        "study_level": StudyLevelOptions.ASSESSMENT,
        "courses": [
            "Analysis",
            "Computer Systems",
            "Introduction to Programming",
            "Foundations of Computer Science",
            "Linear Algebra",
            "Algorithms & Data Structures",
            "Discrete Mathematics",
            "Programming Methodology",
            "Computer Networks"
        ]
    },

# ========================================================
# 2. BACHELOR COURSES
# ========================================================
# This section lists the courses assigned to each Bachelor programme

{
    "programme_code": "BBWL",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Accounting, Controlling, Auditing",
        "Capstone-Project",
        "Corporate Finance",
        "Introduction to Operations Management",
        "Fundamentals and Methods of Computer Science for Business Studies",
        "Leadership & Human Resource Management",
        "Marketing",
        "Methods: Empirical Social Research",
        "Methods: Statistics",
        "Strategic Management",
        "Business and Tax Law",
        "Macroeconomics II",
        "Microeconomics II"
    ]
},
{
    "programme_code": "BVWL",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Accounting, Controlling, Auditing",
        "Data Analytics I: Statistics (Economics)",
        "Data Analytics II: Empirical Research Methods",
        "Introduction to Programming (Economics)",
        "Macroeconomics III",
        "Microeconomics III",
        "Data Handling: Import, Cleaning and Visualisation",
        "Macroeconomics II",
        "Microeconomics II",
        "Mathematical Tools for Economists"
    ]
},
{
    "programme_code": "BLaw",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Swiss Code of Obligations - General and Specific Principles",
        "Fiscal Law",
        "Methods and Techniques",
        "Administrative Law: Basic Principles & Public Business Law",
        "Civil Code"
    ]
},
{
    "programme_code": "BLE",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Swiss Code of Obligations - General and Specific Principles",
        "Fiscal Law",
        "Company Law",
        "Methods and Techniques",
        "Criminal Law - General and Specific Part",
        "Administrative Law: Basic Principles & Public Business Law",
        "Civil Code"
    ]
},
{
    "programme_code": "BIA",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Accounting, Controlling, Auditing",
        "European Governance",
        "International Economics",
        "International Relations",
        "Qualitative Methods",
        "International Law",
        "Macroeconomics II",
        "Microeconomics II",
        "Political Theory",
        "Public Management",
        "Comparative Politics"
    ]
},
{
    "programme_code": "BCS",
    "study_level": StudyLevelOptions.BACHELOR,
    "courses": [
        "Artificial Intelligence",
        "Cyber Security",
        "Human-Computer Interaction",
        "Software Engineering",
        "Databases",
        "Design of Software Systems",
        "Statistics for Data Science",
        "Distributed Systems"
    ]
},

# ========================================================
# 3. MASTER COURSES
# ========================================================
# This section lists the courses assigned to each Master programme

{
    "programme_code": "MACFin",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Reporting & Auditing",
        "Corporate Finance",
        "Management Accounting"
    ]
},
{
    "programme_code": "MBF",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Financial Institutions",
        "Financial Markets",
        "Quantitative Methods"
    ]
},
{
    "programme_code": "MBI",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Business Innovation",
        "Research Methods for Business Innovation",
        "Fundamentals of Business Innovation"
    ]
},
{
    "programme_code": "MiMM",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Applied Research Project",
        "Consumer Behaviour & Methods",
        "Introduction to Marketing-Management",
        "Marketing Functions",
        "Marketing Management"
    ]
},
{
    "programme_code": "MGM",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Artificial Intelligence in Business",
        "Entrepreneurship",
        "Finance and Management Accounting",
        "Leadership",
        "Strategy"
    ]
},
{
    "programme_code": "SIM",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Financial Management",
        "International Management",
        "Strategic Leadership",
        "Strategic Management",
        "Research in Management"
    ]
},
{
    "programme_code": "MEcon",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Advanced Macroeconomics",
        "Advanced Microeconomics",
        "Data Analytics"
    ]
},
{
    "programme_code": "MiQE/F",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Advanced Mathematics and Statistics",
        "Advanced Macroeconomics II",
        "Advanced Microeconomics II",
        "Data Analytics",
        "Mathematics",
        "Statistics",
        "Theory of Finance"
    ]
},
{
    "programme_code": "MIL",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Foundations of International and European Business and Economic Law",
        "The International Legal Order",
        "Global Governance"
    ]
},
{
    "programme_code": "MLaw",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Private International and Civil Procedural Law",
        "Colloquium Public Law",
        "Colloquium Private Law",
        "Methodology",
        "Debt Enforcement and Bankruptcy Law"
    ]
},
{
    "programme_code": "MLE",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Integration Seminar"
    ]
},
{
    "programme_code": "MIA",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Data Analytics and Causal Inference",
        "International Law and Business Strategy",
        "International Politics and Market Economy",
        "MIA Mornings: Skills and Competences",
        "Cases in International Affairs",
        "Strategies of Social Science Inquiry"
    ]
},
{
    "programme_code": "MCS",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Advanced Software and Systems Engineering",
        "Cyber Security",
        "Data Science",
        "Human Computer Interaction",
        "Computer Science",
        "Management for Computer Scientists"
    ]
},
{
    "programme_code": "JMM",
    "study_level": StudyLevelOptions.MASTER,
    "courses": [
        "Exams",
        "Focus Week Primary Care",
        "Primary Care in General Practice",
        "Integrative modules",
        "Clinical courses",
        "Survival Kit for Clerkships"
    ]
}
]


# ============================================================
# 4. IMPORT COURSES INTO THE DATABASE
# ============================================================
# This function processes all entries in the COURSES list
#
# For each programme, it goes through its courses and calls
# add_course_to_programme() to make sure that every course exists and is connected to the correct programme
# ============================================================

def seed_courses():
    """Add all courses from the COURSES list to the database and connect them to their programmes."""

    # Create a database session
    db = SessionLocal()

    try:
        # Go through every study programme defined above
        for programme_data in COURSES:

            programme_code = programme_data["programme_code"]
            study_level = programme_data["study_level"]

            # Go through every mandatory course listed for this programme
            for course_name in programme_data["courses"]:

                add_course_to_programme(
                    db=db,
                    programme_code=programme_code,
                    course_name=course_name,
                    study_level=study_level
                )

        # Save all changes to the database
        db.commit()

        print("Courses and programme assignments imported successfully.")

    except Exception as error:
        # Undo all changes if something goes wrong
        db.rollback()
        print(f"Error while importing courses: {error}")
        raise

    finally:
        # Always close the database session after the import is complete
        db.close()


# Run the import when this file is executed directly
if __name__ == "__main__":
    seed_courses()
