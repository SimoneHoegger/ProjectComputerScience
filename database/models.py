# ############################################################
# DATABASE MODELS
# ############################################################
# This file defines the structure of database.
#
# Each database table is represented by a Python class.
# The tables store student profiles and and the options students can choose when creating their profiles.
#
# The tables are connected so that information (e.g. a student's programme, courses, interests and languages)
# can be linked to the correct student.
# ############################################################

# --- AI NOTE (Melanie) ------------------------------------------------
# AI used: ChatGPT (OpenAI), during the development of HSG Connect.
# What I asked ChatGPT (roughly): Help me design the database
#   structure for storing student profiles, study programmes,
#   courses and their preferences.
# My contribution:  Decided what information we need to save.
#   For example, students have a name, age, gender, semester
#   and study programme. I also chose the available options,
#   such as gender options and work styles.
# What it does: Defines the database tables, their columns and
#   the relationships between them. This allows student profiles
#   to be connected to their programmes, courses, interests,
#   languages, goals and availability.
# ----------------------------------------------------------------------

# Import the tools needed to define the database tables, the information stored in them and the connections between them.
# Import Enum to define fixed sets of selectable options.
# Import SQLAlchemy tools to define database tables and columns.
from enum import Enum as PythonEnum

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    Enum,
    UniqueConstraint,
    Table,
    DateTime,
    CheckConstraint,
    Index,
    Text,
    func,
)
from sqlalchemy.orm import relationship

# Import the database foundation from database.py.
# All database tables in this file are based on Base.
from database.database import Base


# ============================================================
# 1. FIXED PROFILE OPTIONS
# ============================================================
# These are predefined options for certain student profile fields, such as:
# gender, working style and study level.
#
# Using predefined options prevents inconsistent values such as different spellings for the same selection.
# They ensure that students can only select from the options defined.
# ============================================================


# Gender options available when creating a student profile
class GenderOptions(PythonEnum):
    MALE = "male"
    FEMALE = "female"
    NON_BINARY = "non-binary"
    PREFER_NOT_TO_SAY = "prefer not to say"


# Options describing how a student prefers to work
class WorkStyleOptions(PythonEnum):
    ALONE = "I prefer working alone"
    GROUP = "I prefer working with others"
    BOTH = "I enjoy both equally"


# Indicates whether a student is participating in an exchange programme
class ExchangeOptions(PythonEnum):
    YES = "yes"
    NO = "no"


# Available study levels at the University of St. Gallen
# These options are also used to categorise study programmes with their mandatory courses
class StudyLevelOptions(PythonEnum):
    ASSESSMENT = "Assessment"
    BACHELOR = "Bachelor"
    MASTER = "Master"


# ============================================================
# 2. INTERESTS TABLE
# ============================================================
# This table contains all interests that students can select when creating their profiles
#
# Each interest is stored only once in this table.
# Multiple students can select the same interest. For example, several students can select "Music".
# ============================================================

class Interest(Base):
    # Name of the database table
    __tablename__ = "interests"

    # Unique identification number for each interest
    # The database generates this number automatically
    interest_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Name of the interest displayed in the frontend
    # Each interest must have a name and can only be stored once
    interest_name = Column(String, unique=True, nullable=False)


# ============================================================
# 3. LANGUAGES TABLE
# ============================================================
# This table contains all languages that students can select when creating their profiles
#
# Each language is stored only once.
# Multiple students can select the same language.
# This allows students to find others who speak the same languages.
# ============================================================

class Language(Base):

    # Name of the database table
    __tablename__ = "languages"

    # Unique identification number for each language
    # The database generates this number automatically
    language_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Name of the language displayed in the frontend
    # Each language must have a name and can only be stored once
    language_name = Column(String, unique=True, nullable=False)


# ============================================================
# 4. GOALS TABLE
# ============================================================
# This table stores the reasons why students are looking to connect with other students from HSG
#
# In the frontend, the User will see the question: "Why are you looking for friends?"
#
# Students can select multiple goals that describe what they are looking for. 
# Each available goal is stored only once in this table and can be selected by multiple students.
# ============================================================

class Goal(Base):

    # Name of the database table
    __tablename__ = "goals"

    # Unique identification number for each goal
    # The database generates this number automatically
    goal_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Description of the goal displayed in the frontend
    # Each goal must have a unique name
    goal_name = Column(String, unique=True, nullable=False)


