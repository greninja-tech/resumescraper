"""
===================================================
  CONFIGURATION v5 — Resume Scraper
===================================================
WHAT ACTUALLY WORKS (confirmed by network testing):
  ✅ GitHub.com web scraping  — works perfectly
  ✅ Anthropic API            — works with your key
  ✅ Bing API                 — works with free key
  ✅ SerpAPI                  — works with free key

WHAT IS BLOCKED IN THIS ENVIRONMENT:
  ❌ Google.com direct scraping
  ❌ Scribd, SlideShare
  ❌ DuckDuckGo
  ❌ Naukri, LinkedIn direct

═══════════════════════════════════════════════
  HOW TO CONFIGURE (step by step)
═══════════════════════════════════════════════

── STEP 1: Anthropic API Key (REQUIRED for AI enrichment)
   → You already have this if you use Claude!
   → Go to: https://console.anthropic.com/settings/keys
   → Click "Create Key" → Copy it
   → Paste below as ANTHROPIC_API_KEY
   → Free credits available on new accounts

── STEP 2: GitHub Token (FREE, no card — RECOMMENDED)
   → Go to: https://github.com/settings/tokens?type=beta
   → Click "Generate new token"
   → Name: resume-scraper
   → Expiration: 90 days
   → Repository access: Public repositories (read-only)
   → Permissions: Metadata = Read-only, everything else = No access
   → Click Generate → Copy the token (shown only once!)
   → Paste below as GITHUB_TOKEN

── STEP 3: Bing Search API (FREE 1000/month, no card)
   → Go to: https://portal.azure.com
   → Search "Bing Search v7" → Create
   → Pricing tier: F1 (Free)
   → After creation → Keys and Endpoint → Copy Key 1
   → Paste below as BING_API_KEY

── STEP 4: SerpAPI (FREE 100 searches/month, no card)
   → Go to: https://serpapi.com/users/sign_up
   → Sign up with email → no card needed for free tier
   → Dashboard → Your API Key → Copy
   → Paste below as SERP_API_KEY
   → pip install google-search-results

── MINIMUM TO RUN (zero keys):
   python main.py --cities Mumbai
   GitHub scraping works with NO token (just slower)
"""

# ══════════════════════════════════════════════
# API KEYS
# ══════════════════════════════════════════════

import os
from dotenv import load_dotenv

# Load variables from .env
load_dotenv()

# Anthropic API — for AI-powered data enrichment
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# GitHub token — for higher GitHub API limits
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

# Bing Search API
BING_API_KEY = os.getenv("BING_API_KEY")

# SerpAPI
SERP_API_KEY = os.getenv("SERP_API_KEY")

# Hunter.io
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY")

ENABLE_NLP_PARSING=True

ENABLE_OCR=True

# ══════════════════════════════════════════════
# CITIES
# ══════════════════════════════════════════════
TARGET_CITIES = [
    # Tier 1
    "Mumbai","Delhi","Bengaluru","Hyderabad",
    "Ahmedabad","Chennai","Kolkata","Pune",
    # Tier 2
    "Jaipur","Surat","Lucknow","Kanpur","Nagpur",
    "Indore","Bhopal","Visakhapatnam","Patna",
    "Vadodara","Ludhiana","Nashik","Rajkot",
    "Varanasi","Aurangabad","Amritsar","Navi Mumbai",
    "Ranchi","Coimbatore","Gwalior","Vijayawada",
    "Jodhpur","Madurai","Raipur","Kochi",
    "Chandigarh","Gurgaon","Noida","Udaipur",
    "Bhubaneswar","Mysore","Mangalore",
]

TIER_1_CITIES = [
    "Mumbai","Delhi","Bengaluru","Hyderabad",
    "Ahmedabad","Chennai","Kolkata","Pune"
]
TIER_2_CITIES = [c for c in TARGET_CITIES if c not in TIER_1_CITIES]

# ══════════════════════════════════════════════
# SEARCH QUERIES FOR GITHUB
# ══════════════════════════════════════════════
GITHUB_SEARCH_QUERIES = [
    "sales executive {city} location:{city}",
    "business development {city} location:{city}",
    "B2B sales {city}",
    "commission sales {city}",
    "sales manager {city} location:{city}",
    "account manager {city} location:{city}",
    "field sales {city}",
]

