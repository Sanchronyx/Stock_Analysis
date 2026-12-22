import threading
from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import os
import json
from datetime import datetime
import logging
import sys

# Add parent directory to path for database imports
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

# Import configuration and utilities
from config.settings import get_config
from utils.logger import setup_logger, app_logger, ai_logger, api_logger

# Initialize logger
logger = app_logger
from utils.error_handler import handle_errors, register_error_handlers
from utils.validators import StockValidator, CalculatorValidator, QueryValidator
from utils.security import rate_limit, api_rate_limiter, ai_rate_limiter, init_security
from utils.cache import init_cache, cached_ai_response, cache_stock_data

# Import services
from services.column_mapper import get_column_mapper
from services.stock_analysis_db import get_stock_analysis_db
from services.stock_service import get_available_stocks, format_stock_data

# Import unified AI system (includes AI Agent + RAG)
try:
    # Add ai_system directory to Python path
    current_dir = os.path.dirname(__file__)  # backend/
    project_root = os.path.dirname(current_dir)  # Stock_Analysis/
    ai_system_dir = os.path.join(project_root, 'ai_system')
    if ai_system_dir not in sys.path:
        sys.path.insert(0, ai_system_dir)

    # Also add project root to path for module imports
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    # Import unified AI system functions
    from ai_system.agent import initialize_agent_service, sync_get_recommendation, sync_process_query
    AI_AGENT_AVAILABLE = True
    ai_logger.info("Unified AI System (Agent + RAG) available")
except ImportError as e:
    ai_logger.warning(f"Unified AI System not available: {e}")
    AI_AGENT_AVAILABLE = False

    # Define dummy functions when AI system is not available
    def sync_get_recommendation(stock_id, query):
        return {"error": "AI System not available"}

    def sync_process_query(query, stock_id):
        return {"error": "AI System not available"}

    def initialize_agent_service(api_key):
        pass

# Import auth blueprint
from auth import auth_bp

# Import Taiwan stocks blueprint
from routes.taiwan_stocks import taiwan_stocks_bp

# Import health check blueprint
from routes.health import health_bp

# Import stocks blueprint
from routes.stocks import stocks_bp

# Import AI analysis blueprint
from routes.ai_analysis import ai_analysis_bp

# Import query analytics blueprint
from routes.query_analytics import query_analytics_bp

# Import stock history blueprint
from routes.stock_history import stock_history_bp

# Import calculator blueprint
from routes.calculator import calculator_bp

def create_app(config_class=None):
    """Application factory pattern."""
    app = Flask(__name__)

    # Load configuration
    if config_class is None:
        config_class = get_config()

    # Handle both class and instance cases
    if isinstance(config_class, type):
        config_instance = config_class()
    else:
        config_instance = config_class

    app.config.from_object(config_instance)

    # Initialize extensions
    init_security(app)
    init_cache(app)
    register_error_handlers(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(taiwan_stocks_bp)
    app.register_blueprint(stocks_bp)
    app.register_blueprint(ai_analysis_bp)
    app.register_blueprint(query_analytics_bp)
    app.register_blueprint(stock_history_bp)
    app.register_blueprint(calculator_bp)
    app.register_blueprint(health_bp)

    # Register routes
    register_routes(app)
    app.before_request(ensure_services_initialized)

    return app

def load_stock_data():
    """Load stock data - using get_available_stocks for now"""
    return get_available_stocks()

def register_routes(app):
    """Register all application routes."""

    # Stock routes moved to routes/stocks.py
    # AI analysis routes moved to routes/ai_analysis.py
    # Calculator route removed (not needed)


    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Endpoint not found"}), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({"error": "Internal server error"}), 500

# Initialize unified AI Agent service (includes RAG internally) on startup
def initialize_services():
    """Initialize unified AI Agent service when the app starts"""
    # Initialize AI agent with RAG integration
    if AI_AGENT_AVAILABLE:
        try:
            import asyncio
            from config.settings import config

            # Get Gemini API key and external API keys
            gemini_key = config.GEMINI_API_KEY
            marketstack_key = config.MARKET_STACK_API_KEY

            if gemini_key:
                logger.info("Initializing AI Agent service with Modular RAG integration...")
                # Run async initialization in background
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(initialize_agent_service(
                        gemini_key,
                        marketstack_key=marketstack_key
                    ))
                    logger.info("AI Agent service (with Modular RAG + External APIs) initialized successfully!")
                except Exception as agent_error:
                    logger.error(f"AI Agent initialization failed: {agent_error}")
                finally:
                    loop.close()
            else:
                logger.warning("Gemini API key not found. AI Agent features will be disabled.")
        except Exception as e:
            logger.error(f"Failed to initialize AI Agent: {e}")
    else:
        logger.warning("AI Agent not available. All AI features will be disabled.")

_services_lock = threading.Lock()
_services_initialized = False
def ensure_services_initialized():
    global _services_initialized
    if os.getenv('SKIP_RAG_INIT') == '1' or _services_initialized:
        return
    with _services_lock:
        if not _services_initialized:
            initialize_services()
            _services_initialized = True
app = create_app()
# Stock utility functions moved to services/stock_service.py

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)