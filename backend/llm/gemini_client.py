"""
Gemini API Client with Datadog observability instrumentation.
Handles all LLM interactions with comprehensive telemetry.
"""

import time
import logging
import asyncio
from typing import Optional, Dict, Any
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

import google.generativeai as genai
from ddtrace import tracer
from datadog import statsd

from backend.config import config

logger = logging.getLogger(__name__)

# Thread pool for async wrapper
_executor = ThreadPoolExecutor(max_workers=10)


@dataclass
class LLMResponse:
    """Structured response from LLM."""
    content: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    latency_ms: float
    model: str
    success: bool
    error: Optional[str] = None
    timed_out: bool = False


class GeminiClient:
    """
    Gemini API client with full Datadog instrumentation.
    Tracks latency, tokens, errors, and costs.
    Thread-safe with configurable timeouts.
    """
    
    # Cost per 1K tokens (approximate)
    INPUT_COST_PER_1K = 0.00025
    OUTPUT_COST_PER_1K = 0.0005
    
    def __init__(self, model_name: str = "gemini-2.5-flash"):
        """Initialize Gemini client with API key."""
        if not config.GEMINI_API_KEY:
            logger.warning("Gemini client initialized without API key - calls will fail")
        else:
            genai.configure(api_key=config.GEMINI_API_KEY)
        
        self.model_name = model_name
        self.model = genai.GenerativeModel(model_name) if config.GEMINI_API_KEY else None
        self.timeout = config.LLM_REQUEST_TIMEOUT
        logger.info(f"Gemini client initialized with model: {model_name}, timeout: {self.timeout}s")
    
    @tracer.wrap(service="gemini-api", resource="generate")
    def generate(self, prompt: str, timeout: Optional[int] = None, **kwargs) -> LLMResponse:
        """
        Generate response from Gemini with full telemetry.
        
        Args:
            prompt: User input prompt
            timeout: Request timeout in seconds (uses config default if not specified)
            **kwargs: Additional generation parameters
            
        Returns:
            LLMResponse with content and metrics
        """
        if not self.model:
            return LLMResponse(
                content="",
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                latency_ms=0,
                model=self.model_name,
                success=False,
                error="Gemini API key not configured"
            )
        
        start_time = time.time()
        span = tracer.current_span()
        effective_timeout = timeout or self.timeout
        
        # Add prompt info to span
        if span:
            span.set_tag("llm.prompt_length", len(prompt))
            span.set_tag("llm.model", self.model_name)
            span.set_tag("llm.timeout", effective_timeout)
        
        try:
            # Call Gemini API with timeout
            response = self._call_with_timeout(prompt, effective_timeout, **kwargs)
            latency_ms = (time.time() - start_time) * 1000
            
            # Extract token counts
            usage = response.usage_metadata
            input_tokens = usage.prompt_token_count
            output_tokens = usage.candidates_token_count
            total_tokens = usage.total_token_count
            
            # Send metrics to Datadog
            self._send_metrics(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                latency_ms=latency_ms,
                success=True
            )
            
            # Add metrics to span
            if span:
                span.set_tag("llm.input_tokens", input_tokens)
                span.set_tag("llm.output_tokens", output_tokens)
                span.set_tag("llm.latency_ms", latency_ms)
            
            logger.info(
                "LLM request successful",
                extra={
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "latency_ms": latency_ms
                }
            )
            
            return LLMResponse(
                content=response.text,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                model=self.model_name,
                success=True
            )
        
        except FuturesTimeoutError:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = f"Request timed out after {effective_timeout} seconds"
            
            self._send_metrics(
                input_tokens=0,
                output_tokens=0,
                latency_ms=latency_ms,
                success=False,
                error_type="TimeoutError"
            )
            
            logger.error(f"LLM request timed out: {error_msg}")
            
            if span:
                span.set_tag("error", True)
                span.set_tag("error.type", "timeout")
                span.set_tag("error.message", error_msg)
            
            return LLMResponse(
                content="",
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                model=self.model_name,
                success=False,
                error=error_msg,
                timed_out=True
            )
            
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            error_msg = str(e)
            error_type = type(e).__name__
            
            # Send error metrics
            self._send_metrics(
                input_tokens=0,
                output_tokens=0,
                latency_ms=latency_ms,
                success=False,
                error_type=error_type
            )
            
            # Log error
            logger.error(f"LLM request failed ({error_type}): {error_msg}")
            
            if span:
                span.set_tag("error", True)
                span.set_tag("error.type", error_type)
                span.set_tag("error.message", error_msg)
            
            return LLMResponse(
                content="",
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                model=self.model_name,
                success=False,
                error=error_msg
            )
    
    def _call_with_timeout(self, prompt: str, timeout: int, **kwargs):
        """Call Gemini API with timeout using thread pool."""
        future = _executor.submit(self.model.generate_content, prompt, **kwargs)
        return future.result(timeout=timeout)
    
    async def generate_async(self, prompt: str, timeout: Optional[int] = None, **kwargs) -> LLMResponse:
        """
        Async wrapper for generate method.
        Useful for non-blocking calls in async frameworks.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            _executor,
            lambda: self.generate(prompt, timeout=timeout, **kwargs)
        )
    
    def _send_metrics(
        self,
        input_tokens: int,
        output_tokens: int,
        latency_ms: float,
        success: bool,
        error_type: Optional[str] = None
    ):
        """Send custom metrics to Datadog."""
        tags = [
            f"model:{self.model_name}",
            f"env:{config.DD_ENV}",
            f"service:{config.DD_SERVICE}"
        ]
        
        # Token metrics
        statsd.gauge("llm.tokens.input", input_tokens, tags=tags)
        statsd.gauge("llm.tokens.output", output_tokens, tags=tags)
        statsd.gauge("llm.tokens.total", input_tokens + output_tokens, tags=tags)
        
        # Latency metric
        statsd.histogram("llm.latency", latency_ms, tags=tags)
        
        # Cost estimation
        cost = (input_tokens / 1000 * self.INPUT_COST_PER_1K + 
                output_tokens / 1000 * self.OUTPUT_COST_PER_1K)
        statsd.gauge("llm.cost.request", cost, tags=tags)
        
        # Success/Error tracking
        if success:
            statsd.increment("llm.requests.success", tags=tags)
        else:
            error_tags = tags + [f"error_type:{error_type}"]
            statsd.increment("llm.requests.error", tags=error_tags)
    
    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Estimate cost for given token counts."""
        return (input_tokens / 1000 * self.INPUT_COST_PER_1K + 
                output_tokens / 1000 * self.OUTPUT_COST_PER_1K)
