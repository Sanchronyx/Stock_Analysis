"""
Security utilities for the stock analysis application.
"""

import time
from functools import wraps
from typing import Dict, Optional, Set
from collections import defaultdict, deque
from datetime import datetime, timedelta
import hashlib
import hmac

from flask import request, jsonify, current_app
from flask_cors import CORS

from config.settings import config
from utils.logger import app_logger
from utils.error_handler import RateLimitError, ValidationError

class RateLimiter:
    """Rate limiter implementation."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[str, deque] = defaultdict(deque)

    def is_allowed(self, identifier: str) -> bool:
        """
        Check if request is allowed for the given identifier.

        Args:
            identifier: Unique identifier (IP address, user ID, etc.)

        Returns:
            True if request is allowed, False otherwise
        """
        now = time.time()
        window_start = now - self.window_seconds

        # Clean old requests
        request_times = self.requests[identifier]
        while request_times and request_times[0] < window_start:
            request_times.popleft()

        # Check if under limit
        if len(request_times) >= self.max_requests:
            return False

        # Add current request
        request_times.append(now)
        return True

    def get_reset_time(self, identifier: str) -> Optional[datetime]:
        """Get when the rate limit resets for the identifier."""
        request_times = self.requests.get(identifier)
        if not request_times:
            return None

        oldest_request = request_times[0]
        return datetime.fromtimestamp(oldest_request + self.window_seconds)

    def get_remaining_requests(self, identifier: str) -> int:
        """Get number of remaining requests for the identifier."""
        request_times = self.requests.get(identifier, deque())
        return max(0, self.max_requests - len(request_times))

# Global rate limiter instances
api_rate_limiter = RateLimiter(config.RATE_LIMIT_PER_MINUTE, 60)
ai_rate_limiter = RateLimiter(20, 60)  # More restrictive for AI endpoints

# Auth-specific rate limiters (very restrictive to prevent brute force)
auth_login_limiter = RateLimiter(5, 300)  # 5 attempts per 5 minutes
auth_register_limiter = RateLimiter(3, 3600)  # 3 attempts per hour
auth_password_reset_limiter = RateLimiter(3, 3600)  # 3 attempts per hour

def rate_limit(limiter: RateLimiter = None, identifier_func: callable = None):
    """
    Rate limiting decorator.

    Args:
        limiter: RateLimiter instance to use
        identifier_func: Function to get identifier from request

    Returns:
        Decorator function
    """
    if limiter is None:
        limiter = api_rate_limiter

    if identifier_func is None:
        identifier_func = lambda: request.remote_addr

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            identifier = identifier_func()

            if not limiter.is_allowed(identifier):
                reset_time = limiter.get_reset_time(identifier)
                remaining = limiter.get_remaining_requests(identifier)

                app_logger.warning(f"Rate limit exceeded for {identifier}")

                response = jsonify({
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Rate limit exceeded",
                        "remaining_requests": remaining,
                        "reset_time": reset_time.isoformat() if reset_time else None
                    }
                })
                response.status_code = 429

                # Add rate limit headers
                response.headers['X-RateLimit-Limit'] = str(limiter.max_requests)
                response.headers['X-RateLimit-Remaining'] = str(remaining)
                if reset_time:
                    response.headers['X-RateLimit-Reset'] = str(int(reset_time.timestamp()))

                return response

            return func(*args, **kwargs)

        return wrapper
    return decorator

class APIKeyValidator:
    """API key validation."""

    def __init__(self):
        self.valid_keys: Set[str] = set()
        self.key_permissions: Dict[str, Set[str]] = {}

    def add_key(self, key: str, permissions: Set[str] = None):
        """Add a valid API key with optional permissions."""
        self.valid_keys.add(key)
        if permissions:
            self.key_permissions[key] = permissions

    def is_valid(self, key: str) -> bool:
        """Check if API key is valid."""
        return key in self.valid_keys

    def has_permission(self, key: str, permission: str) -> bool:
        """Check if API key has specific permission."""
        if key not in self.valid_keys:
            return False

        permissions = self.key_permissions.get(key)
        if not permissions:
            return True  # No restrictions

        return permission in permissions

# Global API key validator
api_key_validator = APIKeyValidator()

def require_api_key(permission: str = None):
    """
    Decorator to require API key authentication.

    Args:
        permission: Optional permission required

    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not config.API_KEY_REQUIRED:
                return func(*args, **kwargs)

            api_key = request.headers.get('X-API-Key')
            if not api_key:
                raise ValidationError("API key required", field="X-API-Key")

            if not api_key_validator.is_valid(api_key):
                app_logger.warning(f"Invalid API key used: {api_key[:10]}...")
                raise ValidationError("Invalid API key", field="X-API-Key")

            if permission and not api_key_validator.has_permission(api_key, permission):
                app_logger.warning(f"Insufficient permissions for API key: {api_key[:10]}...")
                raise ValidationError("Insufficient permissions", field="X-API-Key")

            return func(*args, **kwargs)

        return wrapper
    return decorator

