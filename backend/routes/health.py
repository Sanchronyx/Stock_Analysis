"""
Health Check Routes

Provides system health monitoring endpoints.
"""

from flask import Blueprint, g, jsonify
from datetime import datetime

health_bp = Blueprint('health', __name__)


@health_bp.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "stock-analysis-backend",
        "ai_agent_available": g.get("recommend") is not None
    })
