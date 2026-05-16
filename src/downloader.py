"""
===================================================
  ASYNC DOWNLOADER (Report Section 6.9)
===================================================
Upgraded from sequential to async concurrent downloading
using asyncio + aiohttp for significantly faster performance.

IMPROVEMENT FROM REPORT:
  Before: Downloads 10 files sequentially (~60-90 seconds)
  After:  Downloads 10 files concurrently (~10-15 seconds)

ALSO:
  ✓ Pre-filters URLs using validator.validate_url_title()
    before downloading (saves bandwidth on junk files)
  ✓ Validates file magic bytes (real PDF/DOCX check)
  ✓ Skips files > 10MB
  ✓ Falls back to requests if aiohttp not installed
"""

import os
import time
import asyncio
import hashlib
import requests
from typing import List, Dict, Optional
from urllib.parse import urlparse, unquote

from config.settings import RESUMES_DIR, REQUEST_DELAY_SECONDS, HEADERS, ASYNC_MAX_CONCURRENT
from src.validator import validate_url_title
from src.logger    import get_logger

logger = get_logger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024   # 10 MB

# Magic bytes to verify real documents
FILE_MAGIC = {
    "pdf":  b"%PDF",
    "docx": b"PK\x03\x04",
    "doc":  b"\xd0\xcf\x11\xe0",
}

# Check if aiohttp is available
try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    logger.info("⚪ aiohttp not installed — using sequential downloads")
    logger.info("   To enable async: pip install aiohttp")


def get_extension(url: str, content_type: str = "") -> Optional[str]:
    """Determine file extension from URL or Content-Type."""
    path = unquote(urlparse(url).path).lower()
    for ext in ["pdf", "docx", "doc"]:
        if path.endswith(f".{ext}"):
            return ext
    ct = content_type.lower()
    if "pdf" in ct:      return "pdf"
    if "openxmlformats" in ct: return "docx"
    if "msword" in ct:   return "doc"
    return None


def is_valid_document(content: bytes, ext: str) -> bool:
    """Check file magic bytes to confirm it's a real document."""
    magic = FILE_MAGIC.get(ext)
    if not magic:
        return len(content) > 1024
    return content[:len(magic)] == magic


def safe_filename(title: str, url: str, ext: str) -> str:
    """Generate a safe unique filename."""
    safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in title)[:50].strip()
    uhash = hashlib.md5(url.encode()).hexdigest()[:6]
    return f"{safe}_{uhash}.{ext}"


def download_one_sync(url: str, city: str, title: str) -> Optional[str]:
    """
    Download a single file synchronously (fallback).
    Used when aiohttp is not available.
    """
    city_dir = os.path.join(RESUMES_DIR, city.replace(" ", "_"))
    os.makedirs(city_dir, exist_ok=True)

    try:
        resp = requests.get(url, headers=HEADERS, timeout=25, stream=True)
        resp.raise_for_status()

        ext = get_extension(url, resp.headers.get("Content-Type", ""))
        if not ext:
            return None

        content = b""
        for chunk in resp.iter_content(8192):
            content += chunk
            if len(content) > MAX_FILE_SIZE:
                return None

        if not is_valid_document(content, ext):
            logger.debug(f"Invalid document bytes: {url[:60]}")
            return None

        fname    = safe_filename(title, url, ext)
        filepath = os.path.join(city_dir, fname)
        with open(filepath, "wb") as f:
            f.write(content)

        logger.info(f"📄 Downloaded: {fname} ({len(content)//1024} KB)")
        return filepath

    except Exception as e:
        logger.debug(f"Download failed ({url[:50]}): {e}")
        return None


