"""
Database Configuration and Session Management
Handles database connections, session lifecycle, and common operations
"""

import os
from contextlib import contextmanager
from typing import Optional
import logging

from sqlalchemy import create_engine, event, pool, text
from sqlalchemy.orm import sessionmaker, scoped_session, Session
from sqlalchemy.engine import Engine
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseConfig:
    """Database configuration and connection management"""
    
    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database configuration
        
        Args:
            database_url: PostgreSQL connection string. If not provided, 
                         will use DATABASE_URL from environment
        """
        # Try PostgreSQL first, fallback to SQLite for development
        if database_url:
            self.database_url = database_url
        else:
            self.database_url = os.getenv('DATABASE_URL')
            if not self.database_url:
                # Check if PostgreSQL is available
                try:
                    import psycopg2
                    # Try to connect to PostgreSQL
                    test_url = 'postgresql://Stocks:admin@localhost:5432/stocks_db'
                    engine = create_engine(test_url)
                    with engine.connect():
                        pass
                    self.database_url = test_url
                    logger.info("Using PostgreSQL database")
                except Exception:
                    # Fallback to SQLite for development
                    db_path = os.path.join(os.path.dirname(__file__), 'stocks.db')
                    self.database_url = f'sqlite:///{db_path}'
                    logger.info("PostgreSQL not available, using SQLite for development")
        
        # Database configuration options
        self.pool_size = int(os.getenv('DB_POOL_SIZE', '10'))
        self.max_overflow = int(os.getenv('DB_MAX_OVERFLOW', '20'))
        self.pool_timeout = int(os.getenv('DB_POOL_TIMEOUT', '30'))
        self.pool_recycle = int(os.getenv('DB_POOL_RECYCLE', '3600'))
        
        self.engine = None
        self.SessionLocal = None
        self._scoped_session = None
        
    def init_db(self):
        """Initialize database engine and session factory"""
        try:
            # Create engine with appropriate settings based on database type
            if self.database_url.startswith('sqlite'):
                # SQLite configuration
                self.engine = create_engine(
                    self.database_url,
                    echo=os.getenv('DB_ECHO', 'False').lower() == 'true',
                    connect_args={"check_same_thread": False}  # Allow SQLite to be used across threads
                )
            else:
                # PostgreSQL configuration
                self.engine = create_engine(
                    self.database_url,
                    # Connection pool settings
                    poolclass=pool.QueuePool,
                    pool_size=self.pool_size,
                    max_overflow=self.max_overflow,
                    pool_timeout=self.pool_timeout,
                    pool_recycle=self.pool_recycle,
                    # Performance settings
                    echo=os.getenv('DB_ECHO', 'False').lower() == 'true',
                    echo_pool=os.getenv('DB_ECHO_POOL', 'False').lower() == 'true',
                    # PostgreSQL specific settings
                    connect_args={
                        "options": "-c statement_timeout=30000",  # 30 second timeout
                        "keepalives": 1,
                        "keepalives_idle": 30,
                        "keepalives_interval": 10,
                        "keepalives_count": 5,
                    }
                )
            
            # Create session factory
            self.SessionLocal = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=self.engine,
                expire_on_commit=False  # Don't expire objects after commit
            )
            
            # Create scoped session for thread-safety
            self._scoped_session = scoped_session(self.SessionLocal)
            
            # Test the connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            
            logger.info("Database connection established successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    def create_tables(self):
        """Create all tables in the database"""
        try:
            from .database import Base  # Import your models
            Base.metadata.create_all(bind=self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            raise
    
    def drop_tables(self):
        """Drop all tables in the database (use with caution!)"""
        try:
            from .database import Base  # Import your models
            Base.metadata.drop_all(bind=self.engine)
            logger.info("WARNING: All database tables dropped")
        except Exception as e:
            logger.error(f"Failed to drop tables: {e}")
            raise
    
    def get_session(self) -> Session:
        """Get a new database session"""
        if not self.SessionLocal:
            self.init_db()
        return self.SessionLocal()
    
    def get_scoped_session(self) -> Session:
        """Get a thread-safe scoped session"""
        if not self._scoped_session:
            self.init_db()
        return self._scoped_session()
    
    @contextmanager
    def session_scope(self):
        """
        Provide a transactional scope for database operations
        
        Usage:
            with db_config.session_scope() as session:
                user = session.query(User).first()
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            session.close()
    
    def close(self):
        """Close database connections"""
        if self._scoped_session:
            self._scoped_session.remove()
        if self.engine:
            self.engine.dispose()
        logger.info("Database connections closed")


