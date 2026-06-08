import logging
import structlog
import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
import time

def setup_logging(log_level: str = "INFO"):
    # Configure standard logging to output nothing to the console directly
    logging.basicConfig(format="%(message)s", level=log_level.upper())

    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", key="timestamp"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        
        # We will extract user_id from request.state if authentication middleware sets it
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        start_time = time.time()
        
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            status_code = 500
            raise e
        finally:
            duration_ms = int((time.time() - start_time) * 1000)
            user_id = getattr(request.state, "user_id", None)
            
            logger = structlog.get_logger("request")
            logger.info(
                "Request completed",
                method=request.method,
                path=request.url.path,
                status_code=status_code,
                user_id=str(user_id) if user_id else None,
                duration_ms=duration_ms,
            )
            
        # Add request_id to response headers if possible
        if hasattr(response, "headers"):
            response.headers["X-Request-ID"] = request_id
            
        return response
