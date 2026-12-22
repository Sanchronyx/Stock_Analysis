"""
Centralized logging configuration for the stock analysis application.
"""

import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
    """
    Set up a logger with file and console handlers.

    Args:
        name: Logger name
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    # Set logging level
    log_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(log_level)

    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # File handler with rotation
    log_file = log_dir / f"{name}.log"
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(log_level)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)

    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

def log_function_call(logger: logging.Logger):
    """
    Decorator to log function calls with parameters and execution time.
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = datetime.now()
            func_name = func.__name__

            # Log function entry
            logger.debug(f"Entering {func_name} with args={args}, kwargs={kwargs}")

            try:
                result = func(*args, **kwargs)
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.debug(f"Exiting {func_name} successfully in {execution_time:.3f}s")
                return result
            except Exception as e:
                execution_time = (datetime.now() - start_time).total_seconds()
                logger.error(f"Error in {func_name} after {execution_time:.3f}s: {str(e)}")
                raise

        return wrapper
    return decorator

def log_api_request(logger: logging.Logger):
    """
    Decorator to log API requests and responses.
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            import flask

            if flask.has_request_context():
                request = flask.request
                logger.info(f"API Request: {request.method} {request.path} from {request.remote_addr}")

                if request.json:
                    logger.debug(f"Request body: {request.json}")

            try:
                response = func(*args, **kwargs)
                if flask.has_request_context():
                    logger.info(f"API Response: Success for {request.method} {request.path}")
                return response
            except Exception as e:
                if flask.has_request_context():
                    logger.error(f"API Error: {request.method} {request.path} - {str(e)}")
                raise

        return wrapper
    return decorator

# Application loggers
app_logger = setup_logger("app")
ai_logger = setup_logger("ai_agent")
rag_logger = setup_logger("rag_system")
api_logger = setup_logger("api")
db_logger = setup_logger("database")