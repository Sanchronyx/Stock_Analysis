"""
Input validation utilities for the stock analysis application.
"""

import re
from typing import Any, Dict, List, Optional, Union, Tuple
from utils.error_handler import ValidationError

class StockValidator:
    """Validator for stock-related inputs."""

    @staticmethod
    def validate_stock_id(stock_id: str) -> str:
        """
        Validate Taiwan stock ID format.

        Args:
            stock_id: Stock ID to validate

        Returns:
            Cleaned stock ID

        Raises:
            ValidationError: If stock ID format is invalid
        """
        if not stock_id:
            raise ValidationError("Stock ID is required", field="stock_id")

        # Clean the stock ID
        cleaned_id = str(stock_id).strip()

        # Taiwan stock ID pattern: 4-6 digits
        if not re.match(r'^\d{4,6}$', cleaned_id):
            raise ValidationError(
                "Stock ID must be 4-6 digits for Taiwan stocks",
                field="stock_id"
            )

        return cleaned_id

    @staticmethod
    def validate_page_number(page: Any) -> int:
        """
        Validate page number for pagination.

        Args:
            page: Page number to validate

        Returns:
            Validated page number

        Raises:
            ValidationError: If page number is invalid
        """
        try:
            page_num = int(page)
            if page_num < 1:
                raise ValidationError("Page number must be greater than 0", field="page")
            if page_num > 10000:  # Reasonable upper limit
                raise ValidationError("Page number too large", field="page")
            return page_num
        except (ValueError, TypeError):
            raise ValidationError("Page number must be a valid integer", field="page")

    @staticmethod
    def validate_sort_params(sort_by: str, order: str) -> Tuple[str, str]:
        """
        Validate sorting parameters.

        Args:
            sort_by: Field to sort by
            order: Sort order (asc/desc)

        Returns:
            Tuple of validated (sort_by, order)

        Raises:
            ValidationError: If sort parameters are invalid
        """
        valid_sort_fields = ['rank', 'stock_id', 'stock_name', 'stock_price', 'price_change', 'volume']
        valid_orders = ['asc', 'desc']

        if sort_by not in valid_sort_fields:
            raise ValidationError(
                f"Invalid sort field. Must be one of: {', '.join(valid_sort_fields)}",
                field="sort_by"
            )

        if order not in valid_orders:
            raise ValidationError(
                f"Invalid sort order. Must be one of: {', '.join(valid_orders)}",
                field="order"
            )

        return sort_by, order

class CalculatorValidator:
    """Validator for calculator inputs."""

    @staticmethod
    def validate_calculator_inputs(stock_price: Any, shares: Any, yield_rate: Any) -> Tuple[float, int, float]:
        """
        Validate calculator input parameters.

        Args:
            stock_price: Stock price value
            shares: Number of shares
            yield_rate: Dividend yield rate

        Returns:
            Tuple of validated (stock_price, shares, yield_rate)

        Raises:
            ValidationError: If any input is invalid
        """
        # Validate stock price
        try:
            price = float(stock_price)
            if price <= 0:
                raise ValidationError("Stock price must be greater than 0", field="stock_price")
            if price > 10000:  # Reasonable upper limit for Taiwan stocks
                raise ValidationError("Stock price seems unreasonably high", field="stock_price")
        except (ValueError, TypeError):
            raise ValidationError("Stock price must be a valid number", field="stock_price")

        # Validate shares
        try:
            share_count = int(shares)
            if share_count <= 0:
                raise ValidationError("Number of shares must be greater than 0", field="shares")
            if share_count > 1000000:  # Reasonable upper limit
                raise ValidationError("Number of shares seems unreasonably high", field="shares")
        except (ValueError, TypeError):
            raise ValidationError("Number of shares must be a valid integer", field="shares")

        # Validate yield rate
        try:
            yield_val = float(yield_rate)
            if yield_val < 0:
                raise ValidationError("Yield rate cannot be negative", field="yield")
            if yield_val > 100:  # Assuming percentage input
                raise ValidationError("Yield rate seems unreasonably high", field="yield")
        except (ValueError, TypeError):
            raise ValidationError("Yield rate must be a valid number", field="yield")

        return price, share_count, yield_val

class QueryValidator:
    """Validator for search queries and general text inputs."""

    @staticmethod
    def validate_search_query(query: str) -> str:
        """
        Validate and sanitize search query.

        Args:
            query: Search query string

        Returns:
            Sanitized query string

        Raises:
            ValidationError: If query is invalid
        """
        if not query:
            raise ValidationError("Search query is required", field="query")

        # Clean the query
        cleaned_query = query.strip()

        if len(cleaned_query) < 1:
            raise ValidationError("Search query cannot be empty", field="query")

        if len(cleaned_query) > 100:
            raise ValidationError("Search query too long (max 100 characters)", field="query")

        # Remove potentially dangerous characters
        cleaned_query = re.sub(r'[<>"\';\\]', '', cleaned_query)

        return cleaned_query

    @staticmethod
    def sanitize_input(text: str, max_length: int = 1000) -> str:
        """
        Sanitize general text input.

        Args:
            text: Text to sanitize
            max_length: Maximum allowed length

        Returns:
            Sanitized text

        Raises:
            ValidationError: If text is invalid
        """
        if not isinstance(text, str):
            raise ValidationError("Input must be a string")

        cleaned_text = text.strip()

        if len(cleaned_text) > max_length:
            raise ValidationError(f"Input too long (max {max_length} characters)")

        # Remove potentially dangerous characters and HTML tags
        cleaned_text = re.sub(r'<[^>]*>', '', cleaned_text)  # Remove HTML tags
        cleaned_text = re.sub(r'[<>"\';\\]', '', cleaned_text)  # Remove dangerous chars

        return cleaned_text

def validate_request_json(required_fields: List[str], optional_fields: List[str] = None):
    """
    Decorator to validate JSON request body.

    Args:
        required_fields: List of required field names
        optional_fields: List of optional field names

    Returns:
        Decorator function
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            from flask import request

            if not request.is_json:
                raise ValidationError("Request must be JSON")

            data = request.get_json()
            if not data:
                raise ValidationError("Request body cannot be empty")

            # Check required fields
            missing_fields = [field for field in required_fields if field not in data]
            if missing_fields:
                raise ValidationError(
                    f"Missing required fields: {', '.join(missing_fields)}"
                )

            # Check for unexpected fields
            allowed_fields = set(required_fields + (optional_fields or []))
            unexpected_fields = set(data.keys()) - allowed_fields
            if unexpected_fields:
                raise ValidationError(
                    f"Unexpected fields: {', '.join(unexpected_fields)}"
                )

            return func(*args, **kwargs)
        return wrapper
    return decorator