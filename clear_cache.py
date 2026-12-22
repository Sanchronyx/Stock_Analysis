"""Clear stock analysis cache from database"""
import sys
import os
import logging

# Add backend to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database.db_config import db_config
from database.database import StockAnalysis

# Configure logging for CLI script
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s'  # Simple format for user-facing CLI output
)
logger = logging.getLogger(__name__)

try:
    db_config.init_db()
    session = db_config.get_session()

    count = session.query(StockAnalysis).delete()
    session.commit()

    logger.info(f"Successfully cleared {count} cached stock analyses")
    session.close()
except Exception as e:
    logger.error(f"Error clearing cache: {e}")
    import traceback
    traceback.print_exc()