# ============================================================
# 5. AVAILABILITY SLOTS TABLE
# ============================================================
# This table defines all possible combinations of weekdays 
# and time periods that students can select in their profiles.
#
# The frontend allows students to indicate when they are
# available to meet other students.
#
# Each combination of a weekday and a time period is stored
# only once. For example:
# Monday - Morning
# Monday - Afternoon
# Tuesday - Evening
#
# With 7 weekdays and 4 time periods, there are 28 possible availability slots.
# ============================================================

class AvailabilitySlot(Base):

    # Name of the database table
    __tablename__ = "availability_slots"

    # Unique identification number for each availability slot
    # The database generates this number automatically
    slot_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Weekday of the availability slot.
    # Possible values: Monday, Tuesday, Wednesday, Thursday, Friday, Saturday or Sunday.
    day = Column(String, nullable=False)

    # Time period of the availability slot
    # Possible values: Morning, Lunch break, Afternoon or Evening.
    time_slot = Column(String, nullable=False)

    # Prevents the same weekday and time period combination from being stored more than once.
    __table_args__ = (
        UniqueConstraint("day", "time_slot"),
    )


# ============================================================
# 6. PROGRAMMES TABLE
# ============================================================
# This table stores the degree programmes offered at the University of St. Gallen (HSG).
#
# Each programme is stored only once and can be assigned to multiple student profiles.
#
# The table also records the study level of each programme,
# such as Assessment, Bachelor or Master.
# ============================================================

class Programme(Base):

    # Name of the database table
    __tablename__ = "programmes"

    # Unique identification number for each programme
    # The database generates this number automatically
    programme_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Official name of the degree programme
    # Programme names do not have to be unique
    # The study level is used to distinguish programmes with the same name at different study levels e.g. BLE and MLE
    programme_name = Column(String, nullable=False)

    # Official or commonly used abbreviation of the programme
    # This field is optional because not every programme necessarily has an abbreviation
    programme_code = Column(String, nullable=True)

    # Study level to which the programme belongs
    # The available options are defined in StudyLevelOptions above
    study_level = Column(Enum(StudyLevelOptions), nullable=False)


# ============================================================
# 7. COURSES TABLE
# ============================================================
# This table stores the courses offered by the University of St. Gallen
#
# Students can select the courses they are currently taking when creating their profiles
# ============================================================

class Course(Base):
    __tablename__ = "courses"

    # Internal unique ID for each course in our database
    course_id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True
    )

    # Official course ID from the HSG course catalogue
    hsg_course_id = Column(
        String,
        nullable=True
    )

    # Official name of the course displayed in the frontend
    course_name = Column(
        String,
        nullable=False
    )

    # Study level for which the course is offered
    study_level = Column(
        Enum(StudyLevelOptions),
        nullable=False
    )

    # Indicates whether students can currently select this course
    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )


# ============================================================
# 8. STUDENTS TABLE
# ============================================================
# This table stores the basic information about each student.
#
# It stores the basic information for every student profile, such as:
# - name
# - age
# - gender
# - semester
# - working style

# Every student has one profile in HSG Connect
# Each student belongs to one study programme
# ============================================================

