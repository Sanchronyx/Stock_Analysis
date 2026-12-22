"""
Caching utilities for the stock analysis application.
"""

import json
import hashlib
from functools import wraps
from typing import Any, Optional, Callable, Dict
from datetime import datetime, timedelta
import pickle
import os
from pathlib import Path

from flask_caching import Cache
from config.settings import config
from utils.logger import app_logger

# Initialize Flask-Caching
cache = Cache()

class AIResponseCache:
    """Cache for AI responses with file-based storage."""

    def __init__(self, cache_dir: str = "cache", default_ttl: int = 300):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.default_ttl = default_ttl

    def _get_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key from function arguments."""
        key_data = {
            'args': args,
            'kwargs': kwargs
        }
        key_string = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_string.encode()).hexdigest()

    def _get_cache_file_path(self, key: str) -> Path:
        """Get the file path for a cache key."""
        return self.cache_dir / f"{key}.cache"

    def _is_cache_valid(self, file_path: Path, ttl: int) -> bool:
        """Check if cache file is still valid."""
        if not file_path.exists():
            return False

        file_age = datetime.now() - datetime.fromtimestamp(file_path.stat().st_mtime)
        return file_age.total_seconds() < ttl

    def get(self, key: str, ttl: Optional[int] = None) -> Optional[Any]:
        """Get value from cache."""
        ttl = ttl or self.default_ttl
        file_path = self._get_cache_file_path(key)

        if not self._is_cache_valid(file_path, ttl):
            return None

        try:
            with open(file_path, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            app_logger.warning(f"Failed to load cache file {file_path}: {e}")
            return None

    def set(self, key: str, value: Any) -> None:
        """Set value in cache."""
        file_path = self._get_cache_file_path(key)

        try:
            with open(file_path, 'wb') as f:
                pickle.dump(value, f)
        except Exception as e:
            app_logger.warning(f"Failed to save cache file {file_path}: {e}")

    def delete(self, key: str) -> None:
        """Delete value from cache."""
        file_path = self._get_cache_file_path(key)
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception as e:
                app_logger.warning(f"Failed to delete cache file {file_path}: {e}")

    def clear(self) -> None:
        """Clear all cache files."""
        try:
            for cache_file in self.cache_dir.glob("*.cache"):
                cache_file.unlink()
            app_logger.info("Cache cleared successfully")
        except Exception as e:
            app_logger.warning(f"Failed to clear cache: {e}")

    def cleanup_expired(self, ttl: Optional[int] = None) -> None:
        """Remove expired cache files."""
        ttl = ttl or self.default_ttl
        now = datetime.now()

        try:
            for cache_file in self.cache_dir.glob("*.cache"):
                file_age = now - datetime.fromtimestamp(cache_file.stat().st_mtime)
                if file_age.total_seconds() > ttl:
                    cache_file.unlink()
                    app_logger.debug(f"Removed expired cache file: {cache_file}")
        except Exception as e:
            app_logger.warning(f"Failed to cleanup expired cache: {e}")

# Global AI cache instance
ai_cache = AIResponseCache(default_ttl=config.AI_CACHE_TTL)

def cached_ai_response(ttl: Optional[int] = None, key_prefix: str = ""):
    """
    Decorator to cache AI responses.

    Args:
        ttl: Time-to-live in seconds
        key_prefix: Prefix for cache key

    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            cache_key = ai_cache._get_cache_key(key_prefix, func.__name__, *args, **kwargs)

            # Try to get from cache
            cached_result = ai_cache.get(cache_key, ttl)
            if cached_result is not None:
                app_logger.debug(f"Cache hit for {func.__name__}")
                return cached_result

            # Execute function and cache result
            app_logger.debug(f"Cache miss for {func.__name__}, executing function")
            result = func(*args, **kwargs)

            # Cache the result
            ai_cache.set(cache_key, result)

            return result

        # Add cache management methods to the wrapped function
        wrapper.clear_cache = lambda: ai_cache.clear()
        wrapper.cache_key = lambda *a, **kw: ai_cache._get_cache_key(key_prefix, func.__name__, *a, **kw)

        return wrapper
    return decorator

def cache_stock_data(timeout: int = 300):
    """
    Decorator to cache stock data using Flask-Caching.

    Args:
        timeout: Cache timeout in seconds

    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key = f"stock_data:{func.__name__}:{hash(str(args) + str(sorted(kwargs.items())))}"

            # Try to get from cache
            result = cache.get(cache_key)
            if result is not None:
                app_logger.debug(f"Cache hit for stock data: {func.__name__}")
                return result

            # Execute function and cache result
            app_logger.debug(f"Cache miss for stock data: {func.__name__}")
            result = func(*args, **kwargs)
            cache.set(cache_key, result, timeout=timeout)

            return result

        return wrapper
    return decorator

def invalidate_stock_cache(stock_id: Optional[str] = None):
    """
    Invalidate stock-related cache entries.

    Args:
        stock_id: Specific stock ID to invalidate, or None for all
    """
    try:
        if stock_id:
            # Invalidate specific stock cache
            keys_to_delete = [
                f"stock_data:get_stock_detail:{stock_id}",
                f"stock_data:get_stock_list:*",  # List might include this stock
                f"ai_response:taiwan_recommendation:{stock_id}",
                f"ai_response:taiwan_prediction:{stock_id}"
            ]
        else:
            # Invalidate all stock cache
            keys_to_delete = ["stock_data:*", "ai_response:*"]

        for key_pattern in keys_to_delete:
            if "*" in key_pattern:
                # For wildcard patterns, we'd need Redis SCAN
                # For now, just clear the entire cache
                cache.clear()
                ai_cache.clear()
                break
            else:
                cache.delete(key_pattern)

        app_logger.info(f"Cache invalidated for stock: {stock_id or 'all'}")

    except Exception as e:
        app_logger.warning(f"Failed to invalidate cache: {e}")

class CacheStats:
    """Cache statistics tracking."""

    def __init__(self):
        self.hits = 0
        self.misses = 0
        self.total_requests = 0

    def record_hit(self):
        """Record a cache hit."""
        self.hits += 1
        self.total_requests += 1

    def record_miss(self):
        """Record a cache miss."""
        self.misses += 1
        self.total_requests += 1

    def get_hit_rate(self) -> float:
        """Get cache hit rate as percentage."""
        if self.total_requests == 0:
            return 0.0
        return (self.hits / self.total_requests) * 100

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'hits': self.hits,
            'misses': self.misses,
            'total_requests': self.total_requests,
            'hit_rate_percent': self.get_hit_rate()
        }

    def reset(self):
        """Reset statistics."""
        self.hits = 0
        self.misses = 0
        self.total_requests = 0

# Global cache stats instance
cache_stats = CacheStats()

def init_cache(app):
    """Initialize cache with Flask app."""
    cache_config = config.get_cache_config()
    cache.init_app(app, config=cache_config)
    app_logger.info(f"Cache initialized with type: {cache_config['CACHE_TYPE']}")

def cleanup_cache_task():
    """Periodic task to cleanup expired cache entries."""
    try:
        ai_cache.cleanup_expired()
        app_logger.info("Cache cleanup completed")
    except Exception as e:
        app_logger.error(f"Cache cleanup failed: {e}")