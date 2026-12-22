"""
Centralized error handling for the stock analysis application.
"""

from functools import wraps
from typing import Dict, Any, Optional, Tuple
import traceback
from flask import jsonify, current_app
from utils.logger import app_logger

class AppError(Exception):
    """Base application error."""

    def __init__(self, message: str, status_code: int = 500, error_code: str = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or self.__class__.__name__

class ValidationError(AppError):
    """Error raised when input validation fails."""

    def __init__(self, message: str, field: str = None):
        super().__init__(message, status_code=400, error_code="VALIDATION_ERROR")
        self.field = field

class AIServiceError(AppError):
    """Error raised when AI service operations fail."""

    def __init__(self, message: str, service: str = None):
        super().__init__(message, status_code=503, error_code="AI_SERVICE_ERROR")
        self.service = service

class DatabaseError(AppError):
    """Error raised when database operations fail."""

    def __init__(self, message: str, operation: str = None):
        super().__init__(message, status_code=500, error_code="DATABASE_ERROR")
        self.operation = operation

class RateLimitError(AppError):
    """Error raised when rate limit is exceeded."""

    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(message, status_code=429, error_code="RATE_LIMIT_ERROR")

def handle_errors(func):
    """
    Decorator to handle exceptions and return appropriate JSON responses.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)

        except ValidationError as e:
            app_logger.warning(f"Validation error in {func.__name__}: {e.message}")
            return jsonify({
                "error": {
                    "code": e.error_code,
                    "message": e.message,
                    "field": e.field
                }
            }), e.status_code

        except AIServiceError as e:
            app_logger.error(f"AI service error in {func.__name__}: {e.message}")
            return jsonify({
                "error": {
                    "code": e.error_code,
                    "message": e.message,
                    "service": e.service
                }
            }), e.status_code

        except DatabaseError as e:
            app_logger.error(f"Database error in {func.__name__}: {e.message}")
            return jsonify({
                "error": {
                    "code": e.error_code,
                    "message": e.message,
                    "operation": e.operation
                }
            }), e.status_code

        except RateLimitError as e:
            app_logger.warning(f"Rate limit exceeded in {func.__name__}: {e.message}")
            return jsonify({
                "error": {
                    "code": e.error_code,
                    "message": e.message
                }
            }), e.status_code

        except AppError as e:
            app_logger.error(f"Application error in {func.__name__}: {e.message}")
            return jsonify({
                "error": {
                    "code": e.error_code,
                    "message": e.message
                }
            }), e.status_code

        except Exception as e:
            app_logger.error(f"Unexpected error in {func.__name__}: {str(e)}\n{traceback.format_exc()}")

            # In development, return detailed error info
            if current_app and current_app.config.get('DEBUG'):
                return jsonify({
                    "error": {
                        "code": "INTERNAL_ERROR",
                        "message": str(e),
                        "traceback": traceback.format_exc().split('\n')
                    }
                }), 500

            # In production, return generic error
            return jsonify({
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred"
                }
            }), 500

    return wrapper

def register_error_handlers(app):
    """
    Register error handlers with Flask app.
    """

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": {
                "code": "NOT_FOUND",
                "message": "Resource not found"
            }
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify({
            "error": {
                "code": "METHOD_NOT_ALLOWED",
                "message": "Method not allowed"
            }
        }), 405

    @app.errorhandler(500)
    def internal_error(error):
        app_logger.error(f"Internal server error: {str(error)}")
        return jsonify({
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Internal server error"
            }
        }), 500

class ErrorContext:
    """Context manager for error handling with additional context."""

    def __init__(self, operation: str, logger=None):
        self.operation = operation
        self.logger = logger or app_logger

    def __enter__(self):
        self.logger.debug(f"Starting operation: {self.operation}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.logger.error(f"Operation '{self.operation}' failed: {exc_val}")
            return False  # Re-raise the exception
        else:
            self.logger.debug(f"Operation '{self.operation}' completed successfully")
            return True