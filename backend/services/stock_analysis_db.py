"""
Database service for storing and retrieving AI stock analysis
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, List, Any
import logging
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError

# Import database models
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from database.database import StockAnalysis, StockDataHistory, Base
from database.db_config import get_db

logger = logging.getLogger(__name__)

class StockAnalysisDBService:
    """Service for managing stock analysis in database"""
    
    def __init__(self):
        pass
    
    def get_db_session(self) -> Session:
        """Get database session"""
        return next(get_db())
    
    def save_stock_analysis(self, 
                           stock_id: str, 
                           stock_name: str,
                           ai_summary: str,
                           ai_investment_advice: str,
                           ai_pros_cons: str,
                           model_used: str = "gpt-3.5-turbo",
                           confidence_score: Optional[int] = None,
                           data_sources: Optional[Dict] = None,
                           generated_by_user: Optional[str] = None,
                           cache_hours: int = 24) -> Optional[StockAnalysis]:
        """Save AI analysis to database"""
        
        db = self.get_db_session()
        try:
            # Check if analysis already exists
            existing_analysis = db.query(StockAnalysis).filter_by(stock_id=stock_id).first()
            
            if existing_analysis:
                # Update existing analysis
                existing_analysis.stock_name = stock_name
                existing_analysis.ai_summary = ai_summary
                existing_analysis.ai_investment_advice = ai_investment_advice
                existing_analysis.ai_pros_cons = ai_pros_cons
                existing_analysis.model_used = model_used
                existing_analysis.confidence_score = confidence_score
                existing_analysis.data_sources = data_sources or {}
                existing_analysis.generated_by_user = generated_by_user
                existing_analysis.cache_expires_at = datetime.now(timezone.utc) + timedelta(hours=cache_hours)
                existing_analysis.updated_at = datetime.now(timezone.utc)
                
                analysis = existing_analysis
            else:
                # Create new analysis
                analysis = StockAnalysis(
                    stock_id=stock_id,
                    stock_name=stock_name,
                    ai_summary=ai_summary,
                    ai_investment_advice=ai_investment_advice,
                    ai_pros_cons=ai_pros_cons,
                    model_used=model_used,
                    confidence_score=confidence_score,
                    data_sources=data_sources or {},
                    generated_by_user=generated_by_user,
                    cache_expires_at=datetime.now(timezone.utc) + timedelta(hours=cache_hours)
                )
                db.add(analysis)
            
            db.commit()
            logger.info(f"Saved AI analysis for stock {stock_id}")
            return analysis
            
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error saving stock analysis for {stock_id}: {e}")
            return None
        finally:
            db.close()
    
    def get_stock_analysis(self, stock_id: str) -> Optional[StockAnalysis]:
        """Get AI analysis from database"""
        
        db = self.get_db_session()
        try:
            analysis = db.query(StockAnalysis).filter_by(stock_id=stock_id).first()
            
            if analysis:
                # Increment view count
                analysis.increment_view_count()
                db.commit()
                
            return analysis
            
        except SQLAlchemyError as e:
            logger.error(f"Error retrieving stock analysis for {stock_id}: {e}")
            return None
        finally:
            db.close()
    
    def get_cached_analysis(self, stock_id: str) -> Optional[Dict[str, str]]:
        """Get cached AI analysis if still valid"""
        
        analysis = self.get_stock_analysis(stock_id)
        
        if analysis and analysis.is_cache_valid:
            return {
                'ai_summary': analysis.ai_summary or '',
                'ai_response': analysis.ai_investment_advice or '',
                'pros_cons': analysis.ai_pros_cons or '',
                'generated_at': analysis.created_at.isoformat() if analysis.created_at else '',
                'model_used': analysis.model_used or '',
                'confidence_score': analysis.confidence_score
            }
        
        return None
    
    def invalidate_cache(self, stock_id: str) -> bool:
        """Invalidate cache for a specific stock"""
        
        db = self.get_db_session()
        try:
            analysis = db.query(StockAnalysis).filter_by(stock_id=stock_id).first()
            
            if analysis:
                analysis.cache_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
                db.commit()
                logger.info(f"Invalidated cache for stock {stock_id}")
                return True
                
            return False
            
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error invalidating cache for {stock_id}: {e}")
            return False
        finally:
            db.close()
    
    def get_analysis_stats(self) -> Dict[str, Any]:
        """Get statistics about stored analyses"""
        
        db = self.get_db_session()
        try:
            total_analyses = db.query(StockAnalysis).count()
            valid_cache_count = db.query(StockAnalysis).filter(
                StockAnalysis.cache_expires_at > datetime.now(timezone.utc)
            ).count()
            
            # Get most viewed stocks
            top_viewed = db.query(StockAnalysis).filter(
                StockAnalysis.view_count.isnot(None)
            ).order_by(StockAnalysis.view_count.desc()).limit(10).all()
            
            return {
                'total_analyses': total_analyses,
                'valid_cache_count': valid_cache_count,
                'expired_cache_count': total_analyses - valid_cache_count,
                'top_viewed_stocks': [
                    {
                        'stock_id': analysis.stock_id,
                        'stock_name': analysis.stock_name,
                        'view_count': analysis.view_count
                    }
                    for analysis in top_viewed
                ]
            }
            
        except SQLAlchemyError as e:
            logger.error(f"Error getting analysis stats: {e}")
            return {}
        finally:
            db.close()
    
    def cleanup_expired_cache(self) -> int:
        """Remove expired cache entries"""
        
        db = self.get_db_session()
        try:
            expired_count = db.query(StockAnalysis).filter(
                StockAnalysis.cache_expires_at < datetime.now(timezone.utc)
            ).count()
            
            # Delete expired entries (optional - you might want to keep them for historical purposes)
            # db.query(StockAnalysis).filter(
            #     StockAnalysis.cache_expires_at < datetime.now(timezone.utc)
            # ).delete()
            
            # Or just mark them as expired by setting cache_expires_at to None
            db.query(StockAnalysis).filter(
                StockAnalysis.cache_expires_at < datetime.now(timezone.utc)
            ).update({'cache_expires_at': None})
            
            db.commit()
            logger.info(f"Cleaned up {expired_count} expired cache entries")
            return expired_count
            
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error cleaning up expired cache: {e}")
            return 0
        finally:
            db.close()
    
    def save_stock_data_history(self, 
                               stock_id: str,
                               financial_data: Dict[str, Any],
                               current_price: Optional[str] = None,
                               market_cap: Optional[str] = None,
                               pe_ratio: Optional[str] = None,
                               dividend_yield: Optional[str] = None,
                               sector: Optional[str] = None,
                               data_source: str = 'csv_import') -> Optional[StockDataHistory]:
        """Save historical stock data"""
        
        db = self.get_db_session()
        try:
            # Check if data for today already exists
            today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
            existing_data = db.query(StockDataHistory).filter(
                and_(
                    StockDataHistory.stock_id == stock_id,
                    StockDataHistory.data_date >= today,
                    StockDataHistory.data_date < today + timedelta(days=1)
                )
            ).first()
            
            if existing_data:
                # Update existing data
                existing_data.financial_data = financial_data
                existing_data.current_price = current_price
                existing_data.market_cap = market_cap
                existing_data.pe_ratio = pe_ratio
                existing_data.dividend_yield = dividend_yield
                existing_data.sector = sector
                existing_data.updated_at = datetime.now(timezone.utc)
                
                data_history = existing_data
            else:
                # Create new data entry
                data_history = StockDataHistory(
                    stock_id=stock_id,
                    data_date=datetime.now(timezone.utc),
                    financial_data=financial_data,
                    current_price=current_price,
                    market_cap=market_cap,
                    pe_ratio=pe_ratio,
                    dividend_yield=dividend_yield,
                    sector=sector,
                    data_source=data_source
                )
                db.add(data_history)
            
            db.commit()
            return data_history
            
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error saving stock data history for {stock_id}: {e}")
            return None
        finally:
            db.close()

# Global instance
stock_analysis_db = StockAnalysisDBService()

def get_stock_analysis_db() -> StockAnalysisDBService:
    """Get the global stock analysis database service"""
    return stock_analysis_db