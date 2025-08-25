import sys
import structlog
from typing import Any, Dict
import logging

def setup_logging(
    log_level: str = "INFO",
    log_format: str = "json",
    include_timestamp: bool = True
) -> None:
    """Setup structured logging configuration"""
    
    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper())
    )
    
    # Configure structlog
    processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
    ]
    
    if include_timestamp:
        processors.append(structlog.processors.TimeStamper(fmt="iso"))
    
    processors.extend([
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ])
    
    if log_format == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())
    
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

def get_logger(name: str = None) -> structlog.BoundLogger:
    """Get a structured logger instance"""
    return structlog.get_logger(name)

def log_request_info(logger: structlog.BoundLogger, **kwargs) -> None:
    """Log request information in a structured way"""
    logger.info("Request processed", **kwargs)

def log_error(logger: structlog.BoundLogger, error: Exception, **kwargs) -> None:
    """Log error information in a structured way"""
    logger.error(
        "Error occurred",
        error_type=type(error).__name__,
        error_message=str(error),
        **kwargs
    )

def log_performance(logger: structlog.BoundLogger, operation: str, duration: float, **kwargs) -> None:
    """Log performance metrics in a structured way"""
    logger.info(
        "Performance metric",
        operation=operation,
        duration_ms=round(duration * 1000, 2),
        **kwargs
    )
