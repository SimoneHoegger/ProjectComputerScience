# ############################################################
# DATABASE CONNECTION
# ############################################################
# This file connects the HSG Connect application to its database
#
# The database stores all information used in the project, such as:
# - Student profiles
# - Study programmes and courses
# - Interests and languages
# - Social goals and availability
#
# Other files use the connection and settings defined here
# whenever they need to access or work with this information.
#
# Claude Code was used to implement the SQLite transaction handling in Section 2b.
# ############################################################


# Import the tools needed to connect Python to the database and manage the database tables and sessions.
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker


# ------------------------------------------------------------
# 1. DEFINE THE DATABASE LOCATION
# ------------------------------------------------------------
# This section determines where the HSG Connect database is stored.
# By default, the database file is located in this folder and is called "hsg_connect.db".

import os
from pathlib import Path

DATABASE_PATH = Path(
    os.environ.get("HSG_CONNECT_DB") or Path(__file__).resolve().parent / "hsg_connect.db"
)
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


# ------------------------------------------------------------
# 2. CREATE THE DATABASE ENGINE
# ------------------------------------------------------------
# The engine is responsible for managing the connection between our Python application and the SQLite database.
#
# Other files use it indirectly whenever they need to retrieve or save information.
engine = create_engine(DATABASE_URL)


# ------------------------------------------------------------
# 2b. CONFIGURE DATABASE TRANSACTIONS
# ------------------------------------------------------------
# Python's sqlite3 driver starts transactions late, which can make
# two simultaneous writers miss each other's changes. This is the
# recipe from the SQLAlchemy documentation: we start transactions
# ourselves. A connection created with
#     engine.execution_options(sqlite_immediate=True)
# uses BEGIN IMMEDIATE, which takes the write lock before reading.
# The matching code (logic/matching.py) uses this, so its reads
# and writes cannot be interleaved with another writer's.
#
# Registered on every SQLite engine.
# --- AI NOTE (Simone) ------------------------------------------------
# AI used: Claude (Anthropic), in Claude Code (VS Code), 6 December 2026. Claude wrote the two functions below.
# What I asked Claude (roughly): part of "Build a ... double opt-in matching system". A test
#   showed that two students saying yes at the same moment could be handled wrong.
# What I changed: Nothing.
# Idea comes from: SQLAlchemy documentation (SQLite transactions, 'BEGIN IMMEDIATE').
# What it does: Lets the matching code lock the database while it writes, so two clicks at the
#   same moment create exactly one match.
# ----------------------------------------------------------------------

@event.listens_for(Engine, "connect")
def _sqlite_manual_transactions(dbapi_connection, connection_record):
    """Turn off sqlite3's own transaction handling, so SQLAlchemy starts transactions itself."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        dbapi_connection.isolation_level = None

# Start a normal transaction or, when requested,
# reserve the database for a write operation immediately.
@event.listens_for(Engine, "begin")
def _sqlite_begin(conn):
    """Start each transaction with BEGIN, or BEGIN IMMEDIATE when the write lock is requested."""
    if conn.dialect.name == "sqlite":
        immediate = conn.get_execution_options().get("sqlite_immediate")
        conn.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")


# ------------------------------------------------------------
# 3. DEFINE THE BASE FOR DATABASE TABLES
# ------------------------------------------------------------
# Base is the foundation for all database tables that
# we will define in models.py using SQLAlchemy.
#
# Each table (for example, students, courses or interests)
# will be represented by a Python class that inherits
# from this Base.
Base = declarative_base()


# ------------------------------------------------------------
# 4. CONFIGURE DATABASE SESSIONS
# ------------------------------------------------------------
# A session represents a working connection through which
# our application can interact with the database.
#
# For example, we will use sessions to:
# - Add newly generated student profiles.
# - Retrieve existing student profiles.
# - Update profile information.
#
# SessionLocal is a template that creates new database
# sessions whenever another part of the application needs one.
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# ------------------------------------------------------------
# 5. CREATE ALL DATABASE TABLES
# ------------------------------------------------------------
# This function creates all database tables defined in models.py.
#
# It is used when the database is initialized.

# Existing tables are not automatically changed or deleted.
# If a table already exists, SQLAlchemy leaves it unchanged.
# This allows us to safely call this function when starting
# the application.
def create_tables():
    """Create all tables defined in models.py; existing tables are left unchanged."""
    Base.metadata.create_all(bind=engine)

