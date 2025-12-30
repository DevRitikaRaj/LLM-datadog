"""
Cost Tracker for monitoring LLM token usage and costs.
Provides budget management and usage alerts with thread-safe operations.
"""

import logging
import threading
from datetime import datetime, date
from typing import Dict, Optional
from dataclasses import dataclass, field

from datadog import statsd

from backend.config import config

logger = logging.getLogger(__name__)


@dataclass
class UsageStats:
    """Daily usage statistics."""
    date: str
    total_requests: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost: float = 0.0
    errors: int = 0


@dataclass
class CostTrackerState:
    """Persistent state for cost tracking."""
    daily_stats: Dict[str, UsageStats] = field(default_factory=dict)
    monthly_cost: float = 0.0


class CostTracker:
    """
    Track token usage, costs, and enforce budgets.
    Thread-safe implementation for concurrent request handling.
    Sends metrics to Datadog for monitoring and alerting.
    """
    
    # Cost per 1K tokens for Gemini Flash
    INPUT_COST_PER_1K = 0.00025
    OUTPUT_COST_PER_1K = 0.0005
    
    # Maximum days to keep in memory
    MAX_HISTORY_DAYS = 7
    
    def __init__(self):
        self.state = CostTrackerState()
        self.daily_limit = config.DAILY_TOKEN_LIMIT
        self._lock = threading.Lock()  # Thread safety
    
    def _get_today(self) -> str:
        """Get today's date as string."""
        return date.today().isoformat()
    
    def _get_daily_stats(self) -> UsageStats:
        """Get or create today's usage stats. Must be called with lock held."""
        today = self._get_today()
        if today not in self.state.daily_stats:
            self.state.daily_stats[today] = UsageStats(date=today)
            self._cleanup_old_stats()
        return self.state.daily_stats[today]
    
    def _cleanup_old_stats(self):
        """Remove stats older than MAX_HISTORY_DAYS. Must be called with lock held."""
        if len(self.state.daily_stats) > self.MAX_HISTORY_DAYS:
            # Sort dates and keep only the most recent
            sorted_dates = sorted(self.state.daily_stats.keys(), reverse=True)
            for old_date in sorted_dates[self.MAX_HISTORY_DAYS:]:
                del self.state.daily_stats[old_date]
                logger.debug(f"Cleaned up old stats for {old_date}")
    
    def record_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        success: bool = True
    ) -> Dict:
        """
        Record token usage and calculate costs. Thread-safe.
        
        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            success: Whether the request was successful
            
        Returns:
            Dict with usage summary and budget status
        """
        with self._lock:
            stats = self._get_daily_stats()
            
            # Update stats atomically
            stats.total_requests += 1
            stats.total_input_tokens += input_tokens
            stats.total_output_tokens += output_tokens
            
            if not success:
                stats.errors += 1
            
            # Calculate cost
            request_cost = self._calculate_cost(input_tokens, output_tokens)
            stats.total_cost += request_cost
            
            total_tokens = stats.total_input_tokens + stats.total_output_tokens
            budget_used_pct = (total_tokens / self.daily_limit) * 100 if self.daily_limit > 0 else 0
            
            # Capture values while holding lock
            result = {
                "request_tokens": input_tokens + output_tokens,
                "request_cost": round(request_cost, 6),
                "daily_tokens": total_tokens,
                "daily_cost": round(stats.total_cost, 4),
                "budget_used_pct": round(budget_used_pct, 2),
                "requests_today": stats.total_requests
            }
        
        # Send metrics outside lock (network I/O)
        self._send_metrics(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            request_cost=request_cost,
            total_daily_cost=result["daily_cost"],
            budget_used_pct=result["budget_used_pct"]
        )
        
        # Check budget thresholds
        self._check_budget_alerts(result["budget_used_pct"], result["daily_tokens"])
        
        return result
    
    def get_usage_summary(self) -> Dict:
        """Get current usage summary. Thread-safe."""
        with self._lock:
            stats = self._get_daily_stats()
            total_tokens = stats.total_input_tokens + stats.total_output_tokens
            
            return {
                "date": stats.date,
                "total_requests": stats.total_requests,
                "total_tokens": total_tokens,
                "input_tokens": stats.total_input_tokens,
                "output_tokens": stats.total_output_tokens,
                "total_cost": round(stats.total_cost, 4),
                "daily_limit": self.daily_limit,
                "remaining_tokens": max(0, self.daily_limit - total_tokens),
                "budget_used_pct": round((total_tokens / self.daily_limit) * 100, 2) if self.daily_limit > 0 else 0,
                "errors": stats.errors
            }
    
    def check_budget_available(self, estimated_tokens: int = 1000) -> bool:
        """Check if budget is available for a request. Thread-safe."""
        with self._lock:
            stats = self._get_daily_stats()
            current = stats.total_input_tokens + stats.total_output_tokens
            return (current + estimated_tokens) <= self.daily_limit
    
    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost for given tokens."""
        return (input_tokens / 1000 * self.INPUT_COST_PER_1K +
                output_tokens / 1000 * self.OUTPUT_COST_PER_1K)
    
    def _send_metrics(
        self,
        input_tokens: int,
        output_tokens: int,
        request_cost: float,
        total_daily_cost: float,
        budget_used_pct: float
    ):
        """Send cost metrics to Datadog."""
        tags = [f"env:{config.DD_ENV}", f"service:{config.DD_SERVICE}"]
        
        statsd.gauge("cost.tokens.input", input_tokens, tags=tags)
        statsd.gauge("cost.tokens.output", output_tokens, tags=tags)
        statsd.gauge("cost.request", request_cost, tags=tags)
        statsd.gauge("cost.daily.total", total_daily_cost, tags=tags)
        statsd.gauge("cost.budget.used_pct", budget_used_pct, tags=tags)
    
    def _check_budget_alerts(self, budget_used_pct: float, total_tokens: int):
        """Check and send budget alerts."""
        tags = [f"env:{config.DD_ENV}", f"service:{config.DD_SERVICE}"]
        
        if budget_used_pct >= 100:
            statsd.increment("cost.budget.exceeded", tags=tags)
            logger.critical(
                f"Daily token budget EXCEEDED: {total_tokens}/{self.daily_limit}"
            )
        elif budget_used_pct >= 80:
            statsd.increment("cost.budget.warning", tags=tags)
            logger.warning(
                f"Token budget at {budget_used_pct:.1f}%: {total_tokens}/{self.daily_limit}"
            )


# Global cost tracker instance
cost_tracker = CostTracker()
