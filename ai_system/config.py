"""
Legacy configuration management - DEPRECATED

This module now acts as a bridge to the new unified configuration system.
All new code should use config.unified_config directly.
"""

import os
import sys
from typing import Dict, Optional
from pathlib import Path

# Add config directory to path for unified config import
config_dir = Path(__file__).parent.parent / 'config'
sys.path.insert(0, str(config_dir))

try:
    from unified_config import config as unified_config  # type: ignore
    UNIFIED_CONFIG_AVAILABLE = True
except ImportError:
    UNIFIED_CONFIG_AVAILABLE = False
    # Fallback to legacy behavior
    from dotenv import load_dotenv

class Config:
    """Legacy configuration management - now uses unified config system."""

    def __init__(self):
        if UNIFIED_CONFIG_AVAILABLE:
            # Use the new unified configuration system
            self.unified_config = unified_config

            # API Keys from unified config
            self.OPENAI_API_KEY = self.unified_config.OPENAI_API_KEY
            self.NEWS_API_KEY = self.unified_config.NEWS_API_KEY
            self.GEMINI_API_KEY = self.unified_config.GEMINI_API_KEY
            self.FRED_API_KEY = self.unified_config.FRED_API_KEY
            self.FINMIND_API_TOKEN = self.unified_config.FINMIND_API_TOKEN

            # Model configurations from unified config
            self.LLM_MODEL = self.unified_config.LLM_MODEL
            self.EMBEDDING_MODEL = self.unified_config.EMBEDDING_MODEL

            # RAG system settings from unified config
            self.PERSIST_DIRECTORY = self.unified_config.PERSIST_DIRECTORY
            self.MAX_TOKENS = self.unified_config.AI_MODEL_MAX_TOKENS
            self.TEMPERATURE = self.unified_config.AI_MODEL_TEMPERATURE

            # News API settings from unified config
            self.NEWS_API_BASE_URL = self.unified_config.NEWS_API_BASE_URL
            self.MAX_NEWS_ARTICLES = self.unified_config.MAX_NEWS_ARTICLES
        else:
            # Fallback to legacy loading for backwards compatibility
            self._load_legacy_config()

    def _load_legacy_config(self):
        """Fallback legacy configuration loading."""
        # Load environment variables from central .env file
        env_path = Path(__file__).parent.parent / '.env'
        if env_path.exists():
            load_dotenv(env_path)

        # API Keys - Get from environment variables
        self.OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
        self.NEWS_API_KEY = os.getenv('NEWS_API_KEY')
        self.GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
        self.FRED_API_KEY = os.getenv('FRED_API_KEY')
        self.FINMIND_API_TOKEN = os.getenv('FINMIND_API_TOKEN')

        # Model configurations (Gemini is primary, OpenAI is fallback)
        gemini_model = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash-lite')
        openai_model = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')
        self.LLM_MODEL = gemini_model  # Points to active model (Gemini)
        self.OPENAI_MODEL = openai_model
        self.GEMINI_MODEL = gemini_model
        self.EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')

        # RAG system settings
        self.PERSIST_DIRECTORY = os.getenv('PERSIST_DIRECTORY', './chroma_db')
        self.MAX_TOKENS = int(os.getenv('AI_MODEL_MAX_TOKENS', '1500'))
        self.TEMPERATURE = float(os.getenv('AI_MODEL_TEMPERATURE', '0.3'))

        # News API settings
        self.NEWS_API_BASE_URL = os.getenv('NEWS_API_BASE_URL', 'https://newsapi.org/v2')
        self.MAX_NEWS_ARTICLES = int(os.getenv('MAX_NEWS_ARTICLES', '10'))
        
    def get_openai_key(self) -> Optional[str]:
        """Get OpenAI API key with validation."""
        if UNIFIED_CONFIG_AVAILABLE:
            return self.unified_config.get_openai_key()
        else:
            key = os.getenv("OPENAI_API_KEY") or self.OPENAI_API_KEY
            if not key:
                raise ValueError("OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
            return key

    def get_gemini_api_key(self) -> Optional[str]:
        """Get Gemini API key with validation."""
        if UNIFIED_CONFIG_AVAILABLE:
            return self.unified_config.get_gemini_api_key()
        else:
            key = os.getenv("GEMINI_API_KEY") or self.GEMINI_API_KEY
            if not key:
                raise ValueError("Gemini API key not found. Please set GEMINI_API_KEY environment variable.")
            return key

    def get_news_api_key(self) -> Optional[str]:
        """Get News API key from environment variables."""
        key = os.getenv("NEWS_API_KEY") or self.NEWS_API_KEY
        if not key:
            raise ValueError("News API key not found. Please set NEWS_API_KEY environment variable.")
        return key

    def validate_api_keys(self) -> Dict[str, bool]:
        """Validate all API keys and return status."""
        validation_results = {}

        try:
            self.get_openai_key()
            validation_results['openai'] = True
        except ValueError:
            validation_results['openai'] = False

        try:
            self.get_gemini_api_key()
            validation_results['gemini'] = True
        except ValueError:
            validation_results['gemini'] = False

        try:
            self.get_news_api_key()
            validation_results['news'] = True
        except ValueError:
            validation_results['news'] = False

        try:
            self.get_tej_api_key()
            validation_results['tej'] = True
        except ValueError:
            validation_results['tej'] = False

        return validation_results
    
    def get_setting(self, key: str, default: Optional[str] = None) -> str:
        """Get a configuration setting."""
        # Get attribute from this class instance, return default if not found
        return getattr(self, key, default)

# Global config instance - Create a single instance to be used throughout the application
config = Config()