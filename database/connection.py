from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from config.app_config import get_config

# Example: Use an SQLite database for simplicity
DATABASE_URL = get_config().DB_URI

# Create the engine
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Create a configured session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Dependency to provide a database session
def get_db():
    db = SessionLocal()
    try:
        return db
    finally:
        db.close()
