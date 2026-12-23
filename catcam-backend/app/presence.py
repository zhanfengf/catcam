"""Short-lived, anonymous browser presence for the private admin counter."""

import time
from uuid import UUID

WINDOW_SECONDS = 45
MAX_BROWSERS = 5000
_seen: dict[str, float] = {}


def _prune(at: float) -> None:
    for browser_id, last_seen in list(_seen.items()):
        if at - last_seen >= WINDOW_SECONDS:
            del _seen[browser_id]


def touch(raw_id: str) -> None:
    """Record a visible site's status poll; ignore malformed headers."""
    if not raw_id or len(raw_id) > 36:
        return
    try:
        browser_id = str(UUID(raw_id))
    except ValueError:
        return
    at = time.monotonic()
    _prune(at)
    if browser_id not in _seen and len(_seen) >= MAX_BROWSERS:
        del _seen[min(_seen, key=_seen.get)]
    _seen[browser_id] = at


def count() -> int:
    _prune(time.monotonic())
    return len(_seen)
