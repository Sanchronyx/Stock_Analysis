"""
Dynamic Column Mapping Service
Provides centralized column name management for CSV headers and database fields
"""

import json
import os
import logging
from typing import Dict, List, Any, Optional
from functools import lru_cache

logger = logging.getLogger(__name__)

class ColumnMapper:
    """Manages dynamic column mapping for stock data"""
    
    def __init__(self, config_path: str = "config/column_mapping.json"):
        self.config_path = config_path
        self._mapping_data = None
        self.load_mapping()
    
    def load_mapping(self):
        """Load column mapping configuration"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self._mapping_data = json.load(f)
            else:
                # Create default mapping if file doesn't exist
                self._create_default_mapping()
        except Exception as e:
            logger.error(f"Error loading column mapping: {e}")
            self._create_default_mapping()
    
    def _create_default_mapping(self):
        """Create default column mapping"""
        self._mapping_data = {
            "display_names": {
                "stock_id": "代號",
                "stock_name": "名稱",
                "stock_price": "股價",
                "price_change": "漲跌",
                "volume": "成交量",
                "market_cap": "市值",
                "week_52_range": "52週高低",
                "distance_from_high": "距高點"
            },
            "api_field_mapping": {
                "代號": "stock_id",
                "名稱": "stock_name",
                "股價": "stock_price",
                "漲跌": "price_change",
                "成交量": "volume",
                "市值": "market_cap",
                "52週高低": "week_52_range",
                "距高點": "distance_from_high"
            },
            "frontend_display": {
                "stock_id": "代號",
                "stock_name": "名稱",
                "stock_price": "股價",
                "price_change": "漲跌",
                "volume": "成交量",
                "market_cap": "市值",
                "week_52_range": "52週高低",
                "distance_from_high": "距高點"
            },
            "required_fields": [
                "stock_id", "stock_name", "stock_price",
                "price_change", "volume", "market_cap",
                "week_52_range", "distance_from_high"
            ]
        }
        self.save_mapping()
    
    def save_mapping(self):
        """Save current mapping to file"""
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self._mapping_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Error saving column mapping: {e}")
    
    @lru_cache(maxsize=None)
    def get_chinese_name(self, field_key: str) -> str:
        """Get Chinese display name for a field key"""
        return self._mapping_data.get("display_names", {}).get(field_key, field_key)
    
    @lru_cache(maxsize=None)
    def get_field_key(self, chinese_name: str) -> str:
        """Get field key from Chinese name"""
        return self._mapping_data.get("api_field_mapping", {}).get(chinese_name, chinese_name)
    
    def get_all_display_names(self) -> Dict[str, str]:
        """Get all display name mappings"""
        return self._mapping_data.get("display_names", {})
    
    def get_frontend_mapping(self) -> Dict[str, str]:
        """Get mapping for frontend display"""
        return self._mapping_data.get("frontend_display", {})
    
    def get_required_fields(self) -> List[str]:
        """Get list of required field keys"""
        return self._mapping_data.get("required_fields", [])
    
    def get_optional_fields(self) -> List[str]:
        """Get list of optional field keys"""
        return self._mapping_data.get("optional_fields", [])
    
    def map_csv_to_api(self, csv_data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert CSV data with Chinese headers to API format"""
        mapped_data = {}
        field_mapping = self._mapping_data.get("api_field_mapping", {})
        
        for chinese_name, value in csv_data.items():
            field_key = field_mapping.get(chinese_name)
            if field_key:
                mapped_data[field_key] = value
            else:
                # Keep unmapped fields as-is
                mapped_data[chinese_name] = value
        
        return mapped_data
    
    def map_api_to_frontend(self, api_data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert API data to frontend format with English names"""
        frontend_data = {}

        # Use English field names directly instead of Chinese
        for field_key, value in api_data.items():
            frontend_data[field_key] = str(value) if value is not None else ""

        return frontend_data
    
    def validate_csv_headers(self, csv_headers: List[str]) -> Dict[str, List[str]]:
        """Validate CSV headers against required fields"""
        field_mapping = self._mapping_data.get("api_field_mapping", {})
        required_fields = self.get_required_fields()
        
        # Check which required fields are missing
        missing_fields = []
        found_fields = []
        
        for chinese_header in csv_headers:
            field_key = field_mapping.get(chinese_header)
            if field_key in required_fields:
                found_fields.append(field_key)
        
        for required_field in required_fields:
            if required_field not in found_fields:
                missing_fields.append(self.get_chinese_name(required_field))
        
        return {
            "valid": len(missing_fields) == 0,
            "missing_fields": missing_fields,
            "found_fields": found_fields,
            "unmapped_headers": [h for h in csv_headers if h not in field_mapping]
        }
    
    def update_mapping(self, field_key: str, chinese_name: str):
        """Update a single field mapping"""
        if "display_names" not in self._mapping_data:
            self._mapping_data["display_names"] = {}
        if "api_field_mapping" not in self._mapping_data:
            self._mapping_data["api_field_mapping"] = {}
        if "frontend_display" not in self._mapping_data:
            self._mapping_data["frontend_display"] = {}
        
        # Update all mapping dictionaries
        self._mapping_data["display_names"][field_key] = chinese_name
        self._mapping_data["api_field_mapping"][chinese_name] = field_key
        self._mapping_data["frontend_display"][field_key] = chinese_name
        
        # Clear cache
        self.get_chinese_name.cache_clear()
        self.get_field_key.cache_clear()
        
        # Save changes
        self.save_mapping()
    
    def get_mapping_summary(self) -> Dict[str, Any]:
        """Get summary of current mapping configuration"""
        return {
            "total_fields": len(self._mapping_data.get("display_names", {})),
            "required_fields": len(self.get_required_fields()),
            "optional_fields": len(self.get_optional_fields()),
            "field_mappings": self._mapping_data.get("display_names", {}),
            "config_file": self.config_path
        }

# Global column mapper instance
column_mapper = ColumnMapper()

def get_column_mapper() -> ColumnMapper:
    """Get the global column mapper instance"""
    return column_mapper

def reload_column_mapping():
    """Reload column mapping from file"""
    column_mapper.load_mapping()
    return column_mapper