# ############################################################
# This file inserts all HSG study programmes into the database
#
# The programme names are stored in English.
# Official programme abbreviations are retained.
#
# The programmes are divided into three study levels:
# Assessment, Bachelor and Master
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me put all HSG study
#   programmes into the database.
# My contribution: Collected the study programmes from HSG,
#   including their names and short forms, and sorted them
#   into Assessment, Bachelor and Master.
# What it does: Saves all HSG study programmes in the database.
#   Before adding a programme, it checks if it is already there.
#   This stops the same programme from being added twice.
# ----------------------------------------------------------------------

# Import the function used to connect to the database
from database.database import SessionLocal
from database.models import Programme, StudyLevelOptions


# ------------------------------------------------------------
# 1. DEFINE ALL STUDY PROGRAMMES
# ------------------------------------------------------------

programmes = [

    # --------------------------------------------------------
    # 1a. ASSESSMENT
    # --------------------------------------------------------

    {
        "programme_name": "Assessment in Economic Sciences",
        "programme_code": "ASSESSMENT-ES",
        "study_level": StudyLevelOptions.ASSESSMENT
    },
    {
        "programme_name": "Assessment in International Affairs",
        "programme_code": "ASSESSMENT-IA",
        "study_level": StudyLevelOptions.ASSESSMENT
    },
    {
        "programme_name": "Assessment in Law",
        "programme_code": "ASSESSMENT-LAW",
        "study_level": StudyLevelOptions.ASSESSMENT
    },
    {
        "programme_name": "Assessment in Computer Science",
        "programme_code": "ASSESSMENT-CS",
        "study_level": StudyLevelOptions.ASSESSMENT
    },
    
    # --------------------------------------------------------
    # 1b. BACHELOR
    # --------------------------------------------------------

    {
        "programme_name": "Business Administration",
        "programme_code": "BBWL",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
        "programme_name": "Economics",
        "programme_code": "BVWL",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
        "programme_name": "International Affairs",
        "programme_code": "BIA",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
        "programme_name": "Law and Economics",
        "programme_code": "BLE",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
        "programme_name": "Law",
        "programme_code": "BLaw",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
        "programme_name": "Computer Science",
        "programme_code": "BCS",
        "study_level": StudyLevelOptions.BACHELOR
    },
    {
    "programme_name": "Other Bachelor",
    "programme_code": "BACHELOR-OTHER",
    "study_level": StudyLevelOptions.BACHELOR
    },
    
    # --------------------------------------------------------
    # 1c. MASTER
    # --------------------------------------------------------

    {
        "programme_name": "Accounting and Corporate Finance",
        "programme_code": "MACFin",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Business Innovation",
        "programme_code": "MBI",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "General Management",
        "programme_code": "MGM",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Banking and Finance",
        "programme_code": "MBF",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Marketing Management",
        "programme_code": "MiMM",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "International Affairs and Governance",
        "programme_code": "MIA",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Law and Economics",
        "programme_code": "MLE",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Strategy and International Management",
        "programme_code": "SIM",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Law",
        "programme_code": "MLaw",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Economics",
        "programme_code": "MEcon",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Joint Medical Master",
        "programme_code": "JMM",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Quantitative Economics and Finance",
        "programme_code": "MiQE/F",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "Computer Science",
        "programme_code": "MCS",
        "study_level": StudyLevelOptions.MASTER
    },
    {
        "programme_name": "International Law",
        "programme_code": "MIL",
        "study_level": StudyLevelOptions.MASTER
    },
    {
    "programme_name": "Other Master",
    "programme_code": "MASTER-OTHER",
    "study_level": StudyLevelOptions.MASTER
    }
]


# ------------------------------------------------------------
# 2. INSERT PROGRAMMES INTO THE DATABASE
# ------------------------------------------------------------

# Open a database session to check existing programmes
# and insert any programmes that are still missing.
db = SessionLocal()

try:

    # Go through all programmes defined above
    for programme_data in programmes:

        # Check whether a programme with this abbreviation and study level is already stored in the database.
        existing_programme = db.query(Programme).filter_by(
            programme_code=programme_data["programme_code"],
            study_level=programme_data["study_level"]
        ).first()

        # Only add the programme if it does not already exist
        if existing_programme is None:
            db.add(Programme(**programme_data))

    # Save all new programmes to the database permanently
    db.commit()

    print("HSG study programmes inserted successfully!")

except Exception:

    # Undo all changes made during this session if an error occurs
    db.rollback()
    raise

finally:

    # Close the database session
    db.close()
