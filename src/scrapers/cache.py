"""
Cache utility — manages a local on-disk response cache using SQLite via CacheEntry model.
"""

from typing import Optional
from datetime import datetime, timezone

from src.models.database import get_db
from src.models.cache_entry import CacheEntry


def get_cached(key: str) -> Optional[str]:
    """Return cached content if valid, or None."""
    db = get_db()
    try:
        entry = db.query(CacheEntry).filter(CacheEntry.cache_key == key).first()
        if entry and not entry.is_expired():
            return entry.content
        return None
    finally:
        db.close()


def set_cache(key: str, url: str, content: str,
              source: str = "", ttl: int = 86400) -> None:
    """Store or update a cache entry."""
    db = get_db()
    try:
        existing = db.query(CacheEntry).filter(CacheEntry.cache_key == key).first()
        now = datetime.now(timezone.utc)
        if existing:
            existing.content = content
            existing.ttl_seconds = ttl
            existing.created_at = now
        else:
            entry = CacheEntry(
                cache_key=key, url=url, content=content,
                source=source, ttl_seconds=ttl,
            )
            db.add(entry)
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def clear_cache() -> int:
    """Delete all cache entries. Returns count removed."""
    db = get_db()
    try:
        count = db.query(CacheEntry).count()
        db.query(CacheEntry).delete()
        db.commit()
        return count
    except Exception:
        db.rollback()
        return 0
    finally:
        db.close()