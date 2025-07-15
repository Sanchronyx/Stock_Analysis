import os
from datetime import datetime, timedelta, timezone
from functools import wraps
import secrets
import re

from flask import Blueprint, request, jsonify, current_app
from flask_cors import CORS
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_
import jwt

from NEW.database.database import (
    User, UserSession, PasswordResetToken, 
    EmailVerificationToken, UserStatus, UserRole,
    create_session_token, create_verification_token,
    log_user_activity
)
from NEW.database.db_config import db_config, get_db


# Create Blueprint
auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')


# Helper Functions
def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password(password: str) -> tuple[bool, str]:
    """
    Validate password strength
    Returns: (is_valid, error_message)
    """
    min_length = int(os.getenv('PASSWORD_MIN_LENGTH', '8'))
    
    if len(password) < min_length:
        return False, f"Password must be at least {min_length} characters long"
    
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character"
    
    return True, ""


def generate_jwt_token(user_id: str, token_type: str = 'access') -> str:
    """Generate JWT token"""
    secret_key = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
    
    if token_type == 'access':
        expires_in = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', '3600'))
    else:  # refresh token
        expires_in = int(os.getenv('JWT_REFRESH_TOKEN_EXPIRES', '604800'))
    
    payload = {
        'user_id': user_id,
        'type': token_type,
        'exp': datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        'iat': datetime.now(timezone.utc)
    }
    
    return jwt.encode(payload, secret_key, algorithm='HS256')


def verify_jwt_token(token: str, token_type: str = 'access') -> dict:
    """Verify and decode JWT token"""
    secret_key = os.getenv('JWT_SECRET_KEY', 'your-secret-key')
    
    try:
        payload = jwt.decode(token, secret_key, algorithms=['HS256'])
        
        if payload.get('type') != token_type:
            return {'valid': False, 'error': 'Invalid token type'}
        
        return {'valid': True, 'user_id': payload.get('user_id')}
    
    except jwt.ExpiredSignatureError:
        return {'valid': False, 'error': 'Token has expired'}
    except jwt.InvalidTokenError:
        return {'valid': False, 'error': 'Invalid token'}


def create_user_session(user: User, request) -> dict:
    """Create new user session and return tokens"""
    db = next(get_db())
    
    # Generate tokens
    session_token = create_session_token()
    access_token = generate_jwt_token(str(user.id))
    refresh_token = generate_jwt_token(str(user.id), 'refresh')
    
    # Calculate session expiry
    session_lifetime = int(os.getenv('SESSION_LIFETIME_HOURS', '24'))
    expires_at = datetime.now(timezone.utc) + timedelta(hours=session_lifetime)
    
    # Create session record
    session = UserSession(
        user_id=user.id,
        session_token=session_token,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent'),
        expires_at=expires_at
    )
    db.add(session)
    
    # Update last login
    user.last_login = datetime.now(timezone.utc)
    
    # Log activity
    log_user_activity(
        db, user.id, 'login', 'User logged in',
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    
    db.commit()
    
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'session_token': session_token,
        'expires_at': expires_at.isoformat()
    }


