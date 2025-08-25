import time
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
from typing import Callable
import prometheus_client

logger = structlog.get_logger()

class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for logging HTTP requests and responses"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        # Log request
        logger.info(
            "Request started",
            method=request.method,
            url=str(request.url),
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent")
        )
        
        try:
            response = await call_next(request)
            
            # Log response
            process_time = time.time() - start_time
            logger.info(
                "Request completed",
                method=request.method,
                url=str(request.url),
                status_code=response.status_code,
                process_time_ms=round(process_time * 1000, 2)
            )
            
            return response
            
        except Exception as e:
            process_time = time.time() - start_time
            logger.error(
                "Request failed",
                method=request.method,
                url=str(request.url),
                error=str(e),
                process_time_ms=round(process_time * 1000, 2)
            )
            raise

class PrometheusMiddleware(BaseHTTPMiddleware):
    """Middleware for Prometheus metrics collection"""
    
    def __init__(self, app: ASGIApp):
        super().__init__(app)
        
        # Define metrics
        self.request_count = prometheus_client.Counter(
            "http_requests_total",
            "Total HTTP requests",
            ["method", "endpoint", "status"]
        )
        
        self.request_duration = prometheus_client.Histogram(
            "http_request_duration_seconds",
            "HTTP request duration in seconds",
            ["method", "endpoint"]
        )
        
        self.request_size = prometheus_client.Histogram(
            "http_request_size_bytes",
            "HTTP request size in bytes",
            ["method", "endpoint"]
        )
        
        self.response_size = prometheus_client.Histogram(
            "http_response_size_bytes",
            "HTTP response size in bytes",
            ["method", "endpoint"]
        )
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        # Extract endpoint from path
        endpoint = request.url.path
        
        # Record request size if available
        content_length = request.headers.get("content-length")
        if content_length:
            self.request_size.labels(
                method=request.method,
                endpoint=endpoint
            ).observe(float(content_length))
        
        try:
            response = await call_next(request)
            
            # Record metrics
            process_time = time.time() - start_time
            
            self.request_count.labels(
                method=request.method,
                endpoint=endpoint,
                status=response.status_code
            ).inc()
            
            self.request_duration.labels(
                method=request.method,
                endpoint=endpoint
            ).observe(process_time)
            
            # Record response size if available
            response_size = response.headers.get("content-length")
            if response_size:
                self.response_size.labels(
                    method=request.method,
                    endpoint=endpoint
                ).observe(float(response_size))
            
            return response
            
        except Exception as e:
            # Record failed request
            self.request_count.labels(
                method=request.method,
                endpoint=endpoint,
                status=500
            ).inc()
            
            self.request_duration.labels(
                method=request.method,
                endpoint=endpoint
            ).observe(time.time() - start_time)
            
            raise

class CORSMiddleware:
    """Custom CORS middleware for additional control"""
    
    def __init__(self, app: ASGIApp):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Add CORS headers
            async def send_with_cors(message):
                if message["type"] == "http.response.start":
                    headers = message.get("headers", [])
                    headers.extend([
                        (b"access-control-allow-origin", b"*"),
                        (b"access-control-allow-methods", b"GET, POST, PUT, DELETE, OPTIONS"),
                        (b"access-control-allow-headers", b"*"),
                    ])
                    message["headers"] = headers
                await send(message)
            
            await self.app(scope, receive, send_with_cors)
        else:
            await self.app(scope, receive, send)
