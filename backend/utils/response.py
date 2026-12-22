"""
Standardized API Response Utilities

Provides consistent response formats across all API endpoints.
"""

from typing import Any, Dict, Optional, Tuple
from flask import jsonify
from datetime import datetime


def success_response(
    data: Any,
    message: Optional[str] = None,
    status_code: int = 200
) -> Tuple[Any, int]:
    """
    Create a standardized success response.

    Args:
        data: Response data (dict, list, str, etc.)
        message: Optional success message
        status_code: HTTP status code (default: 200)

    Returns:
        Tuple of (JSON response, status code)
    """
    response = {
        "success": True,
        "data": data,
        "timestamp": datetime.now().isoformat()
    }

    if message:
        response["message"] = message

    return jsonify(response), status_code


def error_response(
    error: str,
    message: Optional[str] = None,
    details: Optional[Any] = None,
    status_code: int = 500,
    error_code: Optional[str] = None
) -> Tuple[Any, int]:
    """
    Create a standardized error response.

    Args:
        error: Error description (user-friendly)
        message: Optional additional message
        details: Optional technical details (dict or string)
        status_code: HTTP status code (default: 500)
        error_code: Optional machine-readable error code

    Returns:
        Tuple of (JSON response, status code)

    Examples:
        >>> error_response("Stock not found", status_code=404)
        >>> error_response("Validation failed", details={"field": "price", "issue": "must be positive"}, status_code=400)
        >>> error_response("API quota exceeded", error_code="QUOTA_EXCEEDED", status_code=429)
    """
    response = {
        "success": False,
        "error": error,
        "timestamp": datetime.now().isoformat()
    }

    if message:
        response["message"] = message

    if error_code:
        response["error_code"] = error_code

    if details is not None:
        response["details"] = details

    return jsonify(response), status_code


def validation_error_response(
    field: str,
    issue: str,
    status_code: int = 400
) -> Tuple[Any, int]:
    """
    Create a validation error response.

    Args:
        field: Field name that failed validation
        issue: Description of validation issue
        status_code: HTTP status code (default: 400)

    Returns:
        Tuple of (JSON response, status code)
    """
    return error_response(
        error="Validation failed",
        details={"field": field, "issue": issue},
        status_code=status_code,
        error_code="VALIDATION_ERROR"
    )


def not_found_response(
    resource: str,
    status_code: int = 404
) -> Tuple[Any, int]:
    """
    Create a not found error response.

    Args:
        resource: Name of resource that wasn't found (e.g., "Stock", "User")
        status_code: HTTP status code (default: 404)

    Returns:
        Tuple of (JSON response, status code)
    """
    return error_response(
        error=f"{resource} not found",
        status_code=status_code,
        error_code="NOT_FOUND"
    )


def quota_exceeded_response(
    service: str,
    message: Optional[str] = None
) -> Tuple[Any, int]:
    """
    Create a quota exceeded error response.

    Args:
        service: Name of service that exceeded quota
        message: Optional user-friendly message

    Returns:
        Tuple of (JSON response, status code)
    """
    default_message = f"{service} API quota exceeded - please try again later"

    return error_response(
        error="Quota exceeded",
        message=message or default_message,
        status_code=429,
        error_code="QUOTA_EXCEEDED",
        details={"service": service}
    )


def service_unavailable_response(
    service: str,
    reason: Optional[str] = None
) -> Tuple[Any, int]:
    """
    Create a service unavailable error response.

    Args:
        service: Name of unavailable service
        reason: Optional reason for unavailability

    Returns:
        Tuple of (JSON response, status code)
    """
    return error_response(
        error=f"{service} service unavailable",
        message=reason,
        status_code=503,
        error_code="SERVICE_UNAVAILABLE"
    )