# Authentication Decorator
def auth_required(f):
    """Decorator to require authentication for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        
        if auth_header:
            try:
                token = auth_header.split(' ')[1]  # Bearer <token>
            except IndexError:
                return jsonify({'error': 'Invalid authorization header format'}), 401
        
        if not token:
            return jsonify({'error': 'Authentication token missing'}), 401
        
        # Verify token
        result = verify_jwt_token(token)
        if not result['valid']:
            return jsonify({'error': result['error']}), 401
        
        # Get user
        db = next(get_db())
        user = db.query(User).filter_by(id=result['user_id']).first()
        
        if not user or not user.is_active:
            return jsonify({'error': 'Invalid user or account inactive'}), 401
        
        # Add user to request context
        request.current_user = user
        request.db = db
        
        return f(*args, **kwargs)
    
    return decorated_function


# API Endpoints

@auth_bp.route('/register', methods=['POST'])
def register():
    """Register new user"""
    db = next(get_db())
    
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['username', 'email', 'password']
        missing_fields = [field for field in required_fields if not data.get(field)]
        
        if missing_fields:
            return jsonify({
                'error': f'Missing required fields: {", ".join(missing_fields)}'
            }), 400
        
        # Validate email
        if not validate_email(data['email']):
            return jsonify({'error': 'Invalid email format'}), 400
        
        # Validate password
        is_valid, error_msg = validate_password(data['password'])
        if not is_valid:
            return jsonify({'error': error_msg}), 400
        
        # Check if user exists
        existing_user = db.query(User).filter(
            or_(User.username == data['username'], 
                User.email == data['email'].lower())
        ).first()
        
        if existing_user:
            if existing_user.username == data['username']:
                return jsonify({'error': 'Username already taken'}), 409
            else:
                return jsonify({'error': 'Email already registered'}), 409
        
        # Create new user
        user = User(
            username=data['username'],
            email=data['email'].lower(),
            first_name=data.get('first_name'),
            last_name=data.get('last_name'),
            status=UserStatus.PENDING
        )
        user.password = data['password']  # This will be hashed
        
        db.add(user)
        db.commit()
        
        # Create email verification token
        verification_token = create_verification_token()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        
        email_token = EmailVerificationToken(
            user_id=user.id,
            token=verification_token,
            expires_at=expires_at
        )
        db.add(email_token)
        
        # Log activity
        log_user_activity(
            db, user.id, 'registration', 'User registered',
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        
        db.commit()
        
        # TODO: Send verification email
        # For now, return the token (in production, this would be sent via email)
        verification_link = f"{os.getenv('FRONTEND_URL')}/verify-email?token={verification_token}"
        
        return jsonify({
            'message': 'Registration successful. Please check your email to verify your account.',
            'user_id': str(user.id),
            'verification_link': verification_link  # Remove this in production
        }), 201
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({'error': 'Registration failed. Please try again.'}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    """User login"""
    db = next(get_db())
    
    try:
        data = request.get_json()
        
        if not data.get('username') or not data.get('password'):
            return jsonify({'error': 'Username and password required'}), 400
        
        # Find user by username or email
        user = db.query(User).filter(
            or_(User.username == data['username'], 
                User.email == data['username'].lower())
        ).first()
        
        if not user:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Check if account is locked
        if user.is_locked:
            return jsonify({
                'error': 'Account locked due to too many failed attempts. Please try again later.'
            }), 403
        
        # Verify password
        if not user.verify_password(data['password']):
            # Increment failed attempts
            user.failed_login_attempts += 1
            
            # Lock account if too many attempts
            max_attempts = int(os.getenv('MAX_LOGIN_ATTEMPTS', '5'))
            if user.failed_login_attempts >= max_attempts:
                lockout_minutes = int(os.getenv('ACCOUNT_LOCKOUT_MINUTES', '30'))
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=lockout_minutes)
                db.commit()
                return jsonify({
                    'error': f'Account locked due to {max_attempts} failed attempts. Try again in {lockout_minutes} minutes.'
                }), 403
            
            db.commit()
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Check if email is verified
        if not user.email_verified:
            return jsonify({
                'error': 'Please verify your email address before logging in.'
            }), 403
        
        # Check if account is active
        if user.status != UserStatus.ACTIVE:
            return jsonify({
                'error': f'Account is {user.status.value}. Please contact support.'
            }), 403
        
        # Reset failed login attempts
        user.failed_login_attempts = 0
        
        # Create session
        tokens = create_user_session(user, request)
        
        return jsonify({
            'message': 'Login successful',
            'user': {
                'id': str(user.id),
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'role': user.role.value
            },
            'tokens': tokens
        }), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({'error': 'Login failed. Please try again.'}), 500


@auth_bp.route('/logout', methods=['POST'])
@auth_required
def logout():
    """User logout"""
    db = request.db
    user = request.current_user
    
    try:
        # Get session token from header
        session_token = request.headers.get('X-Session-Token')
        
        if session_token:
            # Invalidate specific session
            session = db.query(UserSession).filter_by(
                user_id=user.id,
                session_token=session_token,
                is_active=True
            ).first()
            
            if session:
                session.is_active = False
        else:
            # Invalidate all user sessions
            db.query(UserSession).filter_by(
                user_id=user.id,
                is_active=True
            ).update({'is_active': False})
        
        # Log activity
        log_user_activity(
            db, user.id, 'logout', 'User logged out',
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        
        db.commit()
        
        return jsonify({'message': 'Logout successful'}), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Logout error: {str(e)}")
        return jsonify({'error': 'Logout failed'}), 500


@auth_bp.route('/verify-email', methods=['POST'])
def verify_email():
    """Verify user email address"""
    db = next(get_db())
    
    try:
        data = request.get_json()
        token = data.get('token')
        
        if not token:
            return jsonify({'error': 'Verification token required'}), 400
        
        # Find valid token
        email_token = db.query(EmailVerificationToken).filter_by(
            token=token,
            used=False
        ).first()
        
        if not email_token:
            return jsonify({'error': 'Invalid verification token'}), 404
        
        if not email_token.is_valid:
            return jsonify({'error': 'Verification token has expired'}), 400
        
        # Update user
        user = email_token.user
        user.email_verified = True
        user.status = UserStatus.ACTIVE
        
        # Mark token as used
        email_token.used = True
        
        # Log activity
        log_user_activity(
            db, user.id, 'email_verification', 'Email verified successfully',
            ip_address=request.remote_addr
        )
        
        db.commit()
        
        return jsonify({
            'message': 'Email verified successfully. You can now log in.'
        }), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Email verification error: {str(e)}")
        return jsonify({'error': 'Verification failed'}), 500


@auth_bp.route('/request-password-reset', methods=['POST'])
def request_password_reset():
    """Request password reset token"""
    db = next(get_db())
    
    try:
        data = request.get_json()
        email = data.get('email', '').lower()
        
        if not email:
            return jsonify({'error': 'Email address required'}), 400
        
        # Find user
        user = db.query(User).filter_by(email=email).first()
        
        # Always return success to prevent email enumeration
        if not user:
            return jsonify({
                'message': 'If that email exists, a password reset link has been sent.'
            }), 200
        
        # Create reset token
        reset_token = create_verification_token()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        
        password_token = PasswordResetToken(
            user_id=user.id,
            token=reset_token,
            expires_at=expires_at
        )
        db.add(password_token)
        
        # Log activity
        log_user_activity(
            db, user.id, 'password_reset_request', 'Password reset requested',
            ip_address=request.remote_addr
        )
        
        db.commit()
        
        # TODO: Send reset email
        # For now, return the token (in production, this would be sent via email)
        reset_link = f"{os.getenv('FRONTEND_URL')}/reset-password?token={reset_token}"
        
        return jsonify({
            'message': 'If that email exists, a password reset link has been sent.',
            'reset_link': reset_link  # Remove this in production
        }), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Password reset request error: {str(e)}")
        return jsonify({'error': 'Request failed'}), 500


@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """Reset password with token"""
    db = next(get_db())
    
    try:
        data = request.get_json()
        token = data.get('token')
        new_password = data.get('password')
        
        if not token or not new_password:
            return jsonify({'error': 'Token and new password required'}), 400
        
        # Validate new password
        is_valid, error_msg = validate_password(new_password)
        if not is_valid:
            return jsonify({'error': error_msg}), 400
        
        # Find valid token
        reset_token = db.query(PasswordResetToken).filter_by(
            token=token,
            used=False
        ).first()
        
        if not reset_token:
            return jsonify({'error': 'Invalid reset token'}), 404
        
        if not reset_token.is_valid:
            return jsonify({'error': 'Reset token has expired'}), 400
        
        # Update password
        user = reset_token.user
        user.password = new_password
        user.failed_login_attempts = 0
        user.locked_until = None
        
        # Mark token as used
        reset_token.used = True
        
        # Invalidate all existing sessions
        db.query(UserSession).filter_by(
            user_id=user.id,
            is_active=True
        ).update({'is_active': False})
        
        # Log activity
        log_user_activity(
            db, user.id, 'password_reset', 'Password reset successfully',
            ip_address=request.remote_addr
        )
        
        db.commit()
        
        return jsonify({
            'message': 'Password reset successfully. Please log in with your new password.'
        }), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Password reset error: {str(e)}")
        return jsonify({'error': 'Password reset failed'}), 500


@auth_bp.route('/refresh', methods=['POST'])
def refresh_token():
    """Refresh access token"""
    try:
        data = request.get_json()
        refresh_token = data.get('refresh_token')
        
        if not refresh_token:
            return jsonify({'error': 'Refresh token required'}), 400
        
        # Verify refresh token
        result = verify_jwt_token(refresh_token, 'refresh')
        if not result['valid']:
            return jsonify({'error': result['error']}), 401
        
        # Generate new access token
        access_token = generate_jwt_token(result['user_id'])
        
        return jsonify({
            'access_token': access_token
        }), 200
        
    except Exception as e:
        current_app.logger.error(f"Token refresh error: {str(e)}")
        return jsonify({'error': 'Token refresh failed'}), 500


@auth_bp.route('/me', methods=['GET'])
@auth_required
def get_current_user():
    """Get current user profile"""
    user = request.current_user
    
    return jsonify({
        'user': {
            'id': str(user.id),
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'role': user.role.value,
            'email_verified': user.email_verified,
            'created_at': user.created_at.isoformat(),
            'last_login': user.last_login.isoformat() if user.last_login else None
        }
    }), 200


@auth_bp.route('/update-profile', methods=['PUT'])
@auth_required
def update_profile():
    """Update user profile"""
    db = request.db
    user = request.current_user
    
    try:
        data = request.get_json()
        
        # Update allowed fields
        allowed_fields = ['first_name', 'last_name']
        for field in allowed_fields:
            if field in data:
                setattr(user, field, data[field])
        
        # Log activity
        log_user_activity(
            db, user.id, 'profile_update', 'User profile updated',
            ip_address=request.remote_addr,
            metadata={'updated_fields': list(data.keys())}
        )
        
        db.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': {
                'id': str(user.id),
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name
            }
        }), 200
        
    except Exception as e:
        db.rollback()
        current_app.logger.error(f"Profile update error: {str(e)}")
        return jsonify({'error': 'Profile update failed'}), 500


# Error handlers
@auth_bp.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@auth_bp.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500