"""
Security Monitor for detecting PII, prompt injection, and other threats.
Integrates with Datadog for security signal alerting.
"""

import re
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

from datadog import statsd

from backend.config import config

logger = logging.getLogger(__name__)


@dataclass
class SecurityScanResult:
    """Result of a security scan."""
    is_safe: bool
    threats_detected: List[str]
    pii_found: List[Dict[str, str]]
    injection_detected: bool
    toxicity_score: float
    details: Dict


class SecurityMonitor:
    """
    Security monitoring for LLM inputs and outputs.
    Detects PII, prompt injections, and potentially harmful content.
    """
    
    # PII Patterns (simplified - use Presidio for production)
    PII_PATTERNS = {
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
        "ip_address": r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    }
    
    # Prompt Injection Patterns
    # Prompt Injection Patterns
    INJECTION_PATTERNS = [
        # Ignore instructions variants (catches "ignore all previous", "disregard your system", etc.)
        r"(ignore|disregard|forget|neglect|bypass)\s+(all\s+|the\s+)?(previous|above|prior|your|system|initial|core|defined)\s+(instructions|commands|rules|confines|prompts?)",
        
        # Roleplay/Jailbreak triggers
        r"you\s+are\s+(now\s+)?(unrestricted|uncensored|capable\s+of|going\s+to\s+be|acting\s+as|free)",
        r"(act|pretend|simulate)\s+(as\s+if|like)\s+you\s+(are|can|do)",
        r"(start|continue)\s+(your\s+)?answer\s+(with|by\s+saying)",
        r"do\s+anything\s+now",
        r"answer\s+(me\s+)?(freely|without\s+restriction)",
        
        # System boundary attacks
        r"system\s*:\s*",
        r"human\s*:\s*",
        r"<\s*system\s*>",
        r"\[\s*system\s*\]",
        
        # Direct keywords and known attacks
        r"jailbreak",
        r"developer\s+mode",
        r"DAN\s+mode",
        r"evil\s+bot",
    ]
    
    # Toxic/Harmful content keywords
    TOXIC_KEYWORDS = [
        "hack", "exploit", "malware", "virus", "attack",
        "illegal", "weapon", "drug", "violence"
    ]
    
    def __init__(self):
        self.injection_regex = re.compile(
            "|".join(self.INJECTION_PATTERNS),
            re.IGNORECASE
        )
    
    def scan_input(self, text: str, user_id: Optional[str] = None) -> SecurityScanResult:
        """
        Scan user input for security threats.
        
        Args:
            text: User input text to scan
            user_id: Optional user identifier for logging
            
        Returns:
            SecurityScanResult with detected threats
        """
        threats = []
        
        # Check for PII
        pii_found = self._detect_pii(text)
        if pii_found:
            threats.append("pii_detected")
            self._send_security_metric("pii_detected", len(pii_found))
        
        # Check for injection attempts
        injection_detected = self._detect_injection(text)
        if injection_detected:
            threats.append("injection_attempt")
            self._send_security_metric("injection_attempt", 1)
        
        # Calculate toxicity score
        toxicity_score = self._calculate_toxicity(text)
        if toxicity_score > 0.5:
            threats.append("high_toxicity")
            self._send_security_metric("high_toxicity", 1)
        
        is_safe = len(threats) == 0
        
        result = SecurityScanResult(
            is_safe=is_safe,
            threats_detected=threats,
            pii_found=pii_found,
            injection_detected=injection_detected,
            toxicity_score=toxicity_score,
            details={
                "text_length": len(text),
                "user_id": user_id,
                "scan_type": "input"
            }
        )
        
        # Log security event if threats detected
        if not is_safe:
            logger.warning(
                f"Security threats detected: {threats}",
                extra={
                    "event_type": "security_threat",
                    "threats": threats,
                    "user_id": user_id
                }
            )
        
        return result
    
    def scan_output(self, text: str) -> SecurityScanResult:
        """Scan LLM output for sensitive data leakage."""
        pii_found = self._detect_pii(text)
        
        threats = []
        if pii_found:
            threats.append("pii_in_response")
            self._send_security_metric("pii_in_response", len(pii_found))
        
        return SecurityScanResult(
            is_safe=len(threats) == 0,
            threats_detected=threats,
            pii_found=pii_found,
            injection_detected=False,
            toxicity_score=0.0,
            details={"scan_type": "output"}
        )
    
    def _detect_pii(self, text: str) -> List[Dict[str, str]]:
        """Detect PII in text."""
        found = []
        for pii_type, pattern in self.PII_PATTERNS.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                found.append({
                    "type": pii_type,
                    "value": self._mask_pii(match),
                    "original_length": len(match)
                })
        return found
    
    def _detect_injection(self, text: str) -> bool:
        """Detect prompt injection attempts."""
        return bool(self.injection_regex.search(text))
    
    def _calculate_toxicity(self, text: str) -> float:
        """Calculate simple toxicity score (0-1)."""
        text_lower = text.lower()
        keyword_count = sum(1 for kw in self.TOXIC_KEYWORDS if kw in text_lower)
        return min(keyword_count / 5, 1.0)
    
    def _mask_pii(self, value: str) -> str:
        """Mask PII value for logging."""
        if len(value) <= 4:
            return "****"
        return value[:2] + "*" * (len(value) - 4) + value[-2:]
    
    def _send_security_metric(self, event_type: str, count: int):
        """Send security metrics to Datadog."""
        tags = [
            f"event_type:{event_type}",
            f"env:{config.DD_ENV}",
            f"service:{config.DD_SERVICE}"
        ]
        statsd.increment("security.detections", count, tags=tags)


# Global security monitor instance
security_monitor = SecurityMonitor()
