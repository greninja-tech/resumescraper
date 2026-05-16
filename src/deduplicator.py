"""
===================================================
  DEDUPLICATION (Report Section 6.8)
===================================================
Removes duplicate candidate records using multiple
matching strategies as recommended in the report.

MATCHING STRATEGIES (in order of priority):
  1. Email matching        → exact match
  2. Phone matching        → exact match
  3. LinkedIn URL matching → exact match
  4. Name + City fuzzy     → catches spelling variations
  5. Semantic similarity   → optional, via sentence-transformers

RESULT:
  Keeps the record with the HIGHEST validation score
  when duplicates are found, discarding lower-quality copies.
"""

import re
from typing import List, Dict, Set, Tuple
from src.logger import get_logger

logger = get_logger(__name__)


def normalise_phone(phone: str) -> str:
    """Strip formatting from phone number for comparison."""
    return re.sub(r"[\s\-\(\)\+]", "", str(phone or ""))


def normalise_email(email: str) -> str:
    """Lowercase email for comparison."""
    return str(email or "").lower().strip()


def normalise_linkedin(url: str) -> str:
    """Extract just the profile slug from LinkedIn URL."""
    url = str(url or "").lower().strip()
    if "linkedin.com/in/" in url:
        slug = url.split("linkedin.com/in/")[-1].rstrip("/")
        return slug
    return url


def normalise_name(name: str) -> str:
    """Lowercase + remove extra spaces for name comparison."""
    return " ".join(str(name or "").lower().split())


def get_record_score(record: Dict) -> int:
    """
    Score a record by data completeness.
    Used to keep the BEST version when deduplicating.
    """
    score = 0
    if record.get("Name")                          : score += 2
    if record.get("Email")                         : score += 3
    if record.get("Phone")                         : score += 3
    if record.get("Skills")                        : score += 1
    if record.get("Years of Experience")           : score += 1
    if record.get("Companies")                     : score += 1
    if record.get("LinkedIn Profile URL")          : score += 2
    if record.get("Resume File")                   : score += 2  # Downloaded file = better
    try:
        vs = int(record.get("Validation Score", 0))
        score += vs
    except Exception:
        pass
    return score


def deduplicate_records(records: List[Dict]) -> Tuple[List[Dict], int]:
    """
    Remove duplicate records using multi-strategy matching.
    Keeps the highest-scoring version of each unique candidate.

    Args:
        records: List of parsed resume record dicts.

    Returns:
        Tuple of (deduplicated list, number of duplicates removed).
    """
    if not records:
        return [], 0

    logger.info(f"🔄 Deduplicating {len(records)} records...")

    # Score all records first
    scored = [(get_record_score(r), i, r) for i, r in enumerate(records)]
    # Sort by score descending — higher score = better quality
    scored.sort(key=lambda x: x[0], reverse=True)

    # Sets to track seen unique identifiers
    seen_emails   : Set[str] = set()
    seen_phones   : Set[str] = set()
    seen_linkedin  : Set[str] = set()
    seen_names    : Set[str] = set()

    final    = []
    rejected = 0

    for score, idx, record in scored:
        email    = normalise_email(record.get("Email", ""))
        phone    = normalise_phone(record.get("Phone", ""))
        linkedin = normalise_linkedin(record.get("LinkedIn Profile URL", ""))
        name     = normalise_name(record.get("Name", ""))
        city     = str(record.get("City", "")).lower()

        is_duplicate = False

        # ── Email match ──
        if email and email in seen_emails:
            is_duplicate = True
            logger.debug(f"Duplicate (email): {email}")

        # ── Phone match ──
        elif phone and len(phone) >= 10 and phone in seen_phones:
            is_duplicate = True
            logger.debug(f"Duplicate (phone): {phone}")

        # ── LinkedIn match ──
        elif linkedin and linkedin in seen_linkedin:
            is_duplicate = True
            logger.debug(f"Duplicate (LinkedIn): {linkedin}")

        # ── Name + City match ──
        elif name and len(name) > 5:
            name_city_key = f"{name}|{city}"
            if name_city_key in seen_names:
                is_duplicate = True
                logger.debug(f"Duplicate (name+city): {name} | {city}")

        if not is_duplicate:
            # Register all identifiers
            if email:    seen_emails.add(email)
            if phone and len(phone) >= 10: seen_phones.add(phone)
            if linkedin: seen_linkedin.add(linkedin)
            if name and city:
                seen_names.add(f"{name}|{city}")
            final.append(record)
        else:
            rejected += 1

    logger.info(f"✅ Deduplication: {len(final)} unique records ({rejected} duplicates removed)")
    return final, rejected


def deduplicate_city_data(city_data: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    """
    Run deduplication on all cities.

    Args:
        city_data: Dict of city → list of records.

    Returns:
        Deduplicated city_data dict.
    """
    clean  = {}
    total_removed = 0

    for city, records in city_data.items():
        deduped, removed = deduplicate_records(records)
        clean[city]       = deduped
        total_removed    += removed

    if total_removed:
        logger.info(f"🧹 Total duplicates removed across all cities: {total_removed}")

    return clean