class Student(Base):
    __tablename__ = "students"

    # Unique ID for each student in our database
    student_id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True
    )

    # First name of the student
    first_name = Column(
        String,
        nullable=False
    )

    # Last name of the student
    last_name = Column(
        String,
        nullable=False
    )

    # Age of the student
    age = Column(
        Integer,
        nullable=False
    )

    # Gender selected by the student
    # The available options are defined in GenderOptions above
    gender = Column(
        Enum(GenderOptions),
        nullable=False
    )

    # Current semester of the student
    semester = Column(
        Integer,
        nullable=False
    )

    # Indicates whether the student is an exchange student
    exchange_student = Column(
        Boolean,
        default=False,
        nullable=False
    )

    # Preferred way of working with other students
    # The available options are defined in WorkStyleOptions above
    work_style = Column(
        Enum(WorkStyleOptions),
        nullable=False
    )

    # Connects the student to their study programme
    # The value refers to the programme_id in the Programmes table
    programme_id = Column(
        Integer,
        ForeignKey("programmes.programme_id"),
        nullable=False
    )

    # Login email of a real user (from Google login).
    # Synthetic profiles have no email, so the column is optional.
    # A unique index on this column is created by database/migrate.py.
    email = Column(
        String,
        nullable=True
    )

    # --- AI NOTE (Simone) ------------------------------------------------
    # AI used: Claude (Anthropic), in Claude Code (VS Code), 6 December 2026. Claude added this column.
    # What I asked Claude (roughly): part of "Build a ... double opt-in matching system" (inactive
    #   students must not be suggested).
    # What I changed: Nothing.
    # ----------------------------------------------------------------------

    # Inactive students are never suggested to anyone (see logic/matching.py).
    # Added to existing databases by database/migrate.py.
    is_active = Column(
        Boolean,
        default=True,
        server_default="1",
        nullable=False
    )

    # Convenient access to the linked rows. The association
    # tables are referenced by name because they are defined
    # further down in this file.
    programme = relationship("Programme")
    courses = relationship("Course", secondary="student_courses")
    interests = relationship("Interest", secondary="student_interests")
    languages = relationship("Language", secondary="student_languages")
    goals = relationship("Goal", secondary="student_goals")
    availability = relationship("AvailabilitySlot", secondary="student_availability")






# --------------- Verbindungstabellen ----------------------------------------


# ============================================================
# 9. STUDENT COURSES ASSOCIATION TABLE
# ============================================================
# This table connects students with the courses they attend
#
# One student can attend multiple courses, and the same course can be selected by many different students
#
# Each row represents one student-course combination.
# ============================================================

student_courses = Table(
    "student_courses",
    Base.metadata,

    # Identifies the student who selected the course
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the selected course
    Column(
        "course_id",
        Integer,
        ForeignKey("courses.course_id"),
        primary_key=True
    )
)


# ============================================================
# 10. PROGRAMME COURSES ASSOCIATION TABLE
# ============================================================
# This table connects study programmes with their mandatory courses
#
# One programme can have multiple mandatory courses.
# One course can belong to multiple study programmes.
#
# Each row represents one programme-course combination.
# ============================================================

# Association table linking study programmes to their mandatory courses
programme_courses = Table(
    "programme_courses", Base.metadata,

    # Identifies the study programme
    Column("programme_id", Integer, ForeignKey("programmes.programme_id"),
        primary_key=True),

    # Identifies the mandatory course
    Column("course_id", Integer, ForeignKey("courses.course_id"),
        primary_key=True),
)


# ============================================================
# 11. STUDENT INTERESTS ASSOCIATION TABLE
# ============================================================
# This table connects students with their interests.
#
# One student can select multiple interests.
# One interest can be selected by multiple students.
#
# Each row represents one student-interest combination.
# ============================================================

student_interests = Table(
    "student_interests",
    Base.metadata,

    # Identifies the student
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the selected interest
    Column(
        "interest_id",
        Integer,
        ForeignKey("interests.interest_id"),
        primary_key=True
    )
)


# ============================================================
# 12. STUDENT LANGUAGES ASSOCIATION TABLE
# ============================================================
# This table connects students with the languages they speak.
#
# One student can speak multiple languages.
# One language can be spoken by multiple students.
#
# Each row represents one student-language combination.
# ============================================================

student_languages = Table(
    "student_languages",
    Base.metadata,

    # Identifies the student
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the selected language
    Column(
        "language_id",
        Integer,
        ForeignKey("languages.language_id"),
        primary_key=True
    )
)


# ============================================================
# 13. STUDENT GOALS ASSOCIATION TABLE
# ============================================================
# This table connects students with their selected social goals.
#
# One student can select multiple goals.
# One goal can be selected by multiple students.
#
# Each row represents one student-goal combination.
# ============================================================

student_goals = Table(
    "student_goals",
    Base.metadata,

    # Identifies the student
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the selected goal
    Column(
        "goal_id",
        Integer,
        ForeignKey("goals.goal_id"),
        primary_key=True
    )
)


# ============================================================
# 14. STUDENT AVAILABILITY ASSOCIATION TABLE
# ============================================================
# This table connects students with the days and time periods when they are available to meet
#
# One student can select multiple availability slots.
# One availability slot can be selected by multiple students.
#
# Each row represents one student-availability combination.
# ============================================================

student_availability = Table(
    "student_availability",
    Base.metadata,

    # Identifies the student
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the selected availability slot
    Column(
        "slot_id",
        Integer,
        ForeignKey("availability_slots.slot_id"),
        primary_key=True
    )
)


# ============================================================
# 15. CONTACT REQUESTS TABLE
# ============================================================
# Stores the "Contact this person" requests that a student
# sends to one of their matches.
#
# Each student can send at most one request to the same
# student. Clicking the button again withdraws the request.
# ============================================================

class ContactRequest(Base):
    __tablename__ = "contact_requests"

    request_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Student who sends the request
    from_student_id = Column(
        Integer,
        ForeignKey("students.student_id"),
        nullable=False
    )

    # Student who receives the request
    to_student_id = Column(
        Integer,
        ForeignKey("students.student_id"),
        nullable=False
    )

    # Time when the request was sent (UTC)
    created_at = Column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint("from_student_id", "to_student_id"),
    )


# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), 6 December 2026. Claude wrote the tables in this section.
# What I asked Claude (roughly): "Build a bidirectional, event-driven top-k (k = 10) recommendation
#   and double opt-in matching system: suggestions written when a student signs up, filters for
#   inactive and blocked students and exposure caps, bounded feeds, pending / accepted / dismissed
#   states and a matches table where each pair is stored only once." After Meli's database was in
#   the repo: "Refactor the matching model on top of the database."
# What I changed: Nothing by hand. 'explore' was added later for friend requests from the map.
# Idea comes from: The task description (suggestions table, one row per pair in matches).
# What it does: Stores who is suggested to whom, the answers, blocks and the friendships.
# ----------------------------------------------------------------------

# ============================================================
# 15. MATCHING: BLOCKS, SUGGESTIONS AND MATCHES
# ============================================================
# Used by logic/matching.py.
#
# - student_blocks: a blocked pair is never suggested again.
# - suggestions: directed edges "candidate is shown in viewer's
#   feed". Each side has its own state (pending / accepted /
#   dismissed). Written by the fan-out when a profile is saved.
# - matches: created when both directed edges are accepted.
#   Stored as (smaller id, larger id), so a pair exists once.
# ============================================================

class SuggestionState(PythonEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    DISMISSED = "dismissed"


class SuggestionSource(PythonEnum):
    OUTBOUND = "outbound"      # the new student's own top-k
    INBOUND = "inbound"        # the new student pushed into a candidate's feed
    RECIPROCAL = "reciprocal"  # restored because the other side accepted
    EXPLORE = "explore"        # friend request sent from the Explore map


class StudentBlock(Base):
    __tablename__ = "student_blocks"

    blocker_id = Column(Integer, ForeignKey("students.student_id"), primary_key=True)
    blocked_id = Column(Integer, ForeignKey("students.student_id"), primary_key=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())

    __table_args__ = (
        CheckConstraint("blocker_id <> blocked_id", name="ck_block_not_self"),
    )


class Suggestion(Base):
    __tablename__ = "suggestions"

    viewer_id = Column(Integer, ForeignKey("students.student_id"), primary_key=True)
    candidate_id = Column(Integer, ForeignKey("students.student_id"), primary_key=True)

    # Match score (0-100) when the suggestion was written.
    score = Column(Integer, nullable=False)
    state = Column(Enum(SuggestionState), nullable=False, default=SuggestionState.PENDING)
    source = Column(Enum(SuggestionSource), nullable=False)

    # Score breakdown as JSON at the time of the suggestion. Together
    # with the final state this is training data for a later ranker.
    features = Column(Text, nullable=False)
    model_version = Column(String, nullable=False)

    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())

    __table_args__ = (
        CheckConstraint("viewer_id <> candidate_id", name="ck_suggestion_not_self"),
        Index("ix_suggestions_feed", "viewer_id", "state", "score"),
        Index("ix_suggestions_exposure", "candidate_id", "state"),
    )


class Match(Base):
    __tablename__ = "matches"

    student_a = Column(Integer, ForeignKey("students.student_id"), primary_key=True)
    student_b = Column(Integer, ForeignKey("students.student_id"), primary_key=True)
    score = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.current_timestamp())

    __table_args__ = (
        # Canonical order (LEAST, GREATEST): together with the primary
        # key this allows each pair only once.
        CheckConstraint("student_a < student_b", name="ck_match_canonical"),
    )