# ══════════════════════════════════════════════
# GOOGLE DORK TEMPLATES (for SerpAPI/Bing)
# ══════════════════════════════════════════════
DORK_TEMPLATES = [
    'site:linkedin.com/in "{city}" "commission sales" "B2B"',
    'site:linkedin.com/in "{city}" "business development" "years experience"',
    'site:drive.google.com "{city}" "sales executive" resume filetype:pdf',
    'intitle:resume "{city}" "sales executive" "years experience" filetype:pdf',
    'intitle:resume "{city}" "business development" filetype:pdf',
    '"{city}" "commission based sales" "B2B" resume filetype:pdf',
    'site:scribd.com "{city}" "sales executive" resume',
    '"{city}" "commission sales executive" "years" resume',
]

# ══════════════════════════════════════════════
# VALIDATION
# ══════════════════════════════════════════════
REJECT_KEYWORDS = [
    "job description","jd for","we are hiring","hiring for",
    "resume template","cv template","sample resume","example cv",
    "textbook","chapter","thesis","research paper",
    "docx viewer","resume builder","download template",
]
RESUME_REQUIRED_SIGNALS = [
    "experience","skills","education","objective","summary",
    "employment","work history","qualification","achievements",
]
VALIDATION_MIN_SCORE     = 2   # Relaxed — snippets are short
MIN_EXPERIENCE_YEARS     = 2
MAX_EXPERIENCE_YEARS     = 15
CONFIDENCE_HIGH_THRESHOLD   = 7
CONFIDENCE_MEDIUM_THRESHOLD = 4

# ══════════════════════════════════════════════
# PERFORMANCE
# ══════════════════════════════════════════════
REQUEST_DELAY_SECONDS  = 2
GITHUB_DELAY_SECONDS   = 1
RESUMES_PER_CITY       = 10
ASYNC_MAX_CONCURRENT   = 5
MAX_PAGES_PER_QUERY    = 5

# ══════════════════════════════════════════════
# OUTPUT
# ══════════════════════════════════════════════
OUTPUT_DIR        = "output"
RESUMES_DIR       = "output/resumes"
EXCEL_OUTPUT_FILE = "output/Commission_Sales_Executives.xlsx"
LOG_FILE          = "output/scraper.log"
PROGRESS_FILE     = "output/progress.json"
REJECTED_LOG_FILE = "output/rejected_records.json"

EXCEL_HEADERS = [
    "Name","Email","Phone","City","Tier",
    "Skills","Experience","Worked in Which Industry Type",
    "Education","Companies","Years of Experience",
    "Source of Resume","LinkedIn Profile URL",
    "Resume File","Profile URL","Data Confidence",
    "Validation Score","Extraction Method",
]

# ══════════════════════════════════════════════
# SKILLS & INDUSTRIES
# ══════════════════════════════════════════════
SALES_SKILLS_KEYWORDS = [
    "B2B Sales","B2C Sales","Lead Generation","Cold Calling",
    "CRM","Salesforce","HubSpot","Zoho CRM","Pipeline Management",
    "Client Acquisition","Account Management","Negotiation",
    "Business Development","Revenue Growth","Target Achievement",
    "Field Sales","Inside Sales","Key Account Management",
    "Channel Sales","Distribution","Dealer Network",
    "SaaS Sales","Product Demo","Proposal Writing",
    "Market Research","Competitor Analysis","Go-to-Market",
    "MS Office","PowerPoint","Presentation Skills",
    "Territory Management","Upselling","Cross-selling",
]

INDUSTRY_KEYWORDS = {
    "Real Estate":   ["real estate","property","realty","builder","housing"],
    "Insurance":     ["insurance","lic","bajaj allianz","hdfc life","policy"],
    "SaaS/IT":       ["saas","software","it sales","cloud","erp","tech sales"],
    "FMCG":          ["fmcg","consumer goods","distribution","retail"],
    "Automotive":    ["automobile","automotive","car sales","vehicle"],
    "Manufacturing": ["manufacturing","industrial","oem"],
    "Pharma":        ["pharma","pharmaceutical","medical devices"],
    "Consulting":    ["consulting","advisory","management consulting"],
    "Financial":     ["banking","financial services","fintech","nbfc"],
    "Telecom":       ["telecom","telecommunications","jio","airtel"],
    "EdTech":        ["edtech","education","e-learning"],
    "Logistics":     ["logistics","supply chain","freight","courier"],
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
