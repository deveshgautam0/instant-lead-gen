"""
Scraper for Google Maps search results.

Uses Google Maps HTML search (maps.google.com/maps?q=<query>)
to find businesses matching an industry + city.

Extracts: name, address, phone, website, rating, reviews, categories.
"""

import logging
import re
import urllib.parse
import time
from typing import List, Optional

from bs4 import BeautifulSoup

from src.scrapers.http_client import fetch
from src.scrapers.cache import get_cached, set_cache
from src.models.lead import Lead

logger = logging.getLogger(__name__)

GOOGLE_MAPS_BASE = "https://www.google.com/maps"
SEARCH_URL = f"{GOOGLE_MAPS_BASE}/search"

# Cache TTL for maps searches (shorter since results change often)
MAPS_CACHE_TTL = 3600  # 1 hour


def search(industry: str, city: str, max_results: int = 100) -> List[dict]:
    """
    Search Google Maps for businesses of a given industry in a city.

    Each result dict has:
        business_name, address, phone, website, rating, reviews_count,
        categories, latitude, longitude, source_url
    """
    query = f"{industry} in {city}"
    search_url = f"{SEARCH_URL}/{urllib.parse.quote(query)}"
    cache_key = f"gmaps:{industry.lower()}:{city.lower()}"

    # Try cache first
    cached = get_cached(cache_key)
    if cached:
        logger.info(f"Using cached Google Maps results for '{query}'")
        return _parse_maps_results(cached)

    logger.info(f"Scraping Google Maps for '{query}'")
    html, from_cache = fetch(search_url, use_cache=True, cache_ttl=MAPS_CACHE_TTL)

    if not html:
        logger.warning(f"Empty response from Google Maps for '{query}'")
        return []

    leads = _parse_maps_results(html)
    # Trim to max_results
    leads = leads[:max_results]
    logger.info(f"Found {len(leads)} leads on Google Maps for '{query}'")
    return leads


def _parse_maps_results(html: str) -> List[dict]:
    """
    Parse Google Maps search results HTML into structured lead dicts.
    Handles both the modern JS-rendered and basic HTML versions.
    """
    soup = BeautifulSoup(html, "lxml")
    leads: List[dict] = []

    # Try multiple extraction strategies

    # Strategy 1: JSON-LD structured data (most reliable)
    leads.extend(_extract_jsonld(soup))

    # Strategy 2: Search result cards / sections
    if not leads:
        leads.extend(_extract_from_sections(soup))

    # Strategy 3: Fallback to raw text parsing
    if not leads:
        leads.extend(_extract_from_text(soup))

    # Deduplicate by business_name
    seen: set = set()
    unique: List[dict] = []
    for lead in leads:
        key = lead.get("business_name", "").lower().strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(lead)

    return unique


def _extract_jsonld(soup: BeautifulSoup) -> List[dict]:
    """Extract leads from JSON-LD script tags."""
    leads: List[dict] = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            import json
            data = json.loads(script.string) if script.string else {}
            # Handle both single object and list
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict) and item.get("@type") in ("LocalBusiness", "Restaurant", "Store", "Organization"):
                    lead = {
                        "business_name": item.get("name", ""),
                        "address": _extract_address(item),
                        "phone": item.get("telephone", ""),
                        "website": item.get("url", ""),
                        "rating": _safe_float(item.get("aggregateRating", {}).get("ratingValue"))
                        if isinstance(item.get("aggregateRating"), dict) else None,
                        "reviews_count": _safe_int(item.get("aggregateRating", {}).get("reviewCount"))
                        if isinstance(item.get("aggregateRating"), dict) else None,
                        "categories": [item.get("@type")],
                        "latitude": _safe_float(item.get("geo", {}).get("latitude"))
                        if isinstance(item.get("geo"), dict) else None,
                        "longitude": _safe_float(item.get("geo", {}).get("longitude"))
                        if isinstance(item.get("geo"), dict) else None,
                        "source": "google_maps",
                        "source_url": item.get("url", ""),
                        "description": item.get("description", ""),
                    }
                    if lead["business_name"]:
                        leads.append(lead)
        except (json.JSONDecodeError, AttributeError):
            continue
    return leads


def _extract_from_sections(soup: BeautifulSoup) -> List[dict]:
    """Parse result cards from the search results section."""
    leads: List[dict] = []

    # Look for any section with business-like content
    for article in soup.find_all(["div", "article"], class_=re.compile(r"(result|card|item|listing|business)", re.I)):
        name_el = article.find(["h1", "h2", "h3", "h4", "a", "div"],
                               class_=re.compile(r"(title|name|heading|headline)", re.I))
        name = name_el.get_text(strip=True) if name_el else ""

        if not name or len(name) < 2:
            continue

        lead: dict = {
            "business_name": name,
            "address": "",
            "phone": "",
            "website": "",
            "rating": None,
            "reviews_count": None,
            "categories": [],
            "latitude": None,
            "longitude": None,
            "source": "google_maps",
            "source_url": "",
            "description": "",
        }

        # Try to find address
        addr_el = article.find(class_=re.compile(r"(address|street|location)", re.I))
        if addr_el:
            lead["address"] = addr_el.get_text(strip=True)

        # Phone
        phone_el = article.find("a", href=re.compile(r"tel:"))
        if phone_el:
            lead["phone"] = phone_el.get("href", "").replace("tel:", "")

        # Website
        web_el = article.find("a", href=re.compile(r"^(?!tel:|mailto:|javascript:|#)"))
        if web_el and web_el.get("href", "").startswith("http"):
            lead["website"] = web_el["href"]

        # Rating
        rating_el = article.find(class_=re.compile(r"(rating|star|score)", re.I))
        if rating_el:
            match = re.search(r"(\d+\.?\d*)", rating_el.get_text())
            if match:
                lead["rating"] = float(match.group(1))

        leads.append(lead)

    return leads


def _extract_from_text(soup: BeautifulSoup) -> List[dict]:
    """Fallback: extract business names from visible text patterns."""
    leads: List[dict] = []
    text = soup.get_text()

    # Look for lines that look like business names near addresses
    # Common pattern: Business Name followed by address or phone
    lines = [line.strip() for line in text.split("\n") if line.strip() and len(line.strip()) > 3]

    # Filter out common non-business lines
    skip_patterns = re.compile(
        r"^(google|maps|search|sign|log|help|feedback|privacy|terms|about|all|results|showing|page|next|prev)",
        re.I
    )

    # Look for patterns: Name (rating stars) or Name, City
    business_candidates = []
    i = 0
    while i < len(lines) - 1:
        line = lines[i]
        if skip_patterns.match(line):
            i += 1
            continue
        if len(line) > 5 and len(line) < 200:
            # Check if next line looks like an address
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                if re.search(r"\d+\s+[A-Za-z]+\s+(St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard|Dr|Drive|Ln|Lane|Way|Hwy|Highway|Suite|Ste)", next_line):
                    business_candidates.append({
                        "business_name": line,
                        "address": next_line,
                        "source": "google_maps",
                    })
                    i += 2
                    continue
        i += 1

    leads.extend(business_candidates)
    return leads


def _extract_address(item: dict) -> str:
    """Extract address from various JSON-LD formats."""
    if isinstance(item.get("address"), dict):
        addr = item["address"]
        parts = [
            addr.get("streetAddress", ""),
            addr.get("addressLocality", ""),
            addr.get("addressRegion", ""),
            addr.get("postalCode", ""),
        ]
        return ", ".join(p for p in parts if p)
    return item.get("address", "")


def _safe_float(val) -> Optional[float]:
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_int(val) -> Optional[int]:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None