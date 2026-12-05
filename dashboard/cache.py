"""Streamlit caching around the plain loaders.

Two layers, so a GitHub outage doesn't make every click wait for a timeout:
- each successful download is reused for `live_ttl_seconds` (1 hour);
- the assembled bundle is reused for `retry_after_seconds` (5 minutes). If it came from the
  fallback snapshot, live data is tried again after that, not an hour later.
Failed downloads raise, and Streamlit never caches a raised exception.
"""

from __future__ import annotations

import streamlit as st

from dashboard.config import load_config
from dashboard.fetch import build_url, fetch_live, read_fallback
from dashboard.loaders import DataBundle, Mode, load_bundle

CFG = load_config()


@st.cache_data(ttl=CFG.live_ttl_seconds, show_spinner=False)
def _live_bytes(url: str, timeout: float) -> bytes:
    return fetch_live(url, timeout)


def _live_get(path: str) -> bytes:
    return _live_bytes(build_url(CFG.base_url, path), CFG.timeout_seconds)


def _fallback_get(path: str) -> bytes:
    return read_fallback(CFG.fallback_dir, path)


@st.cache_data(ttl=CFG.retry_after_seconds, show_spinner="Loading data...")
def get_bundle(mode: Mode) -> DataBundle:
    return load_bundle(mode, CFG, _live_get, _fallback_get)


def refresh() -> None:
    """Forget every cached download so the next run fetches fresh files."""
    st.cache_data.clear()
