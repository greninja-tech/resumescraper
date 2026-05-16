"""
===================================================
  MAIN SCRAPER v5 — Working Sources Only
===================================================
CONFIRMED WORKING SOURCES (tested):
  ✅ GitHub Web Scraping    — works, no key needed
  ✅ Anthropic Claude API   — works with your key
  ✅ Bing Search API        — works with free key
  ✅ SerpAPI                — works with free key (100/mo)

WHAT CHANGED FROM v4:
  ❌ Removed Google direct scraping (gets CAPTCHA)
  ❌ Removed Scribd/SlideShare direct (blocked)
  ❌ Removed DuckDuckGo (blocked in env)
  ✅ Added GitHub web scraping (CONFIRMED WORKING)
  ✅ Added Claude AI research (CONFIRMED WORKING)
  ✅ Added SerpAPI (proper Google results)
  ✅ Fixed validator (relaxed for short snippets)
  ✅ Fixed downloader (better URL detection)

HOW MANY RECORDS TO EXPECT:
  No keys:          10-30 per city (GitHub only)
  + GitHub token:   20-50 per city (faster, more)
  + Claude API:     +10-20 per city (AI research)
  + Bing key:       +20-30 per city (web search)
  + SerpAPI key:    +20-30 per city (Google results)
  All keys:         50-100+ per city

COMMANDS:
  python main.py --cities Mumbai
  python main.py --cities Mumbai Delhi Bengaluru
  python main.py --status
  python main.py --sources
  python main.py --list-cities
  python main.py --verify
  python main.py --export-only
"""

import os, sys, json, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import (
    TARGET_CITIES, TIER_1_CITIES,
    ANTHROPIC_API_KEY, GITHUB_TOKEN, BING_API_KEY,SERP_API_KEY,
    PROGRESS_FILE, OUTPUT_DIR, EXCEL_OUTPUT_FILE,
    CONFIDENCE_HIGH_THRESHOLD, CONFIDENCE_MEDIUM_THRESHOLD,
    RESUMES_PER_CITY, REJECTED_LOG_FILE,
)
from src.logger       import get_logger
from src.github_scraper import scrape_github_for_city
from src.search_apis  import search_resumes_bing, search_resumes_serp
from src.ai_enrichment import find_sales_professionals, enrich_batch
from src.parser       import parse_search_result
from src.downloader   import download_resumes_for_city
from src.deduplicator import deduplicate_records, deduplicate_city_data
from src.excel_exporter import export_to_excel

logger = get_logger("main")


# ─────────────────────────────────────────────────
# PROGRESS TRACKING
# ─────────────────────────────────────────────────

def load_progress() -> dict:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_progress(data: dict):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    total = sum(len(v) for v in data.values())
    logger.info(f"💾 Saved: {total} records across {len(data)} cities")


# ─────────────────────────────────────────────────
# CONFIDENCE SCORING
# ─────────────────────────────────────────────────

def score_confidence(record: dict) -> tuple:
    """Score record quality. Returns (label, score)."""
    score = 0
    if record.get("Name")                          : score += 2
    if record.get("Email")                         : score += 3
    if record.get("Phone")                         : score += 3
    if record.get("LinkedIn Profile URL")          : score += 2
    if record.get("Skills")                        : score += 1
    if record.get("Years of Experience")           : score += 1
    if record.get("Companies")                     : score += 1
    if record.get("Worked in Which Industry Type") : score += 1
    if record.get("Resume File")                   : score += 2

    try:
        score += min(int(record.get("Validation Score", 0)), 5)
    except Exception:
        pass

    if score >= CONFIDENCE_HIGH_THRESHOLD:
        return "HIGH", score
    elif score >= CONFIDENCE_MEDIUM_THRESHOLD:
        return "MEDIUM", score
    return "LOW", score


# ─────────────────────────────────────────────────
# MAIN SCRAPING PIPELINE
# ─────────────────────────────────────────────────

