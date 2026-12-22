"""
Query Analytics Routes

Provides analytics and A/B testing insights for ChromaDB query optimization.
"""

from flask import Blueprint, jsonify, request
import logging

logger = logging.getLogger(__name__)

query_analytics_bp = Blueprint('query_analytics', __name__)

# Import analytics functions
try:
    from ai_system.rag.prompts.prompt_templates import (
        get_query_analytics,
        compare_query_variants
    )
    ANALYTICS_AVAILABLE = True
except ImportError:
    ANALYTICS_AVAILABLE = False
    logger.warning("Query analytics not available")


@query_analytics_bp.route('/api/query-analytics', methods=['GET'])
def get_analytics():
    """
    Get overall query performance analytics.

    Query Parameters:
        template (optional): Specific query template to analyze

    Returns:
        JSON with performance metrics across variants
    """
    try:
        if not ANALYTICS_AVAILABLE:
            return jsonify({
                "error": "Query analytics not available",
                "message": "Analytics module not initialized"
            }), 503

        template = request.args.get('template')
        analytics = get_query_analytics(template)

        return jsonify({
            "status": "success",
            "analytics": analytics,
            "message": "Query performance analytics retrieved successfully"
        })

    except Exception as e:
        logger.error(f"Error fetching query analytics: {e}")
        return jsonify({
            "error": "Failed to fetch analytics",
            "details": str(e)
        }), 500


@query_analytics_bp.route('/api/query-analytics/compare/<template>', methods=['GET'])
def compare_variants(template):
    """
    Compare performance of different query variants for a specific template.

    Path Parameters:
        template: Query template name (e.g., "stock_analysis")

    Returns:
        JSON with variant comparison and recommendations
    """
    try:
        if not ANALYTICS_AVAILABLE:
            return jsonify({
                "error": "Query analytics not available",
                "message": "Analytics module not initialized"
            }), 503

        comparison = compare_query_variants(template)

        return jsonify({
            "status": "success",
            "comparison": comparison,
            "message": f"Variant comparison for {template} completed"
        })

    except Exception as e:
        logger.error(f"Error comparing query variants: {e}")
        return jsonify({
            "error": "Failed to compare variants",
            "details": str(e)
        }), 500


@query_analytics_bp.route('/api/query-analytics/variants', methods=['GET'])
def list_variants():
    """
    List available query variants and their descriptions.

    Returns:
        JSON with variant information
    """
    try:
        variants = {
            "stock_analysis": {
                "default": {
                    "description": "Balanced query with all dimensions (71 words)",
                    "focus": "Comprehensive analysis covering technical, fundamental, institutional, ML, and sentiment"
                },
                "concise": {
                    "description": "Compact query for faster retrieval (24 words)",
                    "focus": "Brief coverage of all key areas"
                },
                "detailed": {
                    "description": "Extensive query with explicit requirements (156 words)",
                    "focus": "Maximum context with detailed specifications for each dimension"
                },
                "technical_focus": {
                    "description": "Technical analysis emphasis (88 words)",
                    "focus": "Deep dive into technical indicators, chart patterns, and price action"
                }
            },
            "price_prediction": {
                "default": {
                    "description": "Technical and ML focused prediction query (48 words)",
                    "focus": "Short-term momentum, institutional flows, and ML signals"
                }
            }
        }

        return jsonify({
            "status": "success",
            "variants": variants,
            "message": "Available query variants listed"
        })

    except Exception as e:
        logger.error(f"Error listing variants: {e}")
        return jsonify({
            "error": "Failed to list variants",
            "details": str(e)
        }), 500


@query_analytics_bp.route('/api/query-analytics/test-variant', methods=['POST'])
def test_variant():
    """
    Test a specific query variant and log results.

    Request Body:
        {
            "stock_id": "2330",
            "stock_name": "TSMC",
            "current_price": "NT$500",
            "variant": "default"
        }

    Returns:
        JSON with query text and test confirmation
    """
    try:
        if not ANALYTICS_AVAILABLE:
            return jsonify({
                "error": "Query analytics not available"
            }), 503

        data = request.get_json()
        stock_id = data.get('stock_id')
        stock_name = data.get('stock_name')
        current_price = data.get('current_price')
        variant = data.get('variant', 'default')

        if not all([stock_id, stock_name, current_price]):
            return jsonify({
                "error": "Missing required parameters",
                "required": ["stock_id", "stock_name", "current_price"]
            }), 400

        # Import and use query function
        from ai_system.rag.prompts.prompt_templates import get_stock_analysis_query

        query_text = get_stock_analysis_query(stock_id, stock_name, current_price, variant)

        return jsonify({
            "status": "success",
            "variant": variant,
            "query_preview": query_text[:200] + "..." if len(query_text) > 200 else query_text,
            "query_length": len(query_text.split()),
            "message": f"Query variant '{variant}' generated and logged for testing"
        })

    except Exception as e:
        logger.error(f"Error testing variant: {e}")
        return jsonify({
            "error": "Failed to test variant",
            "details": str(e)
        }), 500
