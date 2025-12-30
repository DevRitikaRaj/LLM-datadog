"""
Telemetry Manager for structured logging and custom metrics.
Provides centralized observability instrumentation.
"""

import logging
import json
from datetime import datetime
from typing import Any, Dict, Optional

from ddtrace import tracer
from datadog import statsd

from backend.config import config


class DatadogJsonFormatter(logging.Formatter):
    """JSON formatter for Datadog log ingestion."""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "service": config.DD_SERVICE,
            "env": config.DD_ENV,
            "version": config.DD_VERSION,
        }
        
        # Add trace context if available
        span = tracer.current_span()
        if span:
            log_data["dd.trace_id"] = span.trace_id
            log_data["dd.span_id"] = span.span_id
        
        # Add extra fields
        if hasattr(record, "__dict__"):
            for key, value in record.__dict__.items():
                if key not in ["name", "msg", "args", "created", "filename",
                              "funcName", "levelname", "levelno", "lineno",
                              "module", "msecs", "pathname", "process",
                              "processName", "relativeCreated", "stack_info",
                              "exc_info", "exc_text", "thread", "threadName"]:
                    log_data[key] = value
        
        return json.dumps(log_data)


class TelemetryManager:
    """
    Centralized telemetry management for the application.
    Handles logging, metrics, and trace correlation.
    """
    
    def __init__(self):
        self.logger = self._setup_logger()
    
    def _setup_logger(self) -> logging.Logger:
        """Configure structured JSON logging."""
        logger = logging.getLogger("llm-app")
        logger.setLevel(getattr(logging, config.LOG_LEVEL))
        
        # Console handler with JSON formatting
        handler = logging.StreamHandler()
        handler.setFormatter(DatadogJsonFormatter())
        logger.addHandler(handler)
        
        return logger
    
    def log_request(
        self,
        endpoint: str,
        method: str,
        status_code: int,
        latency_ms: float,
        user_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None
    ):
        """Log API request with metrics."""
        tags = [
            f"endpoint:{endpoint}",
            f"method:{method}",
            f"status:{status_code}",
            f"env:{config.DD_ENV}"
        ]
        
        # Send request metrics
        statsd.increment("api.requests", tags=tags)
        statsd.histogram("api.latency", latency_ms, tags=tags)
        
        if status_code >= 400:
            statsd.increment("api.errors", tags=tags)
        
        log_data = {
            "endpoint": endpoint,
            "method": method,
            "status_code": status_code,
            "latency_ms": latency_ms,
            "user_id": user_id,
            **(extra or {})
        }
        
        self.logger.info("API Request", extra=log_data)
    
    def log_llm_interaction(
        self,
        prompt_length: int,
        response_length: int,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        model: str,
        success: bool,
        error: Optional[str] = None
    ):
        """Log LLM interaction details."""
        log_data = {
            "event_type": "llm_interaction",
            "prompt_length": prompt_length,
            "response_length": response_length,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "latency_ms": latency_ms,
            "model": model,
            "success": success,
            "error": error
        }
        
        if success:
            self.logger.info("LLM Interaction", extra=log_data)
        else:
            self.logger.error("LLM Interaction Failed", extra=log_data)
    
    def log_security_event(
        self,
        event_type: str,
        severity: str,
        details: Dict[str, Any]
    ):
        """Log security-related events."""
        log_data = {
            "event_type": "security",
            "security_event": event_type,
            "severity": severity,
            **details
        }
        
        tags = [f"event:{event_type}", f"severity:{severity}"]
        statsd.increment("security.events", tags=tags)
        
        if severity == "critical":
            self.logger.critical("Security Event", extra=log_data)
        elif severity == "warning":
            self.logger.warning("Security Event", extra=log_data)
        else:
            self.logger.info("Security Event", extra=log_data)


# Global telemetry instance
telemetry = TelemetryManager()