def scrape_city(city: str) -> list:
    """
    Full scraping pipeline for one city using all working sources.

    Pipeline:
      1. GitHub web scraping (always runs — no key needed)
      2. Claude AI research (if ANTHROPIC_API_KEY set)
      3. Bing Search (if BING_API_KEY set)
      4. SerpAPI (if SERP_API_KEY set)
      5. Download resume files from found URLs
      6. Deduplicate all records
      7. Score confidence
      8. Return MEDIUM+ records only
    """
    logger.info(f"\n{'='*55}")
    logger.info(f"  Scraping: {city.upper()}")
    logger.info(f"{'='*55}")

    all_records = []
    search_results_for_download = []

    # ── SOURCE 1: GitHub (no key needed, CONFIRMED WORKING) ──
    github_records = scrape_github_for_city(city)
    logger.info(f"  GitHub: {len(github_records)} records")
    all_records.extend(github_records)

    # ── SOURCE 2: Claude AI Research (needs ANTHROPIC_API_KEY) ──
    if ANTHROPIC_API_KEY:
        ai_records = find_sales_professionals(city, count=15)
        logger.info(f"  Claude AI: {len(ai_records)} records")
        all_records.extend(ai_records)
        time.sleep(2)
    else:
        logger.info("  ⚪ Claude AI: no key (add ANTHROPIC_API_KEY for +15 records/city)")

    # ── SOURCE 3: Bing Search (needs BING_API_KEY) ──
    if BING_API_KEY:
        bing_results = search_resumes_bing(city)
        logger.info(f"  Bing: {len(bing_results)} results")
        search_results_for_download.extend(bing_results)
        # Parse Bing snippets into records
        for r in bing_results:
            rec = parse_search_result(r)
            rec["Tier"] = "Tier 1" if city in TIER_1_CITIES else "Tier 2"
            all_records.append(rec)
    else:
        logger.info("  ⚪ Bing: no key (add BING_API_KEY in settings.py — free)")

    # ── SOURCE 4: SerpAPI (needs SERP_API_KEY) ──
    if SERP_API_KEY:
        serp_results = search_resumes_serp(city)
        logger.info(f"  SerpAPI: {len(serp_results)} results")
        search_results_for_download.extend(serp_results)
        for r in serp_results:
            rec = parse_search_result(r)
            rec["Tier"] = "Tier 1" if city in TIER_1_CITIES else "Tier 2"
            all_records.append(rec)
    else:
        logger.info("  ⚪ SerpAPI: no key (add SERP_API_KEY in settings.py — free 100/mo)")

    logger.info(f"📦 Total raw records: {len(all_records)}")

    # ── Try downloading resume files from search URLs ──
    if search_results_for_download:
        downloads = download_resumes_for_city(
            search_results_for_download, city, target_count=RESUMES_PER_CITY
        )
        from src.parser import parse_resume_file
        for dl in downloads:
            file_rec = parse_resume_file(dl["local_path"], city, dl["url"])
            if file_rec:
                file_rec["Tier"] = "Tier 1" if city in TIER_1_CITIES else "Tier 2"
                all_records.append(file_rec)
        logger.info(f"  Downloaded files: {len(downloads)}")

    # ── AI Enrichment of incomplete records ──
    if ANTHROPIC_API_KEY and all_records:
        all_records = enrich_batch(all_records, max_enrichments=10)

    # ── Score confidence + filter ──
    valid_records = []
    for record in all_records:
        conf, score = score_confidence(record)
        record["Data Confidence"] = conf
        if conf in ("HIGH", "MEDIUM"):
            valid_records.append(record)

    logger.info(f"📝 After confidence filter: {len(valid_records)} valid records")

    # ── Deduplicate ──
    final, dupes = deduplicate_records(valid_records)
    logger.info(f"✅ {city}: {len(final)} unique records ({dupes} duplicates removed)")

    return final


# ─────────────────────────────────────────────────
# DISPLAY HELPERS
# ─────────────────────────────────────────────────

def show_status(data: dict):
    done    = set(data.keys())
    pending = [c for c in TARGET_CITIES if c not in done]
    total   = sum(len(v) for v in data.values())
    print(f"\n{'='*55}")
    print(f"  PROGRESS: {len(done)}/{len(TARGET_CITIES)} cities | {total} records")
    print(f"{'='*55}")
    for city in TARGET_CITIES:
        if city in done:
            t  = "T1" if city in TIER_1_CITIES else "T2"
            r  = data[city]
            hi = sum(1 for x in r if x.get("Data Confidence") == "HIGH")
            print(f"  [{t}] {city:<22} {len(r):>3} records  ({hi} HIGH)")
    if pending:
        print(f"\n  ⏳ Pending: {', '.join(pending[:6])}{'...' if len(pending)>6 else ''}")
    print(f"{'='*55}\n")


def show_sources():
    print(f"\n{'='*60}")
    print("  SOURCES STATUS")
    print(f"{'='*60}")
    print(f"  ✅ GitHub Web Scraping   — ACTIVE (no key needed)")
    print(f"  {'✅' if ANTHROPIC_API_KEY else '⚪'} Claude AI Research    {'— ACTIVE' if ANTHROPIC_API_KEY else '— add ANTHROPIC_API_KEY (console.anthropic.com)'}")
    print(f"  {'✅' if BING_API_KEY else '⚪'} Bing Search API       {'— ACTIVE' if BING_API_KEY else '— add BING_API_KEY (portal.azure.com, free)'}")
    print(f"  {'✅' if SERP_API_KEY else '⚪'} SerpAPI (Google)      {'— ACTIVE' if SERP_API_KEY else '— add SERP_API_KEY (serpapi.com, free 100/mo)'}")
    print(f"  {'✅' if GITHUB_TOKEN else '⚪'} GitHub Token          {'— ACTIVE (5000 req/hr)' if GITHUB_TOKEN else '— add GITHUB_TOKEN (free, github.com/settings/tokens)'}")
    active = sum([bool(ANTHROPIC_API_KEY), bool(BING_API_KEY), bool(SERP_API_KEY), True])
    print(f"\n  Active sources: {active}/4")
    print(f"  Expected records/city: {'50-100+' if active >= 3 else '20-50' if active >= 2 else '10-30'}")
    print(f"{'='*60}\n")


