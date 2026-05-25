"""
CacheEntry model — caches HTML/text responses from directories to avoid
re-scraping the same pages within a configurable TTL.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, LargeBinary

from src.models.database import Base


class CacheEntry(Base):
    """Cached response from a directory page fetch."""

    __tablename__ = "cache_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    cache_key = Column(String(512), nullable=False, unique=True, index=True)
    url = Column(Text, nullable=False)
    source = Column(String(64), nullable=True)
    content = Column(Text, nullable=True)
    content_binary = Column(LargeBinary, nullable=True)
    content_type = Column(String(32), default="text")
    ttl_seconds = Column(Integer, default=86400)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def is_expired(self) -> bool:
        if self.created_at is None:
            return True
        elapsed = (datetime.now(timezone.utc) - self.created_at).total_seconds()
        return elapsed > self.ttl_seconds

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "cache_key": self.cache_key,
            "url": self.url,
            "source": self.source,
            "content_length": len(self.content) if self.content else 0,
            "content_type": self.content_type,
            "ttl_seconds": self.ttl_seconds,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }