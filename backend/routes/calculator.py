"""
Calculator route handlers.
"""

from flask import Blueprint, request, jsonify
from utils.validators import CalculatorValidator
from utils.error_handler import handle_errors
from utils.response import success_response, error_response

calculator_bp = Blueprint('calculator', __name__)

@calculator_bp.route('/api/calculator', methods=['POST'])
@handle_errors
def calculate_dividend():
    """
    Calculate dividend information based on stock price, shares, and yield rate.

    Request body:
        {
            "stock_price": float,
            "shares": int,
            "yield": float (percentage)
        }

    Returns:
        {
            "dividend_per_share": float,
            "total_dividend": float
        }
    """
    data = request.get_json()

    if not data:
        return error_response("Request body is required", status_code=400)

    # Extract parameters
    stock_price = data.get('stock_price')
    shares = data.get('shares')
    yield_rate = data.get('yield')

    # Validate required fields
    if stock_price is None or shares is None or yield_rate is None:
        return error_response(
            "Missing required fields: stock_price, shares, yield",
            status_code=400
        )

    # Validate inputs
    price, share_count, yield_val = CalculatorValidator.validate_calculator_inputs(
        stock_price, shares, yield_rate
    )

    # Calculate dividend
    dividend_per_share = price * (yield_val / 100)
    total_dividend = dividend_per_share * share_count

    result = {
        "dividend_per_share": round(dividend_per_share, 2),
        "total_dividend": round(total_dividend, 2)
    }

    return success_response(result)
