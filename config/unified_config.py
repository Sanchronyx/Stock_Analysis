"""
Unified Configuration Management for Stock Analysis System

This module provides a single, secure configuration system that serves both
the RAG system and the backend application. It eliminates the need for
multiple config files and ensures consistent settings across the entire system.
"""

import os
import logging
from typing import Dict, Any, Optional, List
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class UnifiedConfig:
    """
    Unified configuration management for the entire stock analysis system.

    This class consolidates all configuration needs for both RAG and backend
    components, providing secure API key management and consistent settings.
    """

    def __init__(self):
        """Initialize unified configuration with environment variable loading."""
        try:
            # Load environment variables from multiple possible locations
            self._load_environment_variables()

            # API Keys - Critical for system operation
            self._setup_api_keys()

            # Database Configuration
            self._setup_database_config()

            # AI Model Configuration
            self._setup_ai_model_config()

            # RAG System Configuration
            self._setup_rag_config()

            # Flask Application Configuration
            self._setup_flask_config()

            # Security Configuration
            self._setup_security_config()

            # External Services Configuration
            self._setup_external_services_config()

            # Validate configuration
            self._validate_configuration()

            logger.info("Unified configuration initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize unified configuration: {e}")
            raise RuntimeError(f"Configuration initialization failed: {e}") from e

    def _load_environment_variables(self):
        """Load environment variables from central .env file only."""
        # Use only the central .env file to prevent conflicts
        central_env_path = Path(__file__).parent.parent / '.env'

        env_loaded = False

        # Load from the central .env file
        if central_env_path.exists():
            load_dotenv(central_env_path)
            logger.info(f"Loaded environment variables from central .env file: {central_env_path}")
            env_loaded = True

        if not env_loaded:
            logger.warning("No .env file found, using system environment variables only")

        # Check for conflicting .env files
        self._check_for_conflicting_env_files()

    def _check_for_conflicting_env_files(self):
        """Check for conflicting .env files that could cause issues."""
        root_path = Path(__file__).parent.parent
        env_paths = {
            'root': root_path / '.env',
            'backend': root_path / 'backend' / '.env',
            'rag': root_path / 'rag' / '.env'
        }

        found_files = {name: path for name, path in env_paths.items() if path.exists()}

        # If more than one .env file exists, warn about potential conflicts
        if len(found_files) > 1:
            logger.warning(f"Found multiple .env files: {list(found_files.values())}. This may cause configuration conflicts. Consider using only one central .env file.")
        elif len(found_files) == 1 and 'root' in found_files:
            # Only root .env exists - this is the desired state, no warning needed
            pass

    def _setup_api_keys(self):
        """Setup API key configuration with validation."""
        # Primary AI providers
        self.OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
        self.GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

        # Data providers (actively used)
        self.NEWS_API_KEY = os.getenv('NEWS_API_KEY')
        self.FRED_API_KEY = os.getenv('FRED_API_KEY')
        self.FINMIND_API_TOKEN = os.getenv('FINMIND_API_TOKEN')

        # Optional/disabled providers (kept for backward compatibility)
        self.MARKET_STACK_API_KEY = os.getenv('MARKET_STACK_API_KEY')  # Provider disabled - free tier doesn't support Taiwan stocks

    def _setup_database_config(self):
        """Setup database configuration."""
        self.DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///stock_analysis.db')

    def _setup_ai_model_config(self):
        """Setup AI model configuration with cost-effective defaults."""
        # Primary LLM (Gemini - currently active)
        self.GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash-lite')

        # Fallback LLM (OpenAI - optional)
        self.OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-3.5-turbo')

        # Legacy LLM_MODEL (deprecated - points to active model for backward compatibility)
        self.LLM_MODEL = self.GEMINI_MODEL

        # Embedding Model (uses HuggingFace sentence transformers - free)
        self.EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')

        # Model Parameters
        self.AI_MODEL_TEMPERATURE = float(os.getenv('AI_MODEL_TEMPERATURE', '0.3'))
        self.AI_MODEL_MAX_TOKENS = int(os.getenv('AI_MODEL_MAX_TOKENS', '1500'))
        self.AI_REQUEST_TIMEOUT = int(os.getenv('AI_REQUEST_TIMEOUT', '30'))
        self.AI_CACHE_TTL = int(os.getenv('AI_CACHE_TTL', '300'))

        # AI Agent Configuration
        # USE_SEMANTIC_KERNEL: Enable/disable Semantic Kernel agent features
        # - True: Use SK planner with multi-step reasoning, tool calling, and orchestration
        # - False: Use direct RAG + LLM (faster, more predictable, current behavior)
        self.USE_SEMANTIC_KERNEL = os.getenv('USE_SEMANTIC_KERNEL', 'false').lower() == 'true'

        # Agent behavior settings (only used when USE_SEMANTIC_KERNEL=true)
        self.AGENT_MAX_ITERATIONS = int(os.getenv('AGENT_MAX_ITERATIONS', '5'))  # Max planning steps
        self.AGENT_ENABLE_MEMORY = os.getenv('AGENT_ENABLE_MEMORY', 'false').lower() == 'true'  # Conversation memory
        self.AGENT_PLANNER_TYPE = os.getenv('AGENT_PLANNER_TYPE', 'sequential')  # sequential, action, stepwise

    def _setup_rag_config(self):
        """Setup RAG system configuration."""
        self.PERSIST_DIRECTORY = os.getenv('PERSIST_DIRECTORY', './chroma_db')
        self.VECTOR_DB_TYPE = os.getenv('VECTOR_DB_TYPE', 'chroma')

        # Document processing
        self.CHUNK_SIZE = int(os.getenv('CHUNK_SIZE', '1000'))
        self.CHUNK_OVERLAP = int(os.getenv('CHUNK_OVERLAP', '200'))

        # Retrieval settings
        self.RETRIEVAL_K = int(os.getenv('RETRIEVAL_K', '10'))

    def _setup_flask_config(self):
        """Setup Flask application configuration."""
        self.SECRET_KEY = os.getenv('SECRET_KEY')
        self.FLASK_ENV = os.getenv('FLASK_ENV', 'development')
        self.FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'

    def _setup_security_config(self):
        """Setup security configuration."""
        self.JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')
        self.JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', '3600'))

        # CORS Configuration
        cors_origins_str = os.getenv('CORS_ORIGINS', 'http://localhost:3000,http://localhost:5173')
        self.CORS_ORIGINS = [origin.strip() for origin in cors_origins_str.split(',')]

        # Rate Limiting
        self.RATE_LIMIT_PER_MINUTE = int(os.getenv('RATE_LIMIT_PER_MINUTE', '60'))
        self.API_KEY_REQUIRED = os.getenv('API_KEY_REQUIRED', 'false').lower() == 'true'

        # Logging Configuration
        self.LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
        self.LOG_FILE_SIZE = int(os.getenv('LOG_FILE_SIZE', str(10 * 1024 * 1024)))  # 10MB
        self.LOG_BACKUP_COUNT = int(os.getenv('LOG_BACKUP_COUNT', '5'))

        # Cache Configuration
        self.CACHE_TYPE = os.getenv('CACHE_TYPE', 'simple')
        self.CACHE_DEFAULT_TIMEOUT = int(os.getenv('CACHE_DEFAULT_TIMEOUT', '300'))
        self.REDIS_URL = os.getenv('REDIS_URL')

        # Pagination Configuration
        self.DEFAULT_PAGE_SIZE = int(os.getenv('DEFAULT_PAGE_SIZE', '20'))
        self.MAX_PAGE_SIZE = int(os.getenv('MAX_PAGE_SIZE', '100'))

    def _setup_external_services_config(self):
        """Setup external services configuration."""
        # News API
        self.NEWS_API_BASE_URL = os.getenv('NEWS_API_BASE_URL', 'https://newsapi.org/v2')
        self.MAX_NEWS_ARTICLES = int(os.getenv('MAX_NEWS_ARTICLES', '10'))

        # MarketStack API (optional - currently disabled)
        self.MARKET_STACK_BASE_URL = os.getenv('MARKET_STACK_BASE_URL', 'http://api.marketstack.com/v1')
        self.MARKET_STACK_MAX_RECORDS = int(os.getenv('MARKET_STACK_MAX_RECORDS', '100'))

    def _validate_configuration(self):
        """Validate critical configuration settings."""
        validation_results = self.validate_api_keys()

        # Check if at least one AI provider is available
        if not validation_results.get('openai') and not validation_results.get('gemini'):
            raise ValueError("At least one AI provider (OpenAI or Gemini) must be configured")

        # Validate Flask secret key (REQUIRED - no default for security)
        if not self.SECRET_KEY:
            raise ValueError("SECRET_KEY environment variable must be set - no default allowed for security. Generate one with: python -c 'import secrets; print(secrets.token_hex(32))'")

    # API Key Getter Methods with Validation
    def get_openai_key(self) -> Optional[str]:
        """Get OpenAI API key with validation."""
        if not self.OPENAI_API_KEY:
            raise ValueError("OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
        return self.OPENAI_API_KEY

    def get_gemini_api_key(self) -> Optional[str]:
        """Get Gemini API key with validation."""
        if not self.GEMINI_API_KEY:
            raise ValueError("Gemini API key not found. Please set GEMINI_API_KEY environment variable.")
        return self.GEMINI_API_KEY

    def get_news_api_key(self) -> Optional[str]:
        """Get News API key with validation."""
        if not self.NEWS_API_KEY:
            raise ValueError("News API key not found. Please set NEWS_API_KEY environment variable.")
        return self.NEWS_API_KEY

    def get_marketstack_api_key(self) -> Optional[str]:
        """Get MarketStack API key (optional - provider currently disabled)."""
        return self.MARKET_STACK_API_KEY

    def validate_api_keys(self) -> Dict[str, bool]:
        """Validate all API keys and return status."""
        validation_results = {}

        # OpenAI validation
        try:
            key = self.OPENAI_API_KEY
            validation_results['openai'] = bool(key and key != 'your_openai_api_key_here')
        except:
            validation_results['openai'] = False

        # Gemini validation
        try:
            key = self.GEMINI_API_KEY
            validation_results['gemini'] = bool(key and key != 'your_gemini_api_key_here')
        except:
            validation_results['gemini'] = False

        # News API validation
        try:
            key = self.NEWS_API_KEY
            validation_results['news'] = bool(key and key != 'your_news_api_key_here')
        except:
            validation_results['news'] = False

        # MarketStack validation (optional - provider disabled)
        try:
            key = self.MARKET_STACK_API_KEY
            validation_results['marketstack'] = bool(key and key != 'your_marketstack_api_key_here')
        except:
            validation_results['marketstack'] = False

        # FRED validation
        try:
            key = self.FRED_API_KEY
            validation_results['fred'] = bool(key and key != 'your_fred_api_key_here')
        except:
            validation_results['fred'] = False

        # FinMind validation
        try:
            key = self.FINMIND_API_TOKEN
            validation_results['finmind'] = bool(key and key != 'your_finmind_token_here')
        except:
            validation_results['finmind'] = False

        return validation_results

    def get_ai_provider_status(self) -> Dict[str, bool]:
        """Get the availability status of AI providers."""
        validation = self.validate_api_keys()
        return {
            'openai_available': validation.get('openai', False),
            'gemini_available': validation.get('gemini', False),
            'any_ai_available': validation.get('openai', False) or validation.get('gemini', False)
        }

    def get_flask_config(self) -> Dict[str, Any]:
        """Get Flask-specific configuration."""
        return {
            'SECRET_KEY': self.SECRET_KEY,
            'DATABASE_URL': self.DATABASE_URL,
            'FLASK_ENV': self.FLASK_ENV,
            'DEBUG': self.FLASK_DEBUG,
            'JWT_SECRET_KEY': self.JWT_SECRET_KEY,
            'JWT_ACCESS_TOKEN_EXPIRES': self.JWT_ACCESS_TOKEN_EXPIRES
        }

    def get_rag_config(self) -> Dict[str, Any]:
        """Get RAG system specific configuration."""
        return {
            'persist_directory': self.PERSIST_DIRECTORY,
            'llm_model': self.LLM_MODEL,
            'embedding_model': self.EMBEDDING_MODEL,
            'temperature': self.AI_MODEL_TEMPERATURE,
            'max_tokens': self.AI_MODEL_MAX_TOKENS,
            'chunk_size': self.CHUNK_SIZE,
            'chunk_overlap': self.CHUNK_OVERLAP,
            'retrieval_k': self.RETRIEVAL_K
        }

    def get_cache_config(self) -> Dict[str, Any]:
        """Get cache configuration."""
        cache_config = {
            'CACHE_TYPE': self.CACHE_TYPE,
            'CACHE_DEFAULT_TIMEOUT': self.CACHE_DEFAULT_TIMEOUT
        }
        if self.CACHE_TYPE == 'redis' and hasattr(self, 'REDIS_URL') and self.REDIS_URL:
            cache_config['CACHE_REDIS_URL'] = self.REDIS_URL
        return cache_config

    def get_setting(self, key: str, default: Optional[Any] = None) -> Any:
        """Get a configuration setting by key."""
        return getattr(self, key, default)

    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system configuration status."""
        api_status = self.validate_api_keys()
        ai_status = self.get_ai_provider_status()

        return {
            'config_initialized': True,
            'api_keys': api_status,
            'ai_providers': ai_status,
            'database_configured': bool(self.DATABASE_URL),
            'flask_configured': bool(self.SECRET_KEY),
            'rag_configured': bool(self.PERSIST_DIRECTORY),
            'system_ready': (
                ai_status['any_ai_available'] and
                bool(self.DATABASE_URL) and
                bool(self.SECRET_KEY)
            )
        }


# Global unified config instance
config = UnifiedConfig()


# Legacy compatibility functions for existing code
def get_config() -> UnifiedConfig:
    """Get the global configuration instance."""
    return config


# Flask configuration classes for different environments
class DevelopmentConfig:
    """Development configuration - delegates to UnifiedConfig."""
    def __init__(self):
        self._unified = config

        # Flask settings
        self.DEBUG = True
        self.TESTING = False
        self.SECRET_KEY = config.SECRET_KEY or 'dev-secret-key'
        self.FLASK_ENV = 'development'

        # Copy all settings from unified config
        self.DATABASE_URL = config.DATABASE_URL
        self.GEMINI_API_KEY = config.GEMINI_API_KEY
        self.OPENAI_API_KEY = config.OPENAI_API_KEY
        self.NEWS_API_KEY = config.NEWS_API_KEY
        self.FRED_API_KEY = config.FRED_API_KEY
        self.FINMIND_API_TOKEN = config.FINMIND_API_TOKEN
        self.MARKET_STACK_API_KEY = config.MARKET_STACK_API_KEY  # Optional - provider disabled

        # AI Configuration
        self.AI_MODEL_TEMPERATURE = config.AI_MODEL_TEMPERATURE
        self.AI_MODEL_MAX_TOKENS = config.AI_MODEL_MAX_TOKENS
        self.AI_REQUEST_TIMEOUT = config.AI_REQUEST_TIMEOUT
        self.AI_CACHE_TTL = config.AI_CACHE_TTL

        # Security Configuration
        self.CORS_ORIGINS = config.CORS_ORIGINS
        self.RATE_LIMIT_PER_MINUTE = config.RATE_LIMIT_PER_MINUTE
        self.API_KEY_REQUIRED = config.API_KEY_REQUIRED

        # Logging Configuration
        self.LOG_LEVEL = config.LOG_LEVEL
        self.LOG_FILE_SIZE = config.LOG_FILE_SIZE
        self.LOG_BACKUP_COUNT = config.LOG_BACKUP_COUNT

        # Cache Configuration
        self.CACHE_TYPE = config.CACHE_TYPE
        self.CACHE_DEFAULT_TIMEOUT = config.CACHE_DEFAULT_TIMEOUT
        self.REDIS_URL = config.REDIS_URL

        # Pagination Configuration
        self.DEFAULT_PAGE_SIZE = config.DEFAULT_PAGE_SIZE
        self.MAX_PAGE_SIZE = config.MAX_PAGE_SIZE

        # RAG Configuration
        self.PERSIST_DIRECTORY = config.PERSIST_DIRECTORY
        self.NEWS_API_BASE_URL = config.NEWS_API_BASE_URL
        self.MAX_NEWS_ARTICLES = config.MAX_NEWS_ARTICLES
        self.TEJ_MAX_RECORDS = config.TEJ_MAX_RECORDS

    def get_openai_key(self):
        """Get OpenAI API key."""
        return self.OPENAI_API_KEY

    def get_news_api_key(self):
        """Get News API key."""
        return self.NEWS_API_KEY

    def get_tej_api_key(self):
        """Get TEJ API key."""
        return self.TEJ_API_KEY

    def get_gemini_api_key(self):
        """Get Gemini API key."""
        return self.GEMINI_API_KEY

    @classmethod
    def get_ai_model_config(cls):
        """Get AI model configuration."""
        return config.get_ai_model_config()

    @classmethod
    def get_database_config(cls):
        """Get database configuration."""
        return config.get_database_config()

    @classmethod
    def get_security_config(cls):
        """Get security configuration."""
        return {
            'cors_origins': config.CORS_ORIGINS,
            'rate_limit_per_minute': config.RATE_LIMIT_PER_MINUTE,
            'api_key_required': config.API_KEY_REQUIRED
        }

    @classmethod
    def get_cache_config(cls):
        """Get cache configuration."""
        cache_config = {
            'CACHE_TYPE': config.CACHE_TYPE,
            'CACHE_DEFAULT_TIMEOUT': config.CACHE_DEFAULT_TIMEOUT
        }
        if config.CACHE_TYPE == 'redis' and config.REDIS_URL:
            cache_config['CACHE_REDIS_URL'] = config.REDIS_URL
        return cache_config


class ProductionConfig(DevelopmentConfig):
    """Production configuration - strict security."""
    def __init__(self):
        super().__init__()
        self.DEBUG = False
        self.TESTING = False
        self.FLASK_ENV = 'production'
        self.LOG_LEVEL = 'WARNING'

        if not self.SECRET_KEY or self.SECRET_KEY == 'dev-secret-key':
            raise ValueError("SECRET_KEY must be set in production")


class TestingConfig(DevelopmentConfig):
    """Testing configuration - isolated environment."""
    def __init__(self):
        super().__init__()
        self.TESTING = True
        self.DEBUG = True
        self.FLASK_ENV = 'testing'
        self.SECRET_KEY = 'test-secret-key'
        self.DATABASE_URL = 'sqlite:///:memory:'
        self.AI_CACHE_TTL = 0  # Disable caching in tests


# Configuration factory
def get_flask_config(env: str = None):
    """Get Flask configuration based on environment."""
    env = env or config.FLASK_ENV or 'development'

    configs = {
        'development': DevelopmentConfig,
        'production': ProductionConfig,
        'testing': TestingConfig
    }

    config_class = configs.get(env, DevelopmentConfig)
    return config_class()