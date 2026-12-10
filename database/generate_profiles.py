# ############################################################
# This file generates fictional student profiles for the database. 
# The profiles do NOT represent real HSG students.
#
# It creates student names and personal information such as:
# - age, 
# - gender, 
# - semester, 
# - exchange student status and 
# - work style
#
# The number of profiles assigned to each study programme is
# determined by the distributions defined in profile_distribution.py
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# Docstrings added with Claude (Anthropic) on 10 December 2026, based on our own comments.
#
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me develop a system to generate
#   2'000 fictional student profiles with unique names and personal
#   information. The profiles needed to be distributed across the
#   HSG study programmes according to predefined student statistics.
# My contribution: Defined the profile requirements, name selection,
#   age and semester ranges and the programme distribution based
#   on HSG statistics.
# What it does: Generates 2'000 fictional student profiles, assigns
#   each student to a study programme and creates personal information
#   such as age, gender, semester, exchange status and work style.
#   It also checks and corrects invalid age and semester values
#   in existing profiles.
# ----------------------------------------------------------------------


# ------------------------------------------------------------
# 1. IMPORTS
# ------------------------------------------------------------

import random

# Provides the database session used to read and save student data
from database.database import SessionLocal

# Imports the database models, predefined options and association tables from models.py
from database.models import (
    Student,
    Programme,
    GenderOptions,
    WorkStyleOptions,
    ExchangeOptions,
    StudyLevelOptions,
    student_courses,
    programme_courses
)

# Imports the predefined number of profiles for each study level and programme
# These values are calculated in profile_distribution.py
from database.profile_distribution import (
    TOTAL_PROFILES,
    STUDY_LEVEL_COUNTS,
    ASSESSMENT_COUNTS,
    BACHELOR_COUNTS,
    MASTER_COUNTS
)


# ------------------------------------------------------------
# 2. SYNTHETIC NAME DATA
# ------------------------------------------------------------
# These lists contain fictional example names.
# The generator randomly combines first names and last names to create student names.
#
# The names include a variety of linguistic and cultural backgrounds to make the synthetic student database more diverse.
# ------------------------------------------------------------

FIRST_NAMES = [
    # Female first names
    "Emma", "Lena", "Sophie", "Anna", "Mia", "Laura",
    "Julia", "Clara", "Nina", "Sarah", "Leonie", "Lara",
    "Marie", "Amelie", "Sofia", "Elena", "Mila", "Ella",
    "Lina", "Nora", "Lea", "Hannah", "Livia", "Alina",
    "Giulia", "Chiara", "Francesca", "Valentina", "Lucia",
    "Camille", "Chloe", "Ines", "Beatriz", "Mariana",
    "Ana", "Jelena", "Ivana", "Milica", "Nika", "Arta",
    "Johanna", "Charlotte", "Luisa", "Theresa", "Katharina",
    "Caroline", "Isabelle", "Franziska", "Verena", "Eva",
    "Elisabeth", "Magdalena", "Valerie", "Annika", "Victoria",
    "Pauline", "Antonia", "Helena", "Josephine", "Sina",
    "Amelie", "Alessia", "Martina", "Giorgia", "Matilde",
    "Leonor", "Carmen", "Alba", "Paula", "Manon",
    "Eleni", "Katerina", "Maria", "Dimitra", "Andreea",
    "Ioana", "Alexandra", "Maja", "Tina", "Tanja",
    "Daria", "Natalia", "Olivia", "Emily", "Alice",
    "Maya", "Sara", "Yasmin", "Aisha", "Zara",
    "Fatima", "Layla", "Mariam", "Sana", "Amina",

    # Male first names
    "Maximilian", "Constantin", "Benedikt", "Sebastian",
    "Jonathan", "Alexander", "Valentin", "Florian",
    "Philipp", "Niklas", "Lukas", "Tobias", "Andreas",
    "Christian", "Thomas", "Stefan", "Dominik",
    "Raphael", "Manuel", "Matthias", "Benjamin",
    "Max", "Luca", "Noah", "Leon", "Felix", "David",
    "Jonas", "Elias", "Simon", "Moritz", "Ben", "Tim",
    "Paul", "Julian", "Fabian", "Nicolas", "Matteo",
    "Lorenzo", "Alessandro", "Riccardo", "Gabriel",
    "Louis", "Antoine", "Rafael", "Tiago", "Miguel",
    "Pablo", "Diego", "Adrian", "Hugo", "Nikola",
    "Luka", "Marko", "Stefan", "Filip", "Petar",
    "Dimitri", "Andreas", "Mihai", "Vlad", "Georgi",
    "Ivan", "Dario", "Enzo", "Theo", "Arthur",
    "Oscar", "Leonard", "Samuel", "Aaron", "Emanuel",
    "Alexander", "Damian", "Emil", "Milan", "Noel",
    "Amir", "Adam", "Daniel", "Omar", "Yusuf",
    "Ibrahim", "Rayan", "Karim", "Ali", "Zayn",

    # Gender-neutral first names
    "Alex", "Robin", "Sam", "Taylor", "Jamie",
    "Noa", "Kim", "Charlie", "Sasha", "Andrea"
]


