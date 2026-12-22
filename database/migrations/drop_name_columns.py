"""
Database Migration: Drop first_name and last_name columns from users table

This migration removes the first_name and last_name columns that are no longer needed.
Run this script to update your existing database.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from sqlalchemy import text
from database.db_config import DatabaseConfig
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate():
    """Drop first_name and last_name columns from users table"""
    db_config = DatabaseConfig()
    db_config.init_db()
    engine = db_config.engine

    try:
        with engine.connect() as conn:
            # Check if columns exist before dropping
            logger.info("Checking for first_name and last_name columns...")

            # For PostgreSQL
            check_query = text("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'users'
                AND column_name IN ('first_name', 'last_name')
            """)

            result = conn.execute(check_query)
            existing_columns = [row[0] for row in result]

            if not existing_columns:
                logger.info("Columns first_name and last_name do not exist. Migration not needed.")
                return

            # Drop columns
            for column in existing_columns:
                logger.info(f"Dropping column: {column}")
                drop_query = text(f"ALTER TABLE users DROP COLUMN IF EXISTS {column}")
                conn.execute(drop_query)
                conn.commit()
                logger.info(f"Successfully dropped column: {column}")

            logger.info("Migration completed successfully!")

    except Exception as e:
        logger.error(f"Migration failed: {e}")
        raise


def rollback():
    """Rollback: Re-add first_name and last_name columns"""
    db_config = DatabaseConfig()
    db_config.init_db()
    engine = db_config.engine

    try:
        with engine.connect() as conn:
            logger.info("Rolling back migration...")

            # Add columns back
            logger.info("Adding first_name column...")
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS first_name VARCHAR(100)"))

            logger.info("Adding last_name column...")
            conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_name VARCHAR(100)"))

            conn.commit()
            logger.info("Rollback completed successfully!")

    except Exception as e:
        logger.error(f"Rollback failed: {e}")
        raise


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Database migration for dropping name columns")
    parser.add_argument(
        '--rollback',
        action='store_true',
        help='Rollback the migration (restore columns)'
    )

    args = parser.parse_args()

    if args.rollback:
        logger.info("Starting rollback...")
        rollback()
    else:
        logger.info("Starting migration...")
        migrate()
