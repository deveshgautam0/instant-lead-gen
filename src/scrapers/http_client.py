"""
HTTP client wrapper with:
- Rotating User-Agent via fake-useragent
- Request retry with exponential backoff
- Cache-first strategy against CacheEntry model
"""

import hashlib
import time
import logging
from typing import Optional, Tuple

import requests
from fake_useragent import UserAgent

from src.models.database import get_db
from src.models.cache_entry import CacheEntry

logger = logging.getLogger(__name__)

ua = UserAgent(os=["macos", "windows", "linux"], browsers=["chrome", "firefox", "edge"])

DEFAULT_TIMEOUT = 15
MAX_RETRIES = 3
RETRY_BACKOFF = [1, 3, 5]


def _cache_key_for(url: str, params: Optional[dict] = None) -> str:
    raw = url + (str(sorted(params.items())) if params else "")
    return hashlib.sha256(raw.encode()).hexdigest()


def fetch(
    url: str,
    params: Optional[dict] = None,
    headers: Optional[dict] = None,
    use_cache: bool = True,
    cache_ttl: int = 86400,
    timeout: int = DEFAULT_TIMEOUT,
    raise_on_error: bool = False,
) -> Tuple[str, bool]:
    """
    Fetch a URL with UA rotation, retries, and optional cache.

    Returns: (response_text, from_cache: bool)
    """
    cache_key = _cache_key_for(url, params)

    if use_cache:
        cached = _check_cache(cache_key)
        if cached:
            return cached.content, True

    req_headers = {"User-Agent": ua.random}
    if headers:
        req_headers.update(headers)

    last_exc = None
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(
                url, params=params, headers=req_headers,
                timeout=timeout, allow_redirects=True,
            )
            resp.raise_for_status()
            content = resp.text

            if use_cache:
                _save_cache(cache_key, url, content, "html", cache_ttl)

            return content, False

        except requests.RequestException as e:
            last_exc = e
            logger.warning(f"Attempt {attempt + 1}/{MAX_RETRIES} failed for {url}: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_BACKOFF[attempt])

    if raise_on_error:
        raise last_exc  # type: ignore
    return "", False


def _check_cache(cache_key: str) -> Optional[CacheEntry]:
    """Return cached entry if it exists and hasn't expired."""
    db = get_db()
    try:
        entry = db.query(CacheEntry).filter(CacheEntry.cache_key == cache_key).first()
        if entry and not entry.is_expired():
            return entry
        return None
    finally:
        db.close()


def _save_cache(cache_key: str, url: str, content: str,
                content_type: str = "text", ttl: int = 86400) -> None:
    db = get_db()
    try:
        existing = db.query(CacheEntry).filter(CacheEntry.cache_key == cache_key).first()
        if existing:
            existing.content = content
            existing.ttl_seconds = ttl
            existing.created_at = time.time()
        else:
            entry = CacheEntry(
                cache_key=cache_key, url=url, content=content,
                content_type=content_type, ttl_seconds=ttl,
            )
            db.add(entry)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.warning(f"Cache save failed for {cache_key}: {e}")
    finally:
        db.close()