# Create global database configuration instance
db_config = DatabaseConfig()


# Flask-specific session management
def get_db():
    """
    Dependency for Flask routes to get database session
    
    Usage in Flask route:
        from db_config import get_db
        
        @app.route('/users')
        def get_users():
            db = next(get_db())
            users = db.query(User).all()
            return jsonify(users)
    """
    db = db_config.get_session()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# Flask app factory integration
def init_app(app):
    """
    Initialize database with Flask app
    
    Args:
        app: Flask application instance
    """
    # Initialize database on app startup
    with app.app_context():
        db_config.init_db()
        
        # Create tables if they don't exist
        if os.getenv('CREATE_TABLES_ON_START', 'True').lower() == 'true':
            db_config.create_tables()
    
    # Register teardown handler
    @app.teardown_appcontext
    def shutdown_session(exception=None):
        """Remove scoped session at the end of request"""
        if db_config._scoped_session:
            db_config._scoped_session.remove()
    
    # Add health check endpoint
    @app.route('/api/health/db')
    def database_health():
        """Check database connectivity"""
        try:
            with db_config.session_scope() as session:
                session.execute(text("SELECT 1"))
            return {"status": "healthy", "database": "connected"}, 200
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}, 503


# Utility functions for common database operations
class DatabaseUtils:
    """Common database operations and utilities"""
    
    @staticmethod
    def bulk_insert(session: Session, objects: list):
        """Efficiently insert multiple objects"""
        session.bulk_insert_mappings(objects[0].__class__, 
                                   [obj.__dict__ for obj in objects])
        session.commit()
    
    @staticmethod
    def exists(session: Session, model, **kwargs) -> bool:
        """Check if a record exists"""
        return session.query(model).filter_by(**kwargs).first() is not None
    
    @staticmethod
    def get_or_create(session: Session, model, defaults=None, **kwargs):
        """Get existing object or create new one"""
        instance = session.query(model).filter_by(**kwargs).first()
        if instance:
            return instance, False
        else:
            params = dict((k, v) for k, v in kwargs.items())
            if defaults:
                params.update(defaults)
            instance = model(**params)
            session.add(instance)
            session.commit()
            return instance, True
    
    @staticmethod
    def paginate(query, page: int = 1, per_page: int = 20):
        """Paginate query results"""
        total = query.count()
        items = query.offset((page - 1) * per_page).limit(per_page).all()
        return {
            'items': items,
            'total': total,
            'page': page,
            'per_page': per_page,
            'pages': (total + per_page - 1) // per_page
        }


# Example usage and testing
if __name__ == "__main__":
    # Initialize database
    db_config.init_db()
    
    # Test connection
    with db_config.session_scope() as session:
        result = session.execute(text("SELECT version()")).scalar()
        logger.info(f"PostgreSQL version: {result}")

    # Create tables
    db_config.create_tables()

    # Example: Create a test user
    from .database import User, UserStatus

    with db_config.session_scope() as session:
        # Check if test user exists
        if not DatabaseUtils.exists(session, User, username="testuser"):
            test_user = User(
                username="testuser",
                email="test@example.com",
                first_name="Test",
                last_name="User",
                status=UserStatus.ACTIVE,
                email_verified=True
            )
            test_user.password = "testpassword123"  # This will be hashed
            session.add(test_user)
            logger.info("Test user created successfully")
        else:
            logger.info("INFO: Test user already exists")
    
    # Close connections
    db_config.close()