LAST_NAMES = [
    # Swiss and German surnames
    "Müller", "Meier", "Schneider", "Fischer", "Weber",
    "Meyer", "Huber", "Steiner", "Keller", "Frei",
    "Wagner", "Schmid", "Bauer", "Hofer", "Berger",
    "Brunner", "Baumann", "Roth", "Graf", "Koch",
    "Eberle", "Schwarz", "Zimmermann", "Kaufmann",
    "Widmer", "Sutter", "Rüegg", "Bischof", "Arnold",
    "Kunz", "Hug", "Gasser", "Egger", "Lüthi",
    "Fuchs", "Winkler", "Lehmann", "Hartmann",
    "Scherrer", "Moser", "Hofmann", "Kaiser",
    "Ackermann", "Ammann", "Bühler", "Schmidlin",
    "Rüfenacht", "Hess", "Peter", "Gerber", "Ritter",
    "Stucki", "Wyss", "Bieri", "Küng", "Burri",
    "Bachmann", "Schenk", "Kuster", "Ott", "Arnold",

    # Portuguese and Spanish surnames
    "Silva", "Santos", "Ferreira", "Pereira", "Costa",
    "Oliveira", "Rodrigues", "Martins", "Sousa", "Almeida",
    "Garcia", "Rodriguez", "Martinez", "Lopez", "Sanchez",
    "Perez", "Gomez", "Fernandez", "Diaz", "Romero",
    "Torres", "Ruiz", "Moreno", "Alonso", "Navarro",

    # French surnames
    "Martin", "Bernard", "Dubois", "Thomas", "Robert",
    "Richard", "Petit", "Durand", "Leroy", "Moreau",
    "Simon", "Laurent", "Michel", "Garcia", "David",

    # Italian surnames
    "Rossi", "Russo", "Ferrari", "Esposito", "Bianchi",
    "Romano", "Colombo", "Ricci", "Marino", "Greco",
    "Bruno", "Gallo", "Conti", "De Luca", "Costa",

    # Balkan surnames
    "Kovacic", "Horvat", "Novak", "Petrovic", "Jovanovic",
    "Nikolic", "Markovic", "Ilic", "Knezevic", "Popovic",
    "Basic", "Djuric", "Stojanovic", "Kranjc", "Zupan",
    "Kos", "Mlakar", "Hoxha", "Krasniqi", "Berisha",
    "Gashi", "Shehu", "Bytyqi", "Dervishi", "Halilovic",

    # Greek, Romanian and Bulgarian surnames
    "Papadopoulos", "Papadakis", "Nikolaidis",
    "Georgiou", "Dimitriou", "Popescu", "Ionescu",
    "Dumitru", "Stoica", "Ivanov", "Dimitrov",
    "Georgiev", "Petrov", "Marinov",

    # British, Scandinavian and international surnames
    "Brown", "Wilson", "Taylor", "Andersson",
    "Johansson", "Lindberg", "Eriksson", "Hansen",
    "Nielsen", "Thompson", "Walker", "White",
    "Clark", "Lewis", "Hall", "Young", "King",
    "Chen", "Wang", "Li", "Kim", "Park",
    "Patel", "Shah", "Khan", "Ali", "Hassan",
    "Rahman", "Yilmaz", "Demir", "Öztürk",
    "Mori", "Tanaka", "Sato", "Singh", "Kapoor"
]



# ------------------------------------------------------------
# 3. LOAD PROGRAMMES FROM DATABASE
# ------------------------------------------------------------
# Retrieve all study programmes that have already been inserted into the database by seed_programmes.py
#
# Store them in a dictionary so that each programme can be found using its study level and official programme code.
# ------------------------------------------------------------

