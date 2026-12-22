"""
Stock History Routes
Handles tracking and retrieving user's stock viewing history
"""

from flask import Blueprint, request, jsonify
from flask_cors import CORS
from datetime import datetime, timezone
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from database.database import UserStockHistory
from database.db_config import get_db
from auth import auth_required

# Create Blueprint
stock_history_bp = Blueprint('stock_history', __name__, url_prefix='/api/stock-history')
CORS(stock_history_bp)


@stock_history_bp.route('/', methods=['GET'])
@auth_required
def get_user_history():
    """Get user's stock viewing history"""
    db = request.db
    user = request.current_user

    try:
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)

        # Limit per_page to prevent abuse
        per_page = min(per_page, 100)

        # Query user's stock history, ordered by most recent first
        # Get unique stocks with their most recent view time
        history_query = db.query(
            UserStockHistory.stock_id,
            UserStockHistory.stock_name,
            UserStockHistory.viewed_at
        ).filter(
            UserStockHistory.user_id == user.id
        ).order_by(
            UserStockHistory.viewed_at.desc()
        )

        # Calculate pagination
        total = history_query.count()
        history_items = history_query.offset((page - 1) * per_page).limit(per_page).all()

        # Format response
        history_list = [
            {
                'stock_id': item.stock_id,
                'stock_name': item.stock_name,
                'viewed_at': item.viewed_at.isoformat() if item.viewed_at else None
            }
            for item in history_items
        ]

        return jsonify({
            'history': history_list,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page
            }
        }), 200

    except Exception as e:
        return jsonify({'error': f'Failed to retrieve history: {str(e)}'}), 500


@stock_history_bp.route('/record', methods=['POST'])
@auth_required
def record_stock_view():
    """Record a stock view in user's history"""
    db = request.db
    user = request.current_user

    try:
        data = request.get_json()

        if not data or not data.get('stock_id'):
            return jsonify({'error': 'stock_id is required'}), 400

        stock_id = data['stock_id']
        stock_name = data.get('stock_name', '')

        # Create new history entry
        history_entry = UserStockHistory(
            user_id=user.id,
            stock_id=stock_id,
            stock_name=stock_name,
            viewed_at=datetime.now(timezone.utc)
        )

        db.add(history_entry)
        db.commit()

        return jsonify({
            'message': 'Stock view recorded',
            'stock_id': stock_id
        }), 201

    except Exception as e:
        db.rollback()
        return jsonify({'error': f'Failed to record view: {str(e)}'}), 500


@stock_history_bp.route('/clear', methods=['DELETE'])
@auth_required
def clear_history():
    """Clear user's entire stock viewing history"""
    db = request.db
    user = request.current_user

    try:
        # Delete all history entries for this user
        deleted_count = db.query(UserStockHistory).filter(
            UserStockHistory.user_id == user.id
        ).delete()

        db.commit()

        return jsonify({
            'message': 'History cleared successfully',
            'deleted_count': deleted_count
        }), 200

    except Exception as e:
        db.rollback()
        return jsonify({'error': f'Failed to clear history: {str(e)}'}), 500
