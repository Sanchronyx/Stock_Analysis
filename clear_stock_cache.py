"""
Clear ChromaDB cache for specific stocks to force re-indexing with updated data format.
"""

import sys
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add ai_system to path
sys.path.insert(0, '.')

from ai_system.rag.core import get_rag_service

def clear_stock_cache(stock_ids):
    """Clear ChromaDB cache for specific stocks"""
    try:
        rag = get_rag_service()

        for stock_id in stock_ids:
            logger.info(f"Clearing cache for stock {stock_id}...")

            # Delete all documents for this stock from vector store
            if hasattr(rag.vector_store, 'delete'):
                try:
                    # Try to delete by filter
                    rag.vector_store.delete(filter={"symbol": stock_id})
                    logger.info(f"✓ Deleted cached documents for stock {stock_id}")
                except Exception as e:
                    logger.warning(f"Could not delete by filter: {e}")
                    # Alternative: clear entire collection and re-index
                    logger.info("Attempting to reset collection...")
                    if hasattr(rag.vector_store, 'reset'):
                        rag.vector_store.reset()
                        logger.info("✓ Reset vector store collection")

            # Re-index with fresh data
            logger.info(f"Re-indexing stock {stock_id} with updated format...")
            result = rag.index_stock(stock_id)

            if result.get('status') == 'success':
                logger.info(f"✓ Successfully re-indexed stock {stock_id}")
            else:
                logger.error(f"✗ Failed to re-index stock {stock_id}: {result}")

        logger.info("Cache clearing complete!")

    except Exception as e:
        logger.error(f"Error clearing cache: {e}", exc_info=True)

if __name__ == "__main__":
    # Clear cache for problematic stocks
    stocks_to_clear = ['2618', '3711', '2330']  # Add more as needed

    print(f"Clearing ChromaDB cache for stocks: {stocks_to_clear}")
    print("This will force re-indexing with updated price format...\n")

    clear_stock_cache(stocks_to_clear)

    print("\n✓ Done! Test the stocks again to verify correct prices.")
