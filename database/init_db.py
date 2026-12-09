# ############################################################
# INITIALIZE DATABASE
# ############################################################
# This file makes sure that all database tables required exist
#
# It is usually run when setting up the database for the first time or 
# when new tables have been added to the models.
# Existing tables and their data are not deleted.
# ############################################################

# Import the database table creation function
from database.database import create_tables

# Import all database models.
# This makes sure SQLAlchemy knows which tables are defined
# in models.py before the tables are created.
from database import models

# Create all missing tables defined in the database models.
# Existing tables and their stored data remain unchanged.
create_tables()

# Confirm success
print("HSG Connect database tables checked successfully!")