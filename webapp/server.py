"""
===================================================
  WEB SERVER — Flask Dashboard (Updated)
===================================================
Serves the resume viewer website locally.
Updated to handle 42 cities + Tier 1/2 grouping
+ real data confidence scores + live progress view.

HOW TO RUN:
  python webapp/server.py
  Open: http://localhost:5000
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify, send_file, render_template, request
import pandas as pd
from io import BytesIO

from config.settings import (
    EXCEL_OUTPUT_FILE, TARGET_CITIES,
    TIER_1_CITIES, TIER_2_CITIES, PROGRESS_FILE
)

app = Flask(__name__, template_folder="templates", static_folder="static")

# ─────────────────────────────────────────────────────────
# DATA LOADER
# ─────────────────────────────────────────────────────────

def load_all_data():
    """
    Load city data from progress.json (real scraped data)
    OR from Excel if progress file doesn't exist.
    Returns dict: city → list of records.
    """
    # Prefer progress.json (real scraped data, most up to date)
    prog_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        PROGRESS_FILE
    )
    if os.path.exists(prog_path):
        with open(prog_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"✅ Loaded {len(data)} cities from progress.json (real data)")
        return data

    # Fallback: load from Excel
    excel_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        EXCEL_OUTPUT_FILE
    )
    if os.path.exists(excel_path):
        city_data = {}
        try:
            xl = pd.ExcelFile(excel_path)
            for sheet in xl.sheet_names:
                if sheet in ("Summary", "Overview"):
                    continue
                df = xl.parse(sheet).fillna("")
                city_data[sheet] = df.to_dict(orient="records")
            print(f"✅ Loaded {len(city_data)} cities from Excel")
        except Exception as e:
            print(f"❌ Error loading Excel: {e}")
        return city_data

    print("⚠️  No data found. Run: python main.py --cities Mumbai")
    return {}


CITY_DATA  = load_all_data()
EXCEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    EXCEL_OUTPUT_FILE
)


# ─────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/cities")
def get_cities():
    """Return all cities with tier info — scraped and pending."""
    scraped = list(CITY_DATA.keys())
    all_cities = []
    for city in TARGET_CITIES:
        all_cities.append({
            "name":    city,
            "tier":    "Tier 1" if city in TIER_1_CITIES else "Tier 2",
            "scraped": city in scraped,
            "count":   len(CITY_DATA.get(city, [])),
        })
    return jsonify({"cities": all_cities})


@app.route("/api/summary")
def get_summary():
    """Return summary stats for all scraped cities."""
    summary = []
    for city, records in CITY_DATA.items():
        industries = set()
        total_exp  = 0
        exp_count  = 0
        high_conf  = 0

        for r in records:
            ind = r.get("Worked in Which Industry Type", "")
            if ind:
                for i in str(ind).split(","):
                    industries.add(i.strip())
            try:
                yoe = int(r.get("Years of Experience", 0) or 0)
                total_exp += yoe
                exp_count += 1
            except:
                pass
            if r.get("Data Confidence") == "HIGH":
                high_conf += 1

        summary.append({
            "city":       city,
            "tier":       "Tier 1" if city in TIER_1_CITIES else "Tier 2",
            "total":      len(records),
            "industries": len(industries),
            "avg_exp":    round(total_exp / exp_count, 1) if exp_count else 0,
            "high_conf":  high_conf,
        })

    # Sort: Tier 1 first, then by count descending
    summary.sort(key=lambda x: (0 if x["tier"]=="Tier 1" else 1, -x["total"]))
    return jsonify({"summary": summary})


@app.route("/api/progress")
def get_progress():
    """Return progress: how many cities scraped vs total."""
    scraped = len(CITY_DATA)
    total   = len(TARGET_CITIES)
    records = sum(len(v) for v in CITY_DATA.values())
    pending = [c for c in TARGET_CITIES if c not in CITY_DATA]
    return jsonify({
        "scraped_cities": scraped,
        "total_cities":   total,
        "total_records":  records,
        "pending_cities": pending,
        "percent":        round(scraped / total * 100) if total else 0,
    })


@app.route("/api/city/<city_name>")
def get_city_data(city_name):
    """Return records for a city with optional filtering."""
    records  = list(CITY_DATA.get(city_name, []))
    search   = request.args.get("search",   "").lower()
    industry = request.args.get("industry", "")
    min_exp  = request.args.get("min_exp",  "")
    max_exp  = request.args.get("max_exp",  "")
    conf     = request.args.get("confidence", "")

    if search:
        records = [r for r in records if search in str(r).lower()]
    if industry:
        records = [r for r in records if industry.lower() in
                   str(r.get("Worked in Which Industry Type","")).lower()]
    if min_exp:
        try:
            records = [r for r in records if
                       int(r.get("Years of Experience",0) or 0) >= int(min_exp)]
        except: pass
    if max_exp:
        try:
            records = [r for r in records if
                       int(r.get("Years of Experience",99) or 99) <= int(max_exp)]
        except: pass
    if conf:
        records = [r for r in records if r.get("Data Confidence","") == conf]

    return jsonify({"city": city_name, "count": len(records), "records": records})


@app.route("/api/download/excel")
def download_excel():
    if not os.path.exists(EXCEL_PATH):
        return jsonify({"error": "Excel not found — run python main.py first"}), 404
    return send_file(EXCEL_PATH, as_attachment=True,
                     download_name="Commission_Sales_Executives.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/api/download/city/<city_name>")
def download_city_excel(city_name):
    records = CITY_DATA.get(city_name, [])
    if not records:
        return jsonify({"error": f"No data for {city_name}"}), 404
    df     = pd.DataFrame(records)
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=city_name[:31], index=False)
    output.seek(0)
    return send_file(output, as_attachment=True,
                     download_name=f"Resumes_{city_name}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/api/reload")
def reload_data():
    """Reload data from disk (call after new scraping run)."""
    global CITY_DATA
    CITY_DATA = load_all_data()
    total = sum(len(v) for v in CITY_DATA.values())
    return jsonify({"message": "Data reloaded", "cities": len(CITY_DATA), "records": total})


if __name__ == "__main__":
    total = sum(len(v) for v in CITY_DATA.values())
    print(f"\n{'='*50}")
    print(f"  📊 RESUME DASHBOARD")
    print(f"{'='*50}")
    print(f"  Cities with data: {len(CITY_DATA)} / {len(TARGET_CITIES)}")
    print(f"  Total real records: {total}")
    print(f"\n  🌐 Open: http://localhost:5000")
    print(f"{'='*50}\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
