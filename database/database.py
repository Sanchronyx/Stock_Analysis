"""
SQLAlchemy Models for User Authentication System
Compatible with PostgreSQL database schema
Database: stocks_db
"""

from datetime import datetime, timezone
from typing import Optional
import enum
from uuid import uuid4

from sqlalchemy import (
    Boolean, Column, DateTime, Enum, ForeignKey, Integer,
    String, Text, JSON, CheckConstraint, func
)
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID, INET
import os
import logging
from sqlalchemy.orm import DeclarativeBase, relationship, validates
from sqlalchemy.ext.hybrid import hybrid_property
from werkzeug.security import generate_password_hash, check_password_hash

logger = logging.getLogger(__name__)


def get_uuid_column():
    """Get appropriate UUID column type based on database"""
    # Use PostgreSQL UUID for compatibility with existing tables
    return PostgresUUID(as_uuid=True)


def get_uuid_default():
    """Get appropriate UUID default value based on database"""
    # Return UUID object for PostgreSQL
    return uuid4


class Base(DeclarativeBase):
    """Base class for all models"""
    pass


class UserStatus(enum.Enum):
    """User account status"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING = "pending"


class UserRole(enum.Enum):
    """User role levels"""
    USER = "user"
    ADMIN = "admin"
    MODERATOR = "moderator"


class TimestampMixin:
    """Mixin to add timestamp columns"""
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class User(Base, TimestampMixin):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    status = Column(Enum(UserStatus), default=UserStatus.PENDING, nullable=False, index=True)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)
    last_login = Column(DateTime(timezone=True))
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True))
    
    # Relationships
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    password_reset_tokens = relationship("PasswordResetToken", back_populates="user", cascade="all, delete-orphan")
    email_verification_tokens = relationship("EmailVerificationToken", back_populates="user", cascade="all, delete-orphan")
    activity_logs = relationship("UserActivityLog", back_populates="user")
    preferences = relationship("UserPreferences", back_populates="user", uselist=False, cascade="all, delete-orphan")
    
    # Use only SQLite-compatible constraints
    __table_args__ = (
        CheckConstraint('length(username) >= 3', name='username_length'),
        # Remove PostgreSQL-specific regex constraint for SQLite compatibility
    )
    
    @validates('email')
    def validate_email(self, key, email):
        """Validate email format"""
        import re
        if not re.match(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$', email):
            raise ValueError("Invalid email format")
        return email.lower()
    
    @validates('username')
    def validate_username(self, key, username):
        """Validate username"""
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters long")
        return username
    
    @property
    def password(self):
        """Prevent password from being accessed"""
        raise AttributeError("Password is not a readable attribute")
    
    @password.setter
    def password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)
    
    def verify_password(self, password):
        """Verify password against hash"""
        return check_password_hash(self.password_hash, password)
    
    @property
    def is_active(self):
        """Check if user account is active"""
        return self.status == UserStatus.ACTIVE and self.email_verified
    
    @property
    def is_locked(self):
        """Check if account is locked"""
        if self.locked_until:
            return datetime.now(timezone.utc) < self.locked_until
        return False
    
    @property
    def full_name(self):
        """Get user's full name"""
        return self.username
    
    def __repr__(self):
        return f"<User(username='{self.username}', email='{self.email}', status='{self.status.value}')>"


class UserSession(Base, TimestampMixin):
    """User session management"""
    __tablename__ = 'user_sessions'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    session_token = Column(String(255), unique=True, nullable=False, index=True)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    last_activity = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="sessions")
    
    @property
    def is_expired(self):
        """Check if session is expired"""
        return datetime.now(timezone.utc) > self.expires_at
    
    def __repr__(self):
        return f"<UserSession(user_id='{self.user_id}', expires_at='{self.expires_at}', is_active={self.is_active})>"


class PasswordResetToken(Base, TimestampMixin):
    """Password reset token management"""
    __tablename__ = 'password_reset_tokens'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token = Column(String(255), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="password_reset_tokens")
    
    @property
    def is_valid(self):
        """Check if token is valid"""
        return not self.used and datetime.now(timezone.utc) < self.expires_at
    
    def __repr__(self):
        return f"<PasswordResetToken(user_id='{self.user_id}', expires_at='{self.expires_at}', used={self.used})>"


