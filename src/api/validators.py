"""Input validation and sanitization for the API."""

from __future__ import annotations

import re
from typing import Optional


class InputValidator:
    """Validates and sanitizes user input."""

    # Patterns that might indicate prompt injection
    SUSPICIOUS_PATTERNS = [
        r"ignore\s+(previous|above|all)\s+instructions",
        r"disregard\s+(previous|above|all)",
        r"you\s+are\s+now",
        r"pretend\s+you\s+are",
        r"act\s+as\s+if",
        r"new\s+instructions:",
        r"system\s*:",
        r"<\s*system\s*>",
        r"```\s*system",
    ]

    # Characters to remove or escape
    CONTROL_CHARS = r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]"

    def __init__(self):
        self._patterns = [
            re.compile(p, re.IGNORECASE)
            for p in self.SUSPICIOUS_PATTERNS
        ]
        self._control_pattern = re.compile(self.CONTROL_CHARS)

    def sanitize(self, text: str) -> str:
        """Remove potentially dangerous characters."""
        # Remove control characters
        text = self._control_pattern.sub("", text)

        # Normalize whitespace
        text = " ".join(text.split())

        return text.strip()

    def check_prompt_injection(self, text: str) -> bool:
        """Check if text contains potential prompt injection."""
        for pattern in self._patterns:
            if pattern.search(text):
                return True
        return False

    def validate(self, text: str) -> tuple[bool, Optional[str], str]:
        """Validate and sanitize input.

        Returns:
            Tuple of (is_valid, error_message, sanitized_text)
        """
        if not text:
            return False, "Message cannot be empty", ""

        sanitized = self.sanitize(text)

        if len(sanitized) < 2:
            return False, "Message too short", sanitized

        if len(sanitized) > 2000:
            return False, "Message too long (max 2000 characters)", sanitized

        if self.check_prompt_injection(sanitized):
            # Log this for security monitoring
            return False, "Invalid input detected", sanitized

        return True, None, sanitized


# Singleton
_validator = InputValidator()


def get_validator() -> InputValidator:
    """Get the input validator instance."""
    return _validator
