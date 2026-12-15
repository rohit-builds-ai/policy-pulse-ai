"""Outbound JSON POST with a timeout and bounded, jittered retries."""
from __future__ import annotations

import random
import time
from typing import Any

import httpx

from policy_ai.core.logging import get_logger

logger = get_logger("policy_ai.http")

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
MAX_BACKOFF_S = 8.0
# A free plan's per-minute limit says when to come back (Retry-After). Waiting a
# few seconds beats giving up; a longer wait would leave the person staring at a spinner.
MAX_RETRY_AFTER_S = 10.0
MAX_TOTAL_WAIT_S = 15.0


def _retry_after(response: httpx.Response | None) -> float | None:
    """Seconds the server asked us to wait, when it said so in a usable form."""
    if response is None:
        return None
    value = response.headers.get("retry-after", "").strip()
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if 0 <= seconds <= MAX_RETRY_AFTER_S else None


def post_json(
    url: str, payload: dict[str, Any], *, api_key: str, timeout_s: float, max_retries: int = 2, base_delay_s: float = 0.5
) -> dict[str, Any]:
    """POST and return the JSON body.

    Transport errors and retryable statuses are retried up to ``max_retries``
    times with exponential backoff and full jitter. Other 4xx (bad key, bad
    request) fail immediately: repeating them cannot help.
    """
    waited = 0.0
    with httpx.Client(timeout=timeout_s) as client:
        for attempt in range(max_retries + 1):
            try:
                response = client.post(url, json=payload, headers={"Authorization": f"Bearer {api_key}"})
                response.raise_for_status()
                return response.json()
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
                if attempt >= max_retries or (status is not None and status not in RETRYABLE_STATUS):
                    raise
                asked = _retry_after(exc.response) if isinstance(exc, httpx.HTTPStatusError) else None
                if asked is not None:
                    delay = asked + random.uniform(0, 0.5)
                else:
                    delay = random.uniform(0, min(MAX_BACKOFF_S, base_delay_s * 2**attempt))
                if waited + delay > MAX_TOTAL_WAIT_S:
                    raise
                waited += delay
                logger.info("provider_retry", extra={"attempt": attempt + 1, "status": status, "error": type(exc).__name__})
                time.sleep(delay)
    raise AssertionError("unreachable")