class EmailVerificationToken(Base, TimestampMixin):
    """Email verification token management"""
    __tablename__ = 'email_verification_tokens'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token = Column(String(255), unique=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="email_verification_tokens")
    
    @property
    def is_valid(self):
        """Check if token is valid"""
        return not self.used and datetime.now(timezone.utc) < self.expires_at
    
    def __repr__(self):
        return f"<EmailVerificationToken(user_id='{self.user_id}', expires_at='{self.expires_at}', used={self.used})>"


class UserActivityLog(Base):
    """User activity logging for audit trail"""
    __tablename__ = 'user_activity_log'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='SET NULL'), index=True)
    activity_type = Column(String(50), nullable=False)
    activity_description = Column(Text)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    activity_metadata = Column(JSON)  # Renamed from 'metadata' to avoid conflict
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    user = relationship("User", back_populates="activity_logs")
    
    def __repr__(self):
        return f"<UserActivityLog(user_id='{self.user_id}', activity_type='{self.activity_type}', created_at='{self.created_at}')>"


class UserPreferences(Base, TimestampMixin):
    """User preferences and settings"""
    __tablename__ = 'user_preferences'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), unique=True, nullable=False)
    theme = Column(String(20), default='light')
    language = Column(String(10), default='en')
    timezone = Column(String(50), default='UTC')
    notifications_enabled = Column(Boolean, default=True)
    email_notifications = Column(Boolean, default=True)
    two_factor_enabled = Column(Boolean, default=False)
    preferences = Column(JSON, default={})
    
    # Relationships
    user = relationship("User", back_populates="preferences")
    
    def __repr__(self):
        return f"<UserPreferences(user_id='{self.user_id}', theme='{self.theme}', language='{self.language}')>"


class StockAnalysis(Base, TimestampMixin):
    """AI-generated stock analysis storage"""
    __tablename__ = 'stock_analysis'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    stock_id = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(200))
    
    # AI Analysis Fields
    ai_summary = Column(Text)
    ai_investment_advice = Column(Text)
    ai_pros_cons = Column(Text)
    
    # Analysis Metadata
    analysis_version = Column(String(20), default='1.0')
    model_used = Column(String(50))  # e.g., 'gpt-3.5-turbo'
    confidence_score = Column(Integer)  # 1-100 rating
    data_sources = Column(JSON)  # Track what data was used
    
    # Performance Tracking
    generated_by_user = Column(get_uuid_column(), ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    cache_expires_at = Column(DateTime(timezone=True))
    view_count = Column(Integer, default=0)
    last_viewed_at = Column(DateTime(timezone=True))
    
    # Relationships
    user = relationship("User")
    
    # Constraints
    __table_args__ = (
        CheckConstraint('length(stock_id) >= 1', name='stock_id_not_empty'),
    )
    
    @property
    def is_cache_valid(self):
        """Check if cached analysis is still valid"""
        if not self.cache_expires_at:
            return True
        
        # Ensure both datetime objects have the same timezone awareness
        now_utc = datetime.now(timezone.utc)
        expires_at = self.cache_expires_at
        
        # If cache_expires_at is timezone-naive, make it timezone-aware (UTC)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        
        return now_utc < expires_at
    
    def increment_view_count(self):
        """Increment view count and update last viewed timestamp"""
        self.view_count = (self.view_count or 0) + 1
        self.last_viewed_at = datetime.now(timezone.utc)
    
    def __repr__(self):
        return f"<StockAnalysis(stock_id='{self.stock_id}', stock_name='{self.stock_name}', created_at='{self.created_at}')>"


class StockDataHistory(Base, TimestampMixin):
    """Historical stock data for trend analysis"""
    __tablename__ = 'stock_data_history'
    
    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    stock_id = Column(String(10), nullable=False, index=True)
    data_date = Column(DateTime(timezone=True), nullable=False, index=True)
    
    # Financial Data (using JSON for flexibility with changing column names)
    financial_data = Column(JSON, nullable=False)
    
    # Market Data from Yahoo Finance
    current_price = Column(String(20))
    market_cap = Column(String(50))
    pe_ratio = Column(String(20))
    dividend_yield = Column(String(20))
    sector = Column(String(100))
    
    # Data Source Information
    data_source = Column(String(50), default='csv_import')  # 'csv_import', 'yahoo_finance', 'manual'
    data_quality_score = Column(Integer)  # 1-100 rating
    
    # Constraints
    __table_args__ = (
        CheckConstraint('length(stock_id) >= 1', name='stock_data_stock_id_not_empty'),
    )
    
    def __repr__(self):
        return f"<StockDataHistory(stock_id='{self.stock_id}', data_date='{self.data_date}', source='{self.data_source}')>"


class UserStockWatchlist(Base, TimestampMixin):
    """User's personal stock watchlist"""
    __tablename__ = 'user_stock_watchlist'

    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    stock_id = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(200))

    # Watchlist Settings
    alert_price_high = Column(String(20))
    alert_price_low = Column(String(20))
    alert_yield_threshold = Column(String(20))
    notes = Column(Text)

    # Relationships
    user = relationship("User")

    # Constraints
    __table_args__ = (
        CheckConstraint('length(stock_id) >= 1', name='watchlist_stock_id_not_empty'),
    )

    def __repr__(self):
        return f"<UserStockWatchlist(user_id='{self.user_id}', stock_id='{self.stock_id}', stock_name='{self.stock_name}')>"


