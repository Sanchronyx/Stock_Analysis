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
from sqlalchemy.dialects.postgresql import UUID, INET
from sqlalchemy.orm import DeclarativeBase, relationship, validates
from sqlalchemy.ext.hybrid import hybrid_property
from werkzeug.security import generate_password_hash, check_password_hash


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
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    first_name = Column(String(100))
    last_name = Column(String(100))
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
    
    # Constraints
    __table_args__ = (
        CheckConstraint('length(username) >= 3', name='username_length'),
        CheckConstraint(r"email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'", name='email_format'),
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
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.username
    
    def __repr__(self):
        return f"<User(username='{self.username}', email='{self.email}', status='{self.status.value}')>"


class UserSession(Base, TimestampMixin):
    """User session management"""
    __tablename__ = 'user_sessions'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    session_token = Column(String(255), unique=True, nullable=False, index=True)
    ip_address = Column(INET)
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
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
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
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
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
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='SET NULL'), index=True)
    activity_type = Column(String(50), nullable=False)
    activity_description = Column(Text)
    ip_address = Column(INET)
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
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.id', ondelete='CASCADE'), unique=True, nullable=False)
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


# Helper functions for session and token management
def create_session_token():
    """Generate a secure session token"""
    import secrets
    return secrets.token_urlsafe(32)


def create_verification_token():
    """Generate a secure verification token"""
    import secrets
    return secrets.token_urlsafe(32)


def log_user_activity(session, user_id: UUID, activity_type: str, description: str, 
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
if __name__ == "__main__":
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import os
    from dotenv import load_dotenv
    
    # Load environment variables
    load_dotenv()
    
    # Get database URL from environment variable or use default
    DATABASE_URL = os.getenv('DATABASE_URL')
    
    print(f"Connecting to database: {DATABASE_URL.split('@')[1]}")  # Print without password
    
    try:
        engine = create_engine(DATABASE_URL)
        Base.metadata.create_all(engine)
        print("✅ Database tables created successfully!")
    except Exception as e:
        print(f"❌ Error creating database tables: {e}")