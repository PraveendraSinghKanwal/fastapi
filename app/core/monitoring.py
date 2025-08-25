import prometheus_client
from prometheus_client import Counter, Histogram, Gauge, Summary
import structlog

logger = structlog.get_logger()

# Global metrics
DOCUMENT_PROCESSING_TIME = Histogram(
    "document_processing_duration_seconds",
    "Time spent processing documents",
    ["document_type", "operation"]
)

DOCUMENT_PROCESSING_SUCCESS = Counter(
    "document_processing_success_total",
    "Total successful document processing operations",
    ["document_type", "operation"]
)

DOCUMENT_PROCESSING_FAILURES = Counter(
    "document_processing_failures_total",
    "Total failed document processing operations",
    ["document_type", "operation", "error_type"]
)

AI_REQUESTS_TOTAL = Counter(
    "ai_requests_total",
    "Total AI/LLM requests",
    ["model", "operation_type", "status"]
)

AI_RESPONSE_TIME = Histogram(
    "ai_response_time_seconds",
    "Time spent waiting for AI responses",
    ["model", "operation_type"]
)

AI_TOKENS_USED = Counter(
    "ai_tokens_used_total",
    "Total tokens used in AI operations",
    ["model", "operation_type", "token_type"]
)

FILE_UPLOAD_SIZE = Histogram(
    "file_upload_size_bytes",
    "Size of uploaded files",
    ["file_type"]
)

ACTIVE_USERS = Gauge(
    "active_users_total",
    "Total number of active users"
)

DATABASE_CONNECTIONS = Gauge(
    "database_connections_active",
    "Number of active database connections"
)

def setup_monitoring():
    """Setup monitoring and metrics collection"""
    try:
        # Start Prometheus HTTP server
        prometheus_client.start_http_server(8001)
        logger.info("Prometheus metrics server started on port 8001")
        
        # Register custom metrics
        prometheus_client.REGISTRY.register(DOCUMENT_PROCESSING_TIME)
        prometheus_client.REGISTRY.register(DOCUMENT_PROCESSING_SUCCESS)
        prometheus_client.REGISTRY.register(DOCUMENT_PROCESSING_FAILURES)
        prometheus_client.REGISTRY.register(AI_REQUESTS_TOTAL)
        prometheus_client.REGISTRY.register(AI_RESPONSE_TIME)
        prometheus_client.REGISTRY.register(AI_TOKENS_USED)
        prometheus_client.REGISTRY.register(FILE_UPLOAD_SIZE)
        prometheus_client.REGISTRY.register(ACTIVE_USERS)
        prometheus_client.REGISTRY.register(DATABASE_CONNECTIONS)
        
        logger.info("Monitoring setup completed successfully")
        
    except Exception as e:
        logger.error("Failed to setup monitoring", error=str(e))

def record_document_processing(document_type: str, operation: str, duration: float, success: bool, error_type: str = None):
    """Record document processing metrics"""
    try:
        DOCUMENT_PROCESSING_TIME.labels(
            document_type=document_type,
            operation=operation
        ).observe(duration)
        
        if success:
            DOCUMENT_PROCESSING_SUCCESS.labels(
                document_type=document_type,
                operation=operation
            ).inc()
        else:
            DOCUMENT_PROCESSING_FAILURES.labels(
                document_type=document_type,
                operation=operation,
                error_type=error_type or "unknown"
            ).inc()
            
    except Exception as e:
        logger.error("Failed to record document processing metrics", error=str(e))

def record_ai_request(model: str, operation_type: str, duration: float, success: bool, tokens_input: int = 0, tokens_output: int = 0):
    """Record AI request metrics"""
    try:
        status = "success" if success else "failure"
        
        AI_REQUESTS_TOTAL.labels(
            model=model,
            operation_type=operation_type,
            status=status
        ).inc()
        
        if success:
            AI_RESPONSE_TIME.labels(
                model=model,
                operation_type=operation_type
            ).observe(duration)
            
            if tokens_input > 0:
                AI_TOKENS_USED.labels(
                    model=model,
                    operation_type=operation_type,
                    token_type="input"
                ).inc(tokens_input)
                
            if tokens_output > 0:
                AI_TOKENS_USED.labels(
                    model=model,
                    operation_type=operation_type,
                    token_type="output"
                ).inc(tokens_output)
                
    except Exception as e:
        logger.error("Failed to record AI request metrics", error=str(e))

def record_file_upload(file_type: str, size_bytes: int):
    """Record file upload metrics"""
    try:
        FILE_UPLOAD_SIZE.labels(
            file_type=file_type
        ).observe(size_bytes)
        
    except Exception as e:
        logger.error("Failed to record file upload metrics", error=str(e))

def update_active_users(count: int):
    """Update active users metric"""
    try:
        ACTIVE_USERS.set(count)
    except Exception as e:
        logger.error("Failed to update active users metric", error=str(e))

def update_database_connections(count: int):
    """Update database connections metric"""
    try:
        DATABASE_CONNECTIONS.set(count)
    except Exception as e:
        logger.error("Failed to update database connections metric", error=str(e))

def get_metrics_summary():
    """Get a summary of current metrics"""
    try:
        return {
            "document_processing": {
                "total_success": DOCUMENT_PROCESSING_SUCCESS._value.sum(),
                "total_failures": DOCUMENT_PROCESSING_FAILURES._value.sum()
            },
            "ai_requests": {
                "total_requests": AI_REQUESTS_TOTAL._value.sum(),
                "total_tokens": AI_TOKENS_USED._value.sum()
            },
            "system": {
                "active_users": ACTIVE_USERS._value.sum(),
                "database_connections": DATABASE_CONNECTIONS._value.sum()
            }
        }
    except Exception as e:
        logger.error("Failed to get metrics summary", error=str(e))
        return {}
