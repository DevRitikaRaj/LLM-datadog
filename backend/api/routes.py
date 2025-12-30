"""
API Routes for the LLM Observability Application.
Defines all REST endpoints with comprehensive instrumentation.
"""

import time
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.llm import GeminiClient
from backend.monitoring.security import security_monitor
from backend.monitoring.cost_tracker import cost_tracker
from backend.monitoring.telemetry import telemetry

logger = logging.getLogger(__name__)
router = APIRouter()


# Request/Response Models
class ChatRequest(BaseModel):
    """Chat request payload."""
    message: str = Field(..., min_length=1, max_length=10000)
    user_id: Optional[str] = None
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat response payload."""
    response: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost: float
    security_status: str
    request_id: str


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    service: str
    version: str


class UsageResponse(BaseModel):
    """Usage statistics response."""
    date: str
    total_requests: int
    total_tokens: int
    total_cost: float
    budget_used_pct: float
    remaining_tokens: int


# Initialize Gemini client
gemini_client = GeminiClient()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    from backend.config import config
    return HealthResponse(
        status="healthy",
        service=config.DD_SERVICE,
        version=config.DD_VERSION
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, req: Request):
    """
    Main chat endpoint with full observability.
    
    - Security scanning of input
    - LLM generation with tracing
    - Cost tracking
    - Response security scan
    """
    start_time = time.time()
    request_id = req.headers.get("X-Request-ID", str(time.time_ns()))
    
    # 1. Security scan input
    input_scan = security_monitor.scan_input(
        request.message,
        user_id=request.user_id
    )
    
    if not input_scan.is_safe:
        # Log security event
        telemetry.log_security_event(
            event_type="blocked_request",
            severity="warning",
            details={
                "threats": input_scan.threats_detected,
                "user_id": request.user_id,
                "request_id": request_id
            }
        )
        
        # Check for critical threats
        if input_scan.injection_detected:
            raise HTTPException(
                status_code=400,
                detail="Request blocked: Potential prompt injection detected"
            )
    
    # 2. Check budget
    if not cost_tracker.check_budget_available():
        raise HTTPException(
            status_code=429,
            detail="Daily token budget exceeded"
        )
    
    # 3. Generate LLM response
    llm_response = gemini_client.generate(request.message)
    
    if not llm_response.success:
        raise HTTPException(
            status_code=500,
            detail=f"LLM generation failed: {llm_response.error}"
        )
    
    # 4. Security scan output
    output_scan = security_monitor.scan_output(llm_response.content)
    
    # 5. Track costs
    usage = cost_tracker.record_usage(
        input_tokens=llm_response.input_tokens,
        output_tokens=llm_response.output_tokens,
        success=True
    )
    
    # 6. Log the interaction
    latency_ms = (time.time() - start_time) * 1000
    telemetry.log_llm_interaction(
        prompt_length=len(request.message),
        response_length=len(llm_response.content),
        input_tokens=llm_response.input_tokens,
        output_tokens=llm_response.output_tokens,
        latency_ms=latency_ms,
        model=llm_response.model,
        success=True
    )
    
    # Determine security status
    if input_scan.is_safe and output_scan.is_safe:
        security_status = "clean"
    else:
        security_status = "flagged"
    
    return ChatResponse(
        response=llm_response.content,
        input_tokens=llm_response.input_tokens,
        output_tokens=llm_response.output_tokens,
        latency_ms=round(latency_ms, 2),
        cost=usage["request_cost"],
        security_status=security_status,
        request_id=request_id
    )


@router.get("/usage", response_model=UsageResponse)
async def get_usage():
    """Get current usage statistics."""
    summary = cost_tracker.get_usage_summary()
    return UsageResponse(
        date=summary["date"],
        total_requests=summary["total_requests"],
        total_tokens=summary["total_tokens"],
        total_cost=summary["total_cost"],
        budget_used_pct=summary["budget_used_pct"],
        remaining_tokens=summary["remaining_tokens"]
    )


@router.get("/metrics")
async def get_metrics():
    """Get application metrics summary."""
    usage = cost_tracker.get_usage_summary()
    return {
        "usage": usage,
        "health": "operational",
        "llm_model": "gemini-1.5-flash"
    }
