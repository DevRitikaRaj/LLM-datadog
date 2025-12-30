"""
Configuration management for the LLM Observability Application.
Loads environment variables and provides typed configuration access.
"""

import os
import logging
from typing import List
from datadog import initialize as dd_initialize
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when required configuration is missing or invalid."""
    pass


class Config:
    """Application configuration from environment variables."""
    
    # Gemini API
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    
    # Datadog
    DD_API_KEY: str = os.getenv("DD_API_KEY", "")
    DD_APP_KEY: str = os.getenv("DD_APP_KEY", "")
    DD_SITE: str = os.getenv("DD_SITE", "datadoghq.com")
    DD_SERVICE: str = os.getenv("DD_SERVICE", "llm-observability-app")
    DD_ENV: str = os.getenv("DD_ENV", "development")
    DD_VERSION: str = os.getenv("DD_VERSION", "1.0.0")
    
    # Datadog Agent (for Docker/K8s environments)
    DD_AGENT_HOST: str = os.getenv("DD_AGENT_HOST", "localhost")
    DD_TRACE_AGENT_PORT: int = int(os.getenv("DD_TRACE_AGENT_PORT", "8126"))
    
    # Application
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # CORS - comma-separated origins for production
    ALLOWED_ORIGINS: List[str] = os.getenv(
        "ALLOWED_ORIGINS", 
        "http://localhost:8000,http://127.0.0.1:8000"
    ).split(",")
    
    # Token Budget
    DAILY_TOKEN_LIMIT: int = int(os.getenv("DAILY_TOKEN_LIMIT", "100000"))
    
    # Request timeout (seconds)
    LLM_REQUEST_TIMEOUT: int = int(os.getenv("LLM_REQUEST_TIMEOUT", "30"))
    
    @classmethod
    def validate(cls, strict: bool = False) -> List[str]:
        """
        Validate required configuration.
        
        Args:
            strict: If True, raise exception on missing config.
                   If False, return list of warnings.
        
        Returns:
            List of warning messages for missing optional config.
            
        Raises:
            ConfigurationError: If strict=True and required config is missing.
        """
        errors = []
        warnings = []
        
        # Required in production
        if not cls.GEMINI_API_KEY:
            errors.append("GEMINI_API_KEY is required for LLM functionality")
        
        # Required for Datadog
        if not cls.DD_API_KEY:
            warnings.append("DD_API_KEY not set - Datadog metrics will not be sent")
        
        if not cls.DD_APP_KEY:
            warnings.append("DD_APP_KEY not set - Datadog API calls will fail")
        
        # Log warnings
        for warning in warnings:
            logger.warning(f"Configuration warning: {warning}")
        
        # Handle errors
        if errors:
            error_msg = "Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors)
            if strict:
                raise ConfigurationError(error_msg)
            else:
                logger.error(error_msg)
        
        return warnings
    
    @classmethod
    def is_production(cls) -> bool:
        """Check if running in production environment."""
        return cls.DD_ENV.lower() == "production"
    
    @classmethod
    def get_cors_origins(cls) -> List[str]:
        """Get CORS origins based on environment."""
        if cls.is_production():
            return cls.ALLOWED_ORIGINS
        return ["*"]  # Allow all in development


def init_datadog():
    """Initialize Datadog client."""
    if not Config.DD_API_KEY:
        logger.warning("Skipping Datadog initialization - DD_API_KEY not set")
        return
    
    dd_initialize(
        api_key=Config.DD_API_KEY,
        app_key=Config.DD_APP_KEY,
        host_name=Config.DD_SERVICE
    )
    logger.info("Datadog client initialized successfully")


# Create config instance
config = Config()
