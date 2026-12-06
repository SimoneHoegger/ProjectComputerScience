
# ============================================================
# HSG CONNECT - DATABASE MODELS
# ============================================================
# This file defines the structure of the HSG Connect database.
#
# Each database table is represented by a Python class.
# The tables store student profiles and the selectable
# options that students can use when creating their profiles.
# ============================================================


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
from database.database import Base


# ============================================================
# 1. FIXED PROFILE OPTIONS
# ============================================================
# These definitions establish which options are available
# for certain fields in a student profile.
#
# Using predefined options prevents inconsistent values
# such as different spellings for the same selection.
# ============================================================


# Gender options available when creating a student profile.
class GenderOptions(PythonEnum):
    MALE = "male"
    FEMALE = "female"
    NON_BINARY = "non-binary"
    PREFER_NOT_TO_SAY = "prefer not to say"


# Preferred working style of a student.
class WorkStyleOptions(PythonEnum):
    ALONE = "I prefer working alone"
    GROUP = "I prefer working with others"
    BOTH = "I enjoy both equally"


# Indicates whether a student is participating
# in an exchange programme.
class ExchangeOptions(PythonEnum):
    YES = "yes"
    NO = "no"


# Available study levels at the University of St. Gallen.
class StudyLevelOptions(PythonEnum):
    ASSESSMENT = "Assessment"
    BACHELOR = "Bachelor"
    MASTER = "Master"




# ============================================================
# 2. INTERESTS TABLE
# ============================================================
# This table contains all interests that students can select
# when creating their HSG Connect profiles.
#
# Each interest is stored only once in this table.
# Multiple students can select the same interest.
# This avoids storing duplicate interest names in the database.
# ============================================================

class Interest(Base):

    # Name of the database table
    __tablename__ = "interests"

    # Unique identification number for each interest.
    # The database generates this number automatically.
    interest_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Name of the interest displayed to students.
    # Each interest must have a name.
    interest_name = Column(String, unique=True, nullable=False)




# ============================================================
# 3. LANGUAGES TABLE
# ============================================================
# This table contains all languages that students can select
# when creating their HSG Connect profiles.
#
# Each language is stored only once.
# Multiple students can select the same language.
# This allows students to find others who speak
# the same languages.
# ============================================================

class Language(Base):

    # Name of the database table
    __tablename__ = "languages"

    # Unique identification number for each language.
    # The database generates this number automatically.
    language_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Name of the language displayed to students.
    # Each language must have a name and can only be stored once.
    language_name = Column(String, unique=True, nullable=False)





# ============================================================
# 4. GOALS TABLE
# ============================================================
# This table stores the reasons why students are looking
# to connect with other students on HSG Connect.
#
# In the frontend, students will see the question:
# "Why are you looking for friends?"
#
# Students can select multiple goals that describe what
# they are looking for. Each available goal is stored only
# once in this table and can be selected by multiple students.
# ============================================================

class Goal(Base):

    # Name of the database table
    __tablename__ = "goals"

    # Unique identification number for each goal.
    # The database generates this number automatically.
    goal_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Description of the goal displayed to students.
    # Each goal must have a unique name.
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
# With 7 weekdays and 4 time periods, there are 28 possible
# availability slots.
# ============================================================

class AvailabilitySlot(Base):

    # Name of the database table
    __tablename__ = "availability_slots"

    # Unique identification number for each availability slot.
    # The database generates this number automatically.
    slot_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Weekday of the availability slot.
    # Possible values: Monday, Tuesday, Wednesday, Thursday,
    # Friday, Saturday or Sunday.
    day = Column(String, nullable=False)

    # Time period of the availability slot.
    # Possible values: Morning, Lunch break, Afternoon or Evening.
    time_slot = Column(String, nullable=False)

    # Prevents the same weekday and time period combination
    # from being stored more than once.
    __table_args__ = (
        UniqueConstraint("day", "time_slot"),
    )




# ============================================================
# 6. PROGRAMMES TABLE
# ============================================================
# This table stores the degree programmes offered at the
# University of St. Gallen (HSG).
#
# Each programme is stored only once and can be assigned
# to multiple student profiles.
#
# The table also records the study level of each programme,
# such as Assessment, Bachelor or Master.
# ============================================================

class Programme(Base):

    # Name of the database table
    __tablename__ = "programmes"

    # Unique identification number for each programme.
    # The database generates this number automatically.
    programme_id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # Official name of the degree programme.
    # Bachelor BLE and Master MLE are examples of programme names, that share the same abbreviation. Therefore, programme names are not unique.
    programme_name = Column(String, nullable=False)

    # Official or commonly used abbreviation of the programme.
    # This field is optional because not every programme
    # necessarily has an abbreviation.
    programme_code = Column(String, nullable=True)

    # Study level to which the programme belongs.
    # Possible values are defined in StudyLevelOptions above.
    study_level = Column(Enum(StudyLevelOptions), nullable=False)


# ============================================================
# 7. COURSES TABLE
# ============================================================
# This table stores the courses offered by the University
# of St. Gallen.
#
# Students can select the courses they are currently taking
# in their HSG Connect profile.
# Only active courses will be available for selection.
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

    # Official name of the course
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
# Every student has one profile in HSG Connect.
# Each student belongs to one study programme.
# The programme_id connects the student to the Programmes table.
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
    work_style = Column(
        Enum(WorkStyleOptions),
        nullable=False
    )

    # Connects the student to their study programme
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
# This table connects students with the courses they attend.
#
# One student can attend multiple courses.
# One course can be attended by multiple students.
#
# Each row represents one student-course combination.
# ============================================================

student_courses = Table(
    "student_courses",
    Base.metadata,

    # Identifies the student
    Column(
        "student_id",
        Integer,
        ForeignKey("students.student_id"),
        primary_key=True
    ),

    # Identifies the course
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
# This table connects study programmes with their mandatory
# courses for a specific academic year.
#
# One programme can have multiple mandatory courses.
# One course can belong to multiple study programmes.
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
# 10. STUDENT INTERESTS ASSOCIATION TABLE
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
# 11. STUDENT LANGUAGES ASSOCIATION TABLE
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
# 12. STUDENT GOALS ASSOCIATION TABLE
# ============================================================
# This table connects students with their selected goals.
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
# 13. STUDENT AVAILABILITY ASSOCIATION TABLE
# ============================================================
# This table connects students with their available
# weekdays and time periods.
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
# 14. CONTACT REQUESTS TABLE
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