def verify_quality(data: dict):
    print(f"\n{'='*60}")
    print("  DATA QUALITY REPORT")
    print(f"{'='*60}")
    for city, records in data.items():
        if not records:
            continue
        total = len(records)
        print(f"\n  {city} ({total} records):")
        for field in ["Name","Email","Phone","Skills","LinkedIn Profile URL"]:
            count = sum(1 for r in records if r.get(field))
            pct   = count * 100 // total
            bar   = "█" * (pct // 10)
            print(f"    {field:<25} {count:>3}/{total} {bar}")
        hi = sum(1 for r in records if r.get("Data Confidence")=="HIGH")
        md = sum(1 for r in records if r.get("Data Confidence")=="MEDIUM")
        print(f"    Confidence: {hi} HIGH | {md} MEDIUM")
    print(f"{'='*60}\n")


# ─────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(
        description="Resume Scraper v5 — Real Working Sources",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --cities Mumbai              # scrape one city
  python main.py --cities Mumbai Delhi Pune   # multiple cities
  python main.py --status                     # see progress
  python main.py --sources                    # active sources
  python main.py --verify                     # quality report
  python main.py --list-cities               # all cities
  python main.py --export-only               # rebuild Excel
  python main.py --reset-city Mumbai         # re-scrape city
        """
    )
    p.add_argument("--cities",      nargs="+", metavar="CITY")
    p.add_argument("--status",      action="store_true")
    p.add_argument("--sources",     action="store_true")
    p.add_argument("--list-cities", action="store_true")
    p.add_argument("--export-only", action="store_true")
    p.add_argument("--verify",      action="store_true")
    p.add_argument("--reset-city",  metavar="CITY")
    return p.parse_args()


# ─────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────

def main():
    args     = parse_args()
    all_data = load_progress()

    if args.list_cities:
        t2 = [c for c in TARGET_CITIES if c not in TIER_1_CITIES]
        print(f"\n  TIER 1 ({len(TIER_1_CITIES)}): {', '.join(TIER_1_CITIES)}")
        print(f"  TIER 2 ({len(t2)}): {', '.join(t2)}\n")
        return

    if args.status:      show_status(all_data);  return
    if args.sources:     show_sources();          return
    if args.verify:      verify_quality(all_data); return

    if args.reset_city:
        city = next((c for c in TARGET_CITIES if c.lower()==args.reset_city.lower()), None)
        if city and city in all_data:
            del all_data[city]
            save_progress(all_data)
            print(f"✅ Reset {city}")
        return

    if args.export_only:
        if all_data:
            all_data = deduplicate_city_data(all_data)
            export_to_excel(all_data)
            print(f"✅ Excel: {EXCEL_OUTPUT_FILE}")
        else:
            print("No data yet — scrape cities first")
        return

    if not args.cities:
        show_sources()
        print("⚠️  Specify cities:  python main.py --cities Mumbai")
        print("📋 All cities:      python main.py --list-cities\n")
        return

    # Match cities case-insensitively
    cities = []
    for c in args.cities:
        match = next((t for t in TARGET_CITIES if t.lower()==c.lower()), None)
        if match:
            if match in all_data:
                print(f"⚠️  {match} already scraped ({len(all_data[match])} records) — use --reset-city {match} to redo")
            else:
                cities.append(match)
        else:
            print(f"⚠️  '{c}' not found — run --list-cities")

    if not cities:
        return

    show_sources()
    total_new = 0

    for city in cities:
        records = scrape_city(city)
        if records:
            all_data[city] = records
            total_new     += len(records)
            save_progress(all_data)
        time.sleep(3)

    # Final dedup + export
    if all_data:
        all_data = deduplicate_city_data(all_data)
        export_to_excel(all_data)

    total = sum(len(v) for v in all_data.values())
    print(f"\n{'='*55}")
    print(f"  ✅ Done!")
    print(f"  New records added:  {total_new}")
    print(f"  Total across all:   {total} in {len(all_data)} cities")
    print(f"  Remaining cities:   {len(TARGET_CITIES)-len(all_data)}")
    print(f"\n  📊 Excel:   {EXCEL_OUTPUT_FILE}")
    print(f"  🌐 Website: python webapp/server.py → http://localhost:5000")
    print(f"  📋 Quality: python main.py --verify")
    print(f"{'='*55}\n")


if __name__ == "__main__":
    main()
