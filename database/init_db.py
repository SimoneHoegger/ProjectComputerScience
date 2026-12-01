# ============================================================
# INITIALIZE HSG CONNECT DATABASE
# ============================================================

# Import the database table creation function
from database.database import create_tables

# Import all models so SQLAlchemy knows which tables exist
from database import models


# Create missing database tables without deleting existing data
create_tables()


# Confirm success
print("HSG Connect database tables checked successfully!")