def load_programmes(db):
    """Load all study programmes into a dictionary keyed by study level and programme code."""

    programmes = db.query(Programme).all()

    programme_lookup = {}

    for programme in programmes:

        # Use the study level and programme code together as the key.
        # This identifies the programme that belongs to a specific
        # study level and avoids relying on the programme name.
        key = (
            programme.study_level,
            programme.programme_code
        )

        programme_lookup[key] = programme

    return programme_lookup


# ------------------------------------------------------------
# 4. SELECT PROGRAMMES ACCORDING TO DISTRIBUTION
# ------------------------------------------------------------
# The number of entries for each programme comes from profile_distribution.py
# The list is shuffled so that profiles are not generated in separate blocks by study level or programme.
# ------------------------------------------------------------

def create_programme_pool(programme_lookup):
    """Create a shuffled list of programmes, following the distribution in profile_distribution.py."""

    programme_pool = []

    # Connect each study level to its calculated programme counts
    distributions = {
    StudyLevelOptions.ASSESSMENT: ASSESSMENT_COUNTS,
    StudyLevelOptions.BACHELOR: BACHELOR_COUNTS,
    StudyLevelOptions.MASTER: MASTER_COUNTS
    }

    for study_level, programme_counts in distributions.items():

        for programme_code, count in programme_counts.items():

            # Find the corresponding programme in the database
            key = (study_level, programme_code)

            programme = programme_lookup.get(key)

            if programme is None:
                raise ValueError(
                    f"Programme not found: {study_level} - {programme_code}"
                )

            programme_pool.extend([programme] * count)

    random.shuffle(programme_pool)

    return programme_pool


# ------------------------------------------------------------
# 5. GENERATE UNIQUE STUDENT NAMES
# ------------------------------------------------------------
# Randomly combine first and last names.
# Avoid assigning the same full name to multiple profiles.
# ------------------------------------------------------------

def generate_unique_name(used_names):
    """Combine a random first and last name that has not been used yet."""

    # Limit the number of attempts in case very few unused name combinations are left
    max_attempts = 1000

    for _ in range(max_attempts):

        first_name = random.choice(FIRST_NAMES)
        last_name = random.choice(LAST_NAMES)

        full_name = (first_name, last_name)

        if full_name not in used_names:
            # Remember this combination before returning it
            used_names.add(full_name)

            return first_name, last_name

    raise ValueError("Could not generate another unique student name.")


# ------------------------------------------------------------
# 6. GENERATE STUDENT PROFILE INFORMATION
# ------------------------------------------------------------
# Generate realistic values for age, gender, semester,
# exchange student status and preferred work style.
# ------------------------------------------------------------

def generate_profile_information(study_level):
    """Generate age, gender, semester, exchange status and work style for one student."""

    # Determine the age range based on the student's study level.
    # The study level is stored as an Enum, so we use its .value
    # to compare it with the corresponding text value.

    study_level_name = study_level.value

    # Set an age range according to the student's study level
    # The ranges are based on typical ages for students in each study level
    if study_level_name == "Assessment":
        age = random.randint(17, 25)

    elif study_level_name == "Bachelor":
        age = random.randint(19, 30)

    else:
        age = random.randint(21, 35)

    # Randomly select one of the predefined gender options (see models.py)
    gender = random.choice(list(GenderOptions))

    # Randomly select preferred work style.
    work_style = random.choice(list(WorkStyleOptions))

    # Randomly determine whether the student is an exchange student.
    # The weighting is set to 15% for exchange students and 85% for non-exchange students
    exchange_student = random.choices(
        [True, False],
        weights=[15, 85],
        k=1
    )[0]

    # Determine the semester range based on the student's study level.
    # The ranges are based on typical semester counts for students in each study level at HSG
    if study_level_name == "Assessment":
        semester = random.randint(1, 4)

    elif study_level_name == "Bachelor":
        semester = random.randint(1, 10)

    else:
        semester = random.randint(1, 8)

    # Return all generated values together in a dictionary
    # The dictionary is used later when creating the Student record
    return {
        "age": age,
        "gender": gender,
        "semester": semester,
        "exchange_student": exchange_student,
        "work_style": work_style
    }

# ------------------------------------------------------------
# 6.1 REPAIR EXISTING STUDENT PROFILES
# ------------------------------------------------------------
# Check existing student profiles and correct age or semester
# values that fall outside the valid ranges for their study level.
#
# This function does not generate new students.
# It only changes age and semester values when necessary.
# All other student information and database assignments remain unchanged.
# ------------------------------------------------------------