def validate_request_signature(secret_key: str):
    """
    Decorator to validate request signature (webhook security).

    Args:
        secret_key: Secret key for signature validation

    Returns:
        Decorator function
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            signature = request.headers.get('X-Signature')
            if not signature:
                raise ValidationError("Request signature required", field="X-Signature")

            # Calculate expected signature
            body = request.get_data()
            expected_signature = hmac.new(
                secret_key.encode(),
                body,
                hashlib.sha256
            ).hexdigest()

            if not hmac.compare_digest(signature, expected_signature):
                app_logger.warning("Invalid request signature")
                raise ValidationError("Invalid request signature", field="X-Signature")

            return func(*args, **kwargs)

        return wrapper
    return decorator

def sanitize_headers():
    """
    Decorator to add security headers to responses.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            response = func(*args, **kwargs)

            # Add security headers
            if hasattr(response, 'headers'):
                response.headers['X-Content-Type-Options'] = 'nosniff'
                response.headers['X-Frame-Options'] = 'DENY'
                response.headers['X-XSS-Protection'] = '1; mode=block'
                response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'

            return response

        return wrapper
    return decorator

def log_security_event(event_type: str, details: Dict):
    """
    Log security-related events.

    Args:
        event_type: Type of security event
        details: Event details
    """
    app_logger.warning(f"Security Event - {event_type}: {details}")

def init_security(app):
    """
    Initialize security features for Flask app.

    Args:
        app: Flask application instance
    """
    # Configure CORS
    CORS(app, origins=config.CORS_ORIGINS, supports_credentials=True)

    # Add security middleware
    @app.before_request
    def security_middleware():
        # Log all requests
        app_logger.debug(f"Request: {request.method} {request.path} from {request.remote_addr}")

        # Block suspicious requests
        if _is_suspicious_request():
            log_security_event("suspicious_request", {
                "ip": request.remote_addr,
                "user_agent": request.headers.get('User-Agent'),
                "path": request.path
            })
            return jsonify({"error": "Forbidden"}), 403

    @app.after_request
    def add_security_headers(response):
        """Add security headers to all responses."""
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'

        if request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'

        return response

    app_logger.info("Security features initialized")

def _is_suspicious_request() -> bool:
    """
    Check if current request looks suspicious.

    Returns:
        True if request is suspicious
    """
    # In development mode, allow all requests for testing
    if current_app.config.get('FLASK_ENV') == 'development':
        return False

    user_agent = request.headers.get('User-Agent', '').lower()

    # Check for common malicious bot patterns (but allow curl and legitimate tools in dev)
    suspicious_patterns = [
        'malicious', 'attack', 'exploit', 'scanner'
    ]

    for pattern in suspicious_patterns:
        if pattern in user_agent:
            return True

    # Check for SQL injection patterns in query params
    query_string = request.query_string.decode().lower()
    sql_patterns = ['union select', 'drop table', 'insert into', 'update set', 'delete from', '--', "';"]

    for pattern in sql_patterns:
        if pattern in query_string:
            return True

    return False

class SecurityAudit:
    """Security audit logging."""

    @staticmethod
    def log_failed_auth(identifier: str, reason: str):
        """Log failed authentication attempt."""
        log_security_event("failed_auth", {
            "identifier": identifier,
            "reason": reason,
            "timestamp": datetime.now().isoformat()
        })

    @staticmethod
    def log_rate_limit_exceeded(identifier: str, endpoint: str):
        """Log rate limit exceeded."""
        log_security_event("rate_limit_exceeded", {
            "identifier": identifier,
            "endpoint": endpoint,
            "timestamp": datetime.now().isoformat()
        })

    @staticmethod
    def log_suspicious_activity(identifier: str, activity: str, details: Dict):
        """Log suspicious activity."""
        log_security_event("suspicious_activity", {
            "identifier": identifier,
            "activity": activity,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })