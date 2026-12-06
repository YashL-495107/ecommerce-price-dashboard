"""Download raw files from sample 1, or read them from the bundled fallback snapshot.

Kept free of Streamlit so it can be tested directly. Caching lives in dashboard/cache.py.
"""

from __future__ import annotations

import logging
import urllib.error
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)

USER_AGENT = "price-dashboard/0.1 (+streamlit)"


class FetchError(Exception):
    """A file could not be downloaded (network error, HTTP error, timeout)."""

    def __init__(self, url: str, reason: str, status: int | None = None) -> None:
        super().__init__(f"{url}: {reason}")
        self.url = url
        self.reason = reason
        self.status = status


def build_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def fetch_live(url: str, timeout: float) -> bytes:
    """Download one file. Raises FetchError on any failure (never returns partial data)."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data: bytes = response.read()
    except urllib.error.HTTPError as exc:
        raise FetchError(url, f"HTTP {exc.code}", status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, FileNotFoundError):  # file:// URLs (tests): treat like a 404
            raise FetchError(url, "HTTP 404", status=404) from exc
        raise FetchError(url, f"network error: {reason}") from exc
    if not data:
        raise FetchError(url, "empty response")
    logger.info("fetched %s (%d bytes)", url, len(data))
    return data


def read_fallback(fallback_dir: Path, path: str) -> bytes:
    """Read a file from the bundled snapshot. Raises FileNotFoundError if absent."""
    file_path = fallback_dir / path
    data = file_path.read_bytes()
    logger.info("read fallback %s (%d bytes)", file_path, len(data))
    return data