async def download_one_async(session, url: str, city: str, title: str,
                              semaphore: asyncio.Semaphore) -> Optional[str]:
    """
    Download a single file asynchronously using aiohttp.
    Semaphore limits concurrent downloads to ASYNC_MAX_CONCURRENT.
    """
    city_dir = os.path.join(RESUMES_DIR, city.replace(" ", "_"))
    os.makedirs(city_dir, exist_ok=True)

    async with semaphore:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=25)) as resp:
                if resp.status != 200:
                    return None

                content_type = resp.headers.get("Content-Type", "")
                ext = get_extension(url, content_type)
                if not ext:
                    return None

                content = await resp.read()
                if len(content) > MAX_FILE_SIZE:
                    return None

                if not is_valid_document(content, ext):
                    return None

                fname    = safe_filename(title, url, ext)
                filepath = os.path.join(city_dir, fname)
                with open(filepath, "wb") as f:
                    f.write(content)

                logger.info(f"📄 Async downloaded: {fname} ({len(content)//1024} KB)")
                return filepath

        except Exception as e:
            logger.debug(f"Async download failed ({url[:50]}): {e}")
            return None


async def download_batch_async(tasks: List[Dict], city: str) -> List[Dict]:
    """
    Download multiple files concurrently using aiohttp.

    Args:
        tasks: List of dicts with 'url' and 'title'.
        city:  City name for folder organisation.

    Returns:
        List of successful download dicts with local_path.
    """
    semaphore = asyncio.Semaphore(ASYNC_MAX_CONCURRENT)
    results   = []

    async with aiohttp.ClientSession(headers=HEADERS) as session:
        coros = [
            download_one_async(session, t["url"], city, t["title"], semaphore)
            for t in tasks
        ]
        paths = await asyncio.gather(*coros, return_exceptions=True)

    for task, path in zip(tasks, paths):
        if isinstance(path, str) and path:
            results.append({
                "url":        task["url"],
                "local_path": path,
                "city":       city,
                "title":      task["title"],
            })

    return results


def download_resumes_for_city(
    search_results: List[Dict],
    city:           str,
    target_count:   int = 10,
) -> List[Dict]:
    """
    Download resume files for a city.
    Uses async downloads if aiohttp is available,
    falls back to sequential if not.

    Pre-filters URLs using validate_url_title() before
    downloading to avoid wasting bandwidth on junk.

    Args:
        search_results: List of search result dicts.
        city:           City name.
        target_count:   How many files to aim for.

    Returns:
        List of successful download result dicts.
    """
    logger.info(f"⬇️  Downloading resumes for {city} (target: {target_count})")

    # Filter to document URLs only + pre-validate titles
    doc_tasks = []
    for r in search_results:
        url   = r.get("link", "")
        title = r.get("title", "")

        # Only try to download actual document files
        if not any(ft in url.lower() for ft in [".pdf", ".doc", ".docx", "drive.google", "scribd", "slideshare", "docs.google"]):
            continue

        # Pre-filter: skip obvious non-resumes
        if not validate_url_title(title, url):
            continue

        doc_tasks.append({"url": url, "title": title})

        if len(doc_tasks) >= target_count * 2:   # Try 2x to hit target
            break

    if not doc_tasks:
        logger.warning(f"No downloadable document URLs found for {city}")
        return []

    # ── Async download (faster) ──
    if AIOHTTP_AVAILABLE:
        logger.info(f"⚡ Async downloading {len(doc_tasks)} files for {city}")
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # In Jupyter or existing event loop — use nest_asyncio
                import nest_asyncio
                nest_asyncio.apply()
            results = loop.run_until_complete(
                download_batch_async(doc_tasks[:target_count], city)
            )
            logger.info(f"✅ Async downloaded {len(results)}/{target_count} for {city}")
            return results
        except Exception as e:
            logger.warning(f"Async download failed, falling back: {e}")

    # ── Sequential fallback ──
    logger.info(f"🔄 Sequential downloading for {city}")
    downloaded = []
    for task in doc_tasks:
        if len(downloaded) >= target_count:
            break
        path = download_one_sync(task["url"], city, task["title"])
        if path:
            downloaded.append({
                "url":        task["url"],
                "local_path": path,
                "city":       city,
                "title":      task["title"],
            })
        time.sleep(REQUEST_DELAY_SECONDS)

    logger.info(f"✅ Downloaded {len(downloaded)}/{target_count} for {city}")
    return downloaded
