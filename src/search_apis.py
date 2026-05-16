"""
===================================================
  BING + SERP API SEARCH MODULE
===================================================
Two paid-but-free-tier search APIs that work
reliably without getting blocked.

BING SEARCH API:
  - Free: 1000 queries/month, no credit card
  - Get at: https://portal.azure.com → Bing Search v7
  - Returns structured JSON results

SERPAPI:
  - Free: 100 searches/month, no credit card
  - Get at: https://serpapi.com/users/sign_up
  - Returns Google results in structured JSON
  - Much better than scraping Google directly
  - Install: pip install google-search-results
"""

import time
import requests
from typing import List, Dict

from config.settings import (
    BING_API_KEY, SERP_API_KEY,
    DORK_TEMPLATES, REQUEST_DELAY_SECONDS
)
from src.validator import validate_url_title
from src.logger    import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────
# BING SEARCH
# ─────────────────────────────────────────────────

BING_ENDPOINT = "https://api.bing.microsoft.com/v7.0/search"


def search_bing(query: str, count: int = 15) -> List[Dict]:
    """
    Search Bing using the free Web Search API.

    Args:
        query: Search query string.
        count: Number of results (max 50).

    Returns:
        List of result dicts.
    """
    if not BING_API_KEY:
        return []

    try:
        resp = requests.get(
            BING_ENDPOINT,
            headers={"Ocp-Apim-Subscription-Key": BING_API_KEY},
            params={"q": query, "count": count, "mkt": "en-IN", "setLang": "en"},
            timeout=15,
        )

        if resp.status_code == 401:
            logger.error("❌ Invalid Bing API key. Check BING_API_KEY in settings.py")
            return []
        if resp.status_code == 429:
            logger.warning("Bing quota hit — pausing 30s")
            time.sleep(30)
            return []

        resp.raise_for_status()
        data    = resp.json()
        results = []

        for item in data.get("webPages", {}).get("value", []):
            url   = item.get("url", "")
            title = item.get("name", "")
            if not validate_url_title(title, url):
                continue
            results.append({
                "title":       title,
                "link":        url,
                "snippet":     item.get("snippet", ""),
                "source_type": "Bing Search",
            })

        logger.debug(f"Bing: {len(results)} for: {query[:50]}")
        return results

    except Exception as e:
        logger.warning(f"Bing error: {e}")
        return []


def search_resumes_bing(city: str) -> List[Dict]:
    """Run all Bing dork queries for a city."""
    if not BING_API_KEY:
        logger.info("⚪ Bing key not set — add BING_API_KEY in settings.py (free)")
        return []

    logger.info(f"🔵 Bing search: {city}")
    all_results = []
    seen_urls   = set()

    queries = [t.replace("{city}", city) for t in DORK_TEMPLATES]

    for query in queries:
        results = search_bing(query)
        for r in results:
            url = r["link"]
            if url not in seen_urls:
                seen_urls.add(url)
                r["city"]       = city
                r["query_role"] = "Commission Sales"
                all_results.append(r)
        time.sleep(REQUEST_DELAY_SECONDS)

    logger.info(f"✅ Bing: {len(all_results)} results for {city}")
    return all_results


# ─────────────────────────────────────────────────
# SERP API (Google results without getting blocked)
# ─────────────────────────────────────────────────

def search_serp(query: str, num: int = 10) -> List[Dict]:
    """
    Search Google via SerpAPI — structured results,
    no CAPTCHA, no blocks.
    Free tier: 100 searches/month.

    Args:
        query: Search query (supports all Google operators).
        num:   Number of results.

    Returns:
        List of result dicts.
    """
    if not SERP_API_KEY:
        return []

    try:
        # Try serpapi library first
        try:
            from serpapi import GoogleSearch
            params = {
                "engine":  "google",
                "q":       query,
                "gl":      "in",
                "hl":      "en",
                "num":     num,
                "api_key": SERP_API_KEY,
            }
            search   = GoogleSearch(params)
            response = search.get_dict()
            organic  = response.get("organic_results", [])

        except ImportError:
            # Fallback: direct HTTP call to SerpAPI
            response = requests.get(
                "https://serpapi.com/search",
                params={
                    "engine":  "google",
                    "q":       query,
                    "gl":      "in",
                    "num":     num,
                    "api_key": SERP_API_KEY,
                },
                timeout=20,
            )
            if response.status_code != 200:
                logger.warning(f"SerpAPI HTTP {response.status_code}")
                return []
            organic = response.json().get("organic_results", [])

        results = []
        for item in organic:
            url   = item.get("link", "")
            title = item.get("title", "")
            if not validate_url_title(title, url):
                continue
            results.append({
                "title":       title,
                "link":        url,
                "snippet":     item.get("snippet", ""),
                "source_type": "SerpAPI (Google)",
            })

        logger.debug(f"SerpAPI: {len(results)} for: {query[:50]}")
        return results

    except Exception as e:
        logger.warning(f"SerpAPI error: {e}")
        return []


def search_resumes_serp(city: str) -> List[Dict]:
    """
    Run SerpAPI dork queries for a city.
    Gets real Google results without CAPTCHA.
    """
    if not SERP_API_KEY:
        logger.info("⚪ SerpAPI key not set — add SERP_API_KEY in settings.py (free 100/month)")
        return []

    logger.info(f"🟡 SerpAPI search: {city}")
    all_results = []
    seen_urls   = set()

    # Use dork templates from settings
    queries = [t.replace("{city}", city) for t in DORK_TEMPLATES[:6]]

    for query in queries:
        results = search_serp(query)
        for r in results:
            url = r["link"]
            if url not in seen_urls:
                seen_urls.add(url)
                r["city"]       = city
                r["query_role"] = "Commission Sales"
                all_results.append(r)
        time.sleep(REQUEST_DELAY_SECONDS)

    logger.info(f"✅ SerpAPI: {len(all_results)} results for {city}")
    return all_results
