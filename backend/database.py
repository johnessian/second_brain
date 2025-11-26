from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import os
from dotenv import load_dotenv

# Load database URL from environment variable
DATABASE_URL = os.getenv("DATABASE_URL")
# Default to original SQLite path if not set

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False} # Needed for SQLite
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Note: get_db() dependency has been moved to backend/dependencies.py
# This is the single source of truth with proper exception handling.
