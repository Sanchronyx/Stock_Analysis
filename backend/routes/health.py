"""
Health Check Routes

Provides system health monitoring endpoints.
"""

from flask import Blueprint, jsonify
from datetime import datetime

health_bp = Blueprint('health', __name__)


@health_bp.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    # Import here to avoid circular dependency
    try:
        from app import AI_AGENT_AVAILABLE
    except:
        AI_AGENT_AVAILABLE = False

    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "stock-analysis-backend",
        "ai_agent_available": AI_AGENT_AVAILABLE
    })
