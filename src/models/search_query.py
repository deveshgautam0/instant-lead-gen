"""
SearchQuery model — tracks each search the user performs.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON

from src.models.database import Base


class SearchQuery(Base):
    """A recorded search: industry + city + which directories were queried."""

    __tablename__ = "search_queries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    industry = Column(String(128), nullable=False, index=True)
    city = Column(String(128), nullable=False, index=True)
    state = Column(String(64), nullable=True)
    directories_used = Column(JSON, nullable=True)
    total_leads_found = Column(Integer, default=0)
    duration_seconds = Column(Integer, nullable=True)
    status = Column(String(32), default="completed")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "industry": self.industry,
            "city": self.city,
            "state": self.state,
            "directories_used": self.directories_used,
            "total_leads_found": self.total_leads_found,
            "duration_seconds": self.duration_seconds,
            "status": self.status,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<SearchQuery id={self.id} '{self.industry}' in '{self.city}'>"