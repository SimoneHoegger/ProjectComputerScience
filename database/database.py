# ============================================================
# DATABASE CONNECTION - HSG CONNECT
# ============================================================
# This file establishes the connection between our Python
# application and the SQLite database.
#
# The database will store all information required for HSG
# Connect, including student profiles, courses, interests,
# languages, goals and availability.
#
# Other Python files can use the connection defined here
# to read, create, update or delete information in the database.
# ============================================================


# Import the tools required to establish and manage
# a connection to the database.
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker


# ------------------------------------------------------------
# 1. DEFINE THE DATABASE LOCATION
# ------------------------------------------------------------
# SQLite is a database system that stores information in a
# single file on our computer.
#
# The following path specifies where this database file
# will be stored. If the file does not exist yet, SQLite
# will create it when the database is first accessed.
#
# The path is built from this file's location, so the app and
# the scripts find the same database no matter which folder
# they are started from.
import os
from pathlib import Path

# HSG_CONNECT_DB can point to another database file (used by the tests).
DATABASE_PATH = Path(
    os.environ.get("HSG_CONNECT_DB") or Path(__file__).resolve().parent / "hsg_connect.db"
)
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


# ------------------------------------------------------------
# 2. CREATE THE DATABASE ENGINE
# ------------------------------------------------------------
# The engine is responsible for managing the connection
# between our Python application and the SQLite database.
#
# Whenever our application needs to communicate with the
# database, the engine handles this communication.
engine = create_engine(DATABASE_URL)


# ------------------------------------------------------------
# 2b. TRANSACTIONS THAT LOCK THE DATABASE UP FRONT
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
# Registered on every SQLite engine (also the ones tests create).
@event.listens_for(Engine, "connect")
def _sqlite_manual_transactions(dbapi_connection, connection_record):
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        dbapi_connection.isolation_level = None


@event.listens_for(Engine, "begin")
def _sqlite_begin(conn):
    if conn.dialect.name == "sqlite":
        immediate = conn.get_execution_options().get("sqlite_immediate")
        conn.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")


# ------------------------------------------------------------
# 3. DEFINE THE BASE FOR DATABASE TABLES
# ------------------------------------------------------------
# Base is the foundation for all database tables that
# we will define using SQLAlchemy.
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
# CREATE ALL DATABASE TABLES
# ------------------------------------------------------------
# This function creates all database tables defined in models.py.
#
# If a table already exists, SQLAlchemy leaves it unchanged.
# This allows us to safely call this function when starting
# the application.
def create_tables():
    Base.metadata.create_all(bind=engine)