def repair_existing_profiles():
    """Correct age and semester values of existing students that are outside the valid ranges."""

    db = SessionLocal()

    try:
        # Load all students together with their assigned programmes.
        student_profiles = (
            db.query(Student, Programme)
            .join(
                Programme,
                Student.programme_id == Programme.programme_id
            )
            .all()
        )

        # Define the valid age and semester ranges for each study level.
        profile_ranges = {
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

        repaired_ages = 0
        repaired_semesters = 0

        # Check every student against the rules for their study level.
        for student, programme in student_profiles:

            ranges = profile_ranges[programme.study_level]

            min_age, max_age = ranges["age"]
            min_semester, max_semester = ranges["semester"]

            # Replace the age only if it is outside the valid range.
            if not min_age <= student.age <= max_age:
                student.age = random.randint(min_age, max_age)
                repaired_ages += 1

            # Replace the semester only if it is outside the valid range.
            if not min_semester <= student.semester <= max_semester:
                student.semester = random.randint(
                    min_semester,
                    max_semester
                )
                repaired_semesters += 1

        # Save the corrected values in the database.
        db.commit()

        print("========================================")
        print("PROFILE REPAIR COMPLETED")
        print("========================================")
        print(f"Students checked: {len(student_profiles)}")
        print(f"Age values repaired: {repaired_ages}")
        print(f"Semester values repaired: {repaired_semesters}")
        print("========================================")

    except Exception:
        # Undo all changes if an error occurs.
        db.rollback()
        raise

    finally:
        # Close the database connection.
        db.close()

# ------------------------------------------------------------
# 7. CREATE A SINGLE STUDENT PROFILE
# ------------------------------------------------------------
# Combine the generated name, programme and personal information into one database student record.
# 
# The record is added to the database session but is not permanently saved until the session is committed.
# ------------------------------------------------------------

def create_student_profile(db, programme, used_names):
    """Create one student record and add it to the database session (not yet saved)."""

    # Generate a unique first and last name.
    first_name, last_name = generate_unique_name(used_names)

    # Generate personal information based on the study level.
    profile_information = generate_profile_information(
        programme.study_level
    )

    # Create a new student database object.
    student = Student(
        first_name=first_name,
        last_name=last_name,
        age=profile_information["age"],
        gender=profile_information["gender"],
        semester=profile_information["semester"],
        exchange_student=profile_information["exchange_student"],
        work_style=profile_information["work_style"],
        programme_id=programme.programme_id
    )

    # Add the student to the database session.
    db.add(student)

    return student


# ------------------------------------------------------------
# 8. GENERATE ALL STUDENT PROFILES
# ------------------------------------------------------------
# Generate all 2'000 student profiles and save them to the database.
# Main function for generating the complete set of student profiles.
#
# It checks whether students already exist, loads the programmes,
# creates the programme distribution and generates one student
# for every entry in the programme pool.
#
# All generated profiles are saved together in one database transaction.
# ------------------------------------------------------------

def generate_all_profiles():
    """Main function: generate one student for every entry in the programme pool and save them all."""

    db = SessionLocal()

    try:
        # Check whether student profiles already exist
        # This prevents accidentally generating duplicate datasets
        existing_students = db.query(Student).count()

        if existing_students > 0:
            raise ValueError(
                f"The database already contains {existing_students} students. "
                "Please clear the student table before generating new profiles."
            )

        # Load all programmes from the database
        programme_lookup = load_programmes(db)

        # Create a list containing the exact programme distribution
        programme_pool = create_programme_pool(programme_lookup)

        # Keep track of names that have already been used
        used_names = set()

        # Generate all student profiles
        for programme in programme_pool:

            create_student_profile(
                db,
                programme,
                used_names
            )

        # Save all generated profiles to the database
        db.commit()

        print(f"Successfully generated {len(programme_pool)} student profiles!")

    except Exception:
        # Undo database changes if something goes wrong
        db.rollback()
        raise

    finally:
        # Always close the database connection
        db.close()

# ------------------------------------------------------------
# 9. RUN THE PROFILE GENERATOR
# ------------------------------------------------------------
# This condition ensures that generate_all_profiles() is only executed when this file is started directly.
#
# If another file imports functions from this file, the profiles will not be generated automatically.
# ------------------------------------------------------------
if __name__ == "__main__":
    generate_all_profiles()
