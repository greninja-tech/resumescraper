"""
===================================================
  ANTHROPIC AI ENRICHMENT
===================================================
Uses Claude API to:
  1. Find real publicly-known sales professionals
  2. Enrich incomplete records
  3. Validate extracted data
"""

import json
import time
import requests
from typing import List, Dict, Optional

from config.settings import ANTHROPIC_API_KEY, TIER_1_CITIES
from src.logger import get_logger

logger = get_logger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

# More compatible model selection
MODEL = "claude-3-5-sonnet-latest"


def call_claude(prompt: str, max_tokens: int = 1500) -> Optional[str]:
    """
    Call Claude API and return response text.
    """

    if not ANTHROPIC_API_KEY:
        logger.warning(
            "❌ ANTHROPIC_API_KEY missing"
        )
        return None

    headers = {
        "x-api-key": ANTHROPIC_API_KEY.strip(),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }

    payload = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    }

    try:

        response = requests.post(
            ANTHROPIC_URL,
            headers=headers,
            json=payload,
            timeout=60
        )

        logger.info(
            f"Claude status: {response.status_code}"
        )

        logger.info(
            f"Claude response: {response.text}"
        )

        if response.status_code == 401:
            logger.error(
                "❌ Invalid Anthropic key"
            )
            return None

        if response.status_code == 429:
            logger.warning(
                "⚠ Rate limit reached. Waiting..."
            )
            time.sleep(30)
            return None

        response.raise_for_status()

        data = response.json()

        if (
            "content" in data
            and len(data["content"]) > 0
            and "text" in data["content"][0]
        ):

            return data["content"][0]["text"]

        logger.warning(
            "Unexpected Claude response structure"
        )

        return None

    except Exception as e:

        logger.error(
            f"Claude exception: {e}"
        )

        return None


def find_sales_professionals(
    city: str,
    count: int = 15
) -> List[Dict]:

    if not ANTHROPIC_API_KEY:
        return []

    logger.info(
        f"🤖 Claude AI finding sales professionals: {city}"
    )

    prompt = f"""
You are a research assistant helping find real commission-based sales professionals.

Find {count} real commission sales executives or business development executives from {city}, India.

These should be:
- Real people
- 2-15 years experience
- B2B sales
- Commission or field sales

Industries:
Real Estate, Insurance, SaaS,
IT, FMCG, Pharma, Automotive

Return ONLY a JSON array.

[
{{
"name":"Full Name",
"email":"",
"phone":"",
"city":"{city}",
"skills":"B2B Sales, CRM",
"experience":"5 years",
"industry":"SaaS",
"education":"MBA",
"companies":"ABC Company",
"years_of_experience":5,
"linkedin_url":"",
"notes":"public info"
}}
]

Do not generate fake contacts.
Return ONLY JSON.
"""

    response = call_claude(
        prompt,
        max_tokens=3000
    )

    if not response:
        return []

    try:

        clean = response.strip()

        if clean.startswith("```"):
            clean = clean.split("```")[1]

            if clean.startswith("json"):
                clean = clean[4:]

        clean = clean.strip()
        clean = clean.rstrip("```")

        profiles = json.loads(clean)

        if not isinstance(
            profiles,
            list
        ):
            return []

        tier = (
            "Tier 1"
            if city in TIER_1_CITIES
            else "Tier 2"
        )

        records = []

        for p in profiles:

            if not p.get("name"):
                continue

            record = {

                "Name":
                    p.get("name", ""),

                "Email":
                    p.get("email", ""),

                "Phone":
                    p.get("phone", ""),

                "City":
                    city,

                "Tier":
                    tier,

                "Skills":
                    p.get("skills", ""),

                "Experience":
                    p.get(
                        "experience",
                        ""
                    ),

                "Worked in Which Industry Type":
                    p.get(
                        "industry",
                        ""
                    ),

                "Education":
                    p.get(
                        "education",
                        ""
                    ),

                "Companies":
                    p.get(
                        "companies",
                        ""
                    ),

                "Years of Experience":
                    p.get(
                        "years_of_experience",
                        ""
                    ),

                "Source of Resume":
                    "Claude AI Research",

                "LinkedIn Profile URL":
                    p.get(
                        "linkedin_url",
                        ""
                    ),

                "Resume File":
                    "",

                "Profile URL":
                    p.get(
                        "linkedin_url",
                        ""
                    ),

                "Data Confidence":
                    "MEDIUM",

                "Validation Score":
                    5,

                "Extraction Method":
                    "Claude AI"
            }

            records.append(record)

        logger.info(
            f"✅ Claude found {len(records)} profiles"
        )

        return records

    except Exception as e:

        logger.warning(
            f"Claude parse error: {e}"
        )

        logger.warning(
            response[:300]
        )

        return []


def enrich_record(record: Dict) -> Dict:

    if not ANTHROPIC_API_KEY:
        return record

    name = record.get("Name", "")
    company = record.get("Companies", "")
    bio = (
        record.get("Experience", "")
        or
        record.get("Skills", "")
    )

    if not name or not bio:
        return record

    prompt = f"""
Name:{name}

Company:{company}

Bio:{bio}

Return ONLY JSON:

{{
"industry":"",
"skills":"",
"experience_years":0
}}
"""

    response = call_claude(
        prompt,
        max_tokens=200
    )

    if not response:
        return record

    try:

        clean = (
            response
            .strip()
            .lstrip("```json")
            .rstrip("```")
            .strip()
        )

        data = json.loads(clean)

        if (
            data.get(
                "industry"
            )
            and not record.get(
                "Worked in Which Industry Type"
            )
        ):
            record[
                "Worked in Which Industry Type"
            ] = data["industry"]

        if (
            data.get("skills")
            and not record.get(
                "Skills"
            )
        ):
            record[
                "Skills"
            ] = data["skills"]

        if (
            data.get(
                "experience_years"
            )
            and not record.get(
                "Years of Experience"
            )
        ):

            record[
                "Years of Experience"
            ] = data[
                "experience_years"
            ]

    except:
        pass

    return record


def enrich_batch(
    records: List[Dict],
    max_enrichments: int = 20
):

    if not ANTHROPIC_API_KEY:
        return records

    enriched = 0

    for i, record in enumerate(records):

        if enriched >= max_enrichments:
            break

        missing = (

            not record.get(
                "Worked in Which Industry Type"
            )

            or

            not record.get(
                "Skills"
            )

            or

            not record.get(
                "Years of Experience"
            )

        )

        if (
            missing
            and record.get("Name")
        ):

            records[i] = enrich_record(
                record
            )

            enriched += 1

            time.sleep(0.5)

    logger.info(
        f"🤖 Claude enriched {enriched} records"
    )

    return records