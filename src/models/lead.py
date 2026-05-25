"""
Lead model — core entity for storing scraped business leads.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, JSON

from src.models.database import Base


class Lead(Base):
    """A single business lead scraped from a directory."""

    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    business_name = Column(String(255), nullable=False, index=True)
    industry = Column(String(128), nullable=True, index=True)
    city = Column(String(128), nullable=True, index=True)
    address = Column(String(512), nullable=True)
    phone = Column(String(64), nullable=True)
    email = Column(String(255), nullable=True)
    website = Column(String(512), nullable=True)
    rating = Column(Float, nullable=True)
    reviews_count = Column(Integer, nullable=True)
    owner_name = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    source = Column(String(64), nullable=True, default="google_maps", index=True)
    source_url = Column(String(512), nullable=True)
    categories = Column(JSON, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    has_website = Column(Boolean, default=False)
    has_phone = Column(Boolean, default=False)
    has_email = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "business_name": self.business_name,
            "industry": self.industry,
            "city": self.city,
            "address": self.address,
            "phone": self.phone,
            "email": self.email,
            "website": self.website,
            "rating": self.rating,
            "reviews_count": self.reviews_count,
            "owner_name": self.owner_name,
            "description": self.description,
            "source": self.source,
            "source_url": self.source_url,
            "categories": self.categories,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "has_website": self.has_website,
            "has_phone": self.has_phone,
            "has_email": self.has_email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Lead id={self.id} name='{self.business_name}' city='{self.city}'>"