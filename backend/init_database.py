#!/usr/bin/env python3
"""
Database Initialization Script
Creates all database tables and sets up initial data
"""

import os
import sys
import logging
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Add the parent directory to the path so we can import from database
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import Base, User, UserStatus, UserRole
from database.db_config import get_database_url

# Configure logging for CLI script
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'  # Simple format for user-facing CLI output
)
logger = logging.getLogger(__name__)

def create_tables():
    """Create all database tables"""
    try:
        # Load environment variables
        load_dotenv()

        # Get database URL
        database_url = get_database_url()

        logger.info("Connecting to database...")
        engine = create_engine(database_url, echo=True)

        logger.info("Creating database tables...")
        Base.metadata.create_all(engine)

        logger.info("Database tables created successfully!")
        return True

    except SQLAlchemyError as e:
        logger.error(f"ERROR: Database error: {e}")
        return False
    except Exception as e:
        logger.error(f"ERROR: {e}")
        return False

def create_demo_user():
    """Create a demo user for testing"""
    try:
        from database.db_config import get_db

        db = next(get_db())

        # Check if demo user already exists
        existing_user = db.query(User).filter_by(email='demo@example.com').first()
        if existing_user:
            logger.info("Demo user already exists")
            return True

        # Create demo user
        demo_user = User(
            username='demo',
            email='demo@example.com',
            first_name='Demo',
            last_name='User',
            status=UserStatus.ACTIVE,
            role=UserRole.USER,
            email_verified=True
        )
        demo_user.password = 'Demo123!'  # This will be hashed automatically

        db.add(demo_user)
        db.commit()

        logger.info("Demo user created successfully!")
        logger.info("   Email: demo@example.com")
        logger.info("   Password: Demo123!")

        return True

    except SQLAlchemyError as e:
        logger.error(f"❌ Error creating demo user: {e}")
        db.rollback()
        return False
    except Exception as e:
        logger.error(f"ERROR: {e}")
        return False
    finally:
        db.close()

def main():
    """Main initialization function"""
    logger.info("Initializing Stock Analysis Database")
    logger.info("=" * 50)

    # Create tables
    if not create_tables():
        logger.error("Failed to create database tables")
        sys.exit(1)

    # Create demo user
    if not create_demo_user():
        logger.error("Failed to create demo user")
        sys.exit(1)

    logger.info("\nDatabase initialization completed successfully!")
    logger.info("\nYou can now:")
    logger.info("1. Start the backend server: python run.py")
    logger.info("2. Login with demo@example.com / Demo123!")
    logger.info("3. Or register a new account")

if __name__ == "__main__":
    main()