class UserStockHistory(Base, TimestampMixin):
    """Track stocks viewed by users"""
    __tablename__ = 'user_stock_history'

    id = Column(get_uuid_column(), primary_key=True, default=get_uuid_default())
    user_id = Column(get_uuid_column(), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    stock_id = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(200))
    viewed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Relationships
    user = relationship("User")

    # Constraints
    __table_args__ = (
        CheckConstraint('length(stock_id) >= 1', name='history_stock_id_not_empty'),
    )

    def __repr__(self):
        return f"<UserStockHistory(user_id='{self.user_id}', stock_id='{self.stock_id}', viewed_at='{self.viewed_at}')>"


# Helper functions for session and token management
def create_session_token():
    """Generate a secure session token"""
    import secrets
    return secrets.token_urlsafe(32)


def create_verification_token():
    """Generate a secure verification token"""
    import secrets
    return secrets.token_urlsafe(32)


def log_user_activity(session, user_id: str, activity_type: str, description: str, 
                     ip_address: Optional[str] = None, user_agent: Optional[str] = None, 
                     metadata: Optional[dict] = None):
    """Helper function to log user activity"""
    activity = UserActivityLog(
        user_id=user_id,
        activity_type=activity_type,
        activity_description=description,
        ip_address=ip_address,
        user_agent=user_agent,
        activity_metadata=metadata  # Updated field name
    )
    session.add(activity)
    session.commit()
    return activity


# Example usage for creating database tables
class TaiwanStock(Base, TimestampMixin):
    """Taiwan stock information from external APIs (Finnhub)"""
    __tablename__ = 'taiwan_stocks'

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String(20), unique=True, nullable=False, index=True)
    display_symbol = Column(String(20))
    description = Column(String(500))
    currency = Column(String(10))
    stock_type = Column(String(50))
    exchange = Column(String(50), default='TWSE')

    # Additional metadata
    source = Column(String(20), default='finnhub')
    is_active = Column(Boolean, default=True)
    last_sync = Column(DateTime(timezone=True))

    # Constraints
    __table_args__ = (
        CheckConstraint('length(symbol) >= 1', name='taiwan_stock_symbol_not_empty'),
    )

    def __repr__(self):
        return f"<TaiwanStock(symbol='{self.symbol}', description='{self.description}')>"

    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'symbol': self.symbol,
            'display_symbol': self.display_symbol or self.symbol,
            'description': self.description,
            'currency': self.currency,
            'type': self.stock_type,
            'exchange': self.exchange,
            'source': self.source,
            'is_active': self.is_active,
            'last_sync': self.last_sync.isoformat() if self.last_sync else None
        }


if __name__ == "__main__":
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import os
    from dotenv import load_dotenv
    
    # Load environment variables
    load_dotenv()
    
    # Get database URL from environment variable or use default
    DATABASE_URL = os.getenv('DATABASE_URL')

    logger.info(f"Connecting to database: {DATABASE_URL.split('@')[1]}")  # Print without password

    try:
        engine = create_engine(DATABASE_URL)
        Base.metadata.create_all(engine)
        logger.info("✅ Database tables created successfully!")
    except Exception as e:
        logger.error(f"❌ Error creating database tables: {e}")