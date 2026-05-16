"""
===================================================
  NLP-ENHANCED PARSER (Report Sections 6.5 + 6.6)
===================================================
Major upgrade from regex-only to NLP-based extraction.

IMPROVEMENTS:
  ✓ spaCy NER for name extraction (section 6.5)
  ✓ Tesseract OCR for scanned PDFs (section 6.6)
  ✓ Semantic skill extraction
  ✓ Better experience normalization
  ✓ Candidate entity validation
  ✓ Falls back to regex if spaCy/OCR not installed

INSTALL FOR FULL NLP:
  pip install spacy
  python -m spacy download en_core_web_sm

INSTALL FOR OCR:
  pip install pytesseract pillow
  Install Tesseract:
    Windows: https://github.com/UB-Mannheim/tesseract/wiki
    Linux:   sudo apt install tesseract-ocr
    Mac:     brew install tesseract
"""

import re
import os
from typing import Dict, List, Optional, Tuple

from config.settings import (
    SALES_SKILLS_KEYWORDS, INDUSTRY_KEYWORDS,
    ENABLE_NLP_PARSING, ENABLE_OCR,
)
from src.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────
# OPTIONAL IMPORTS — graceful fallback if not installed
# ─────────────────────────────────────────────────

# spaCy NLP
NLP = None
if ENABLE_NLP_PARSING:
    try:
        import spacy
        NLP = spacy.load("en_core_web_sm")
        logger.info("✅ spaCy NLP loaded (better name extraction active)")
    except Exception:
        logger.info("⚪ spaCy not installed — using regex fallback")
        logger.info("   To enable: pip install spacy && python -m spacy download en_core_web_sm")

# OCR support
OCR_AVAILABLE = False
if ENABLE_OCR:
    try:
        import pytesseract
        from PIL import Image
        pytesseract.get_tesseract_version()
        OCR_AVAILABLE = True
        logger.info("✅ Tesseract OCR loaded (scanned PDF support active)")
    except Exception:
        logger.info("⚪ Tesseract not installed — scanned PDFs will be skipped")
        logger.info("   To enable: pip install pytesseract pillow + install Tesseract")

# ─────────────────────────────────────────────────
# REGEX PATTERNS (used when spaCy not available)
# ─────────────────────────────────────────────────

EMAIL_RE      = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE      = re.compile(r"(?:\+91[\s\-]?|0)?[6-9]\d{9}")
LINKEDIN_RE   = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+")
EXPERIENCE_RE = re.compile(
    r"(\d+)[\+\-]?\s*(?:to\s*\d+\s*)?years?\s*(?:of\s*)?(?:experience|exp\.?)?",
    re.IGNORECASE
)
COMPANY_RE = re.compile(
    r"(?:at|with|for|@|worked at|employed at|company\s*:)\s+"
    r"([A-Z][a-zA-Z\s&\.]{2,35}"
    r"(?:Ltd|Pvt|Inc|Corp|Solutions|Technologies|Services|Consulting|India)?)",
    re.IGNORECASE
)

EDUCATION_KEYWORDS = [
    "MBA","B.Tech","B.E.","BBA","B.Com","M.Com","BCA","MCA",
    "B.Sc","M.Sc","PGDM","M.Tech","Ph.D","Diploma","Bachelor",
    "Master","Graduate","Post Graduate","PGPM","Executive MBA",
]

# Indian name patterns (first names common in sales profiles)
INDIAN_NAME_RE = re.compile(
    r"^([A-Z][a-z]{1,15})\s+([A-Z][a-z]{1,15})(?:\s+([A-Z][a-z]{1,15}))?$"
)


# ─────────────────────────────────────────────────
# TEXT EXTRACTION
# ─────────────────────────────────────────────────

def extract_text_from_pdf(filepath: str) -> str:
    """
    Extract text from PDF. Tries text extraction first,
    falls back to OCR for scanned/image PDFs (section 6.6).
    """
    text = ""

    # Step 1: Try PyMuPDF text extraction
    try:
        import fitz
        doc = fitz.open(filepath)
        for page in doc:
            text += page.get_text()
        doc.close()
    except Exception as e:
        logger.debug(f"PyMuPDF error: {e}")

    # Step 2: If text is too sparse, try OCR (scanned PDF)
    if len(text.strip()) < 100 and OCR_AVAILABLE:
        logger.debug(f"Sparse text ({len(text)} chars) — attempting OCR")
        text = extract_text_via_ocr(filepath)

    return text


def extract_text_via_ocr(filepath: str) -> str:
    """
    Extract text from image-based PDF using Tesseract OCR.
    Handles scanned resumes and multi-column layouts (section 6.6).

    Args:
        filepath: Path to PDF or image file.

    Returns:
        Extracted text string.
    """
    if not OCR_AVAILABLE:
        return ""

    import pytesseract
    from PIL import Image

    text = ""
    try:
        import fitz
        doc = fitz.open(filepath)
        for page_num in range(min(len(doc), 4)):   # OCR max 4 pages
            page   = doc[page_num]
            pix    = page.get_pixmap(dpi=200)       # High DPI for better OCR
            img    = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            # psm 6 = uniform block of text, good for resumes
            page_text = pytesseract.image_to_string(img, config="--psm 6")
            text      += page_text + "\n"
        doc.close()
        logger.debug(f"OCR extracted {len(text)} chars")
    except Exception as e:
        logger.debug(f"OCR error: {e}")

    return text


def extract_text_from_docx(filepath: str) -> str:
    """Extract text from DOCX file."""
    try:
        from docx import Document
        doc  = Document(filepath)
        text = "\n".join(p.text for p in doc.paragraphs)
        # Also extract tables (skills often in table format)
        for table in doc.tables:
            for row in table.rows:
                text += " ".join(cell.text for cell in row.cells) + "\n"
        return text
    except Exception as e:
        logger.debug(f"DOCX error: {e}")
        return ""


def extract_text_from_file(filepath: str) -> str:
    """Route to correct extractor based on file extension."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    elif ext == ".docx":
        return extract_text_from_docx(filepath)
    elif ext == ".doc":
        try:
            with open(filepath, "rb") as f:
                raw  = f.read()
            text = re.sub(rb"[^\x20-\x7E\n\r\t]", b" ", raw)
            return text.decode("ascii", errors="ignore")
        except Exception:
            return ""
    else:
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception:
            return ""


# ─────────────────────────────────────────────────
# FIELD EXTRACTORS — NLP-enhanced
# ─────────────────────────────────────────────────

def extract_name_nlp(text: str, title: str = "") -> str:
    """
    Extract candidate name using spaCy NER when available,
    falling back to pattern matching.

    NLP improvement (section 6.5):
    spaCy's PERSON entity is much more accurate than
    regex for identifying actual human names vs
    section headers or document titles.
    """
    # ── Method 1: spaCy NER (best accuracy) ──
    if NLP:
        try:
            # Only process first 500 chars (name is near the top)
            doc = NLP(text[:500])
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    name = ent.text.strip()
                    # Validate: 2-4 words, not a heading
                    words = name.split()
                    if 2 <= len(words) <= 4 and len(name) > 5:
                        return name
        except Exception as e:
            logger.debug(f"spaCy NER error: {e}")

    # ── Method 2: Extract from search result title ──
    if title:
        # LinkedIn titles: "Rahul Sharma - Sales Executive at XYZ | LinkedIn"
        for sep in [" - ", " | ", " – ", " · ", " — "]:
            if sep in title:
                candidate = title.split(sep)[0].strip()
                words = candidate.split()
                if (2 <= len(words) <= 4 and
                    all(w[0].isupper() for w in words if w) and
                    not any(kw in candidate.lower() for kw in
                           ["resume","cv","download","template","sales","executive"])):
                    return candidate

    # ── Method 3: Look for name in first few lines ──
    lines = [l.strip() for l in text.split("\n")[:15] if l.strip()]
    for line in lines:
        # Match Indian name pattern: 2-3 capitalised words
        if INDIAN_NAME_RE.match(line) and len(line) < 50:
            # Reject if it's a section header
            if not any(kw in line.lower() for kw in
                      ["resume","curriculum","vitae","profile","objective","summary"]):
                return line

    return ""


def extract_email(text: str) -> str:
    """Extract email address from text."""
    match = EMAIL_RE.search(text)
    return match.group(0).lower() if match else ""


def extract_phone(text: str) -> str:
    """Extract Indian mobile number from text."""
    match = PHONE_RE.search(text)
    if match:
        return re.sub(r"[\s\-]", "", match.group(0))
    return ""


def extract_linkedin_url(text: str, source_url: str = "") -> str:
    """Extract LinkedIn profile URL."""
    match = LINKEDIN_RE.search(text)
    if match:
        url = match.group(0)
        return url if url.startswith("http") else "https://" + url
    if "linkedin.com/in/" in source_url:
        return source_url
    return ""


def extract_experience_text(text: str) -> str:
    """Extract experience phrase from text."""
    match = EXPERIENCE_RE.search(text)
    return match.group(0).strip() if match else ""


def extract_years_of_experience(text: str) -> Optional[int]:
    """Extract numeric years of experience."""
    match = EXPERIENCE_RE.search(text)
    return int(match.group(1)) if match else None


def extract_skills_nlp(text: str) -> str:
    """
    Extract skills using keyword matching + optional spaCy.
    Semantic extraction via spaCy noun chunks (section 6.5).
    """
    text_lower = text.lower()
    found = [skill for skill in SALES_SKILLS_KEYWORDS
             if skill.lower() in text_lower]

    # With spaCy: also extract noun phrases near skill-related verbs
    if NLP and len(found) < 3:
        try:
            doc = NLP(text[:2000])
            for chunk in doc.noun_chunks:
                chunk_text = chunk.text.strip()
                if (2 <= len(chunk_text.split()) <= 4 and
                    chunk_text not in found and
                    any(kw in chunk_text.lower() for kw in
                       ["sales","crm","management","development","marketing"])):
                    found.append(chunk_text)
        except Exception:
            pass

    return ", ".join(dict.fromkeys(found))   # Deduplicate, preserve order


def extract_industry(text: str) -> str:
    """Classify which industry the candidate worked in."""
    text_lower = text.lower()
    matched = [industry for industry, keywords in INDUSTRY_KEYWORDS.items()
               if any(kw in text_lower for kw in keywords)]
    return ", ".join(matched) if matched else ""


def extract_education(text: str) -> str:
    """Find education qualifications in text."""
    found  = [deg for deg in EDUCATION_KEYWORDS if deg.lower() in text.lower()]
    unique = list(dict.fromkeys(found))
    return ", ".join(unique[:4])   # Max 4 degrees


def extract_companies(text: str) -> str:
    """Extract company names from text."""
    matches   = COMPANY_RE.findall(text)
    companies = list(dict.fromkeys([m.strip() for m in matches]))[:5]
    return ", ".join(companies)


def get_extraction_method() -> str:
    """Return which extraction methods are active."""
    methods = ["regex"]
    if NLP: methods.append("spaCy-NER")
    if OCR_AVAILABLE: methods.append("OCR")
    return "+".join(methods)


# ─────────────────────────────────────────────────
# MAIN PARSE FUNCTIONS
# ─────────────────────────────────────────────────

def parse_search_result(result: Dict) -> Dict:
    """
    Parse a search result dict into structured resume fields.
    Used for results where we only have title + snippet.
    """
    title   = result.get("title", "")
    snippet = result.get("snippet", "")
    url     = result.get("link", "")
    city    = result.get("city", "")
    text    = f"{title}\n{snippet}"

    return {
        "Name":                          extract_name_nlp(text, title),
        "Email":                         extract_email(text),
        "Phone":                         extract_phone(text),
        "City":                          city,
        "Tier":                          "",
        "Skills":                        extract_skills_nlp(text),
        "Experience":                    extract_experience_text(text),
        "Worked in Which Industry Type": extract_industry(text),
        "Education":                     extract_education(text),
        "Companies":                     extract_companies(text),
        "Years of Experience":           extract_years_of_experience(text) or "",
        "Source of Resume":              result.get("source_type", "Web Search"),
        "LinkedIn Profile URL":          extract_linkedin_url(text, url),
        "Resume File":                   "",
        "Profile URL":                   url,
        "Data Confidence":               "",
        "Validation Score":              "",
        "Extraction Method":             get_extraction_method(),
    }


def parse_resume_file(filepath: str, city: str, source_url: str = "") -> Optional[Dict]:
    """
    Parse a downloaded resume file into structured fields.
    Includes OCR fallback for scanned PDFs.

    Args:
        filepath:   Path to downloaded file.
        city:       City this resume was found for.
        source_url: Original URL the file came from.

    Returns:
        Structured record dict, or None if extraction failed.
    """
    logger.debug(f"Parsing: {os.path.basename(filepath)}")
    text = extract_text_from_file(filepath)

    if not text or len(text.strip()) < 50:
        logger.debug(f"No text extracted from {filepath}")
        return None

    return {
        "Name":                          extract_name_nlp(text),
        "Email":                         extract_email(text),
        "Phone":                         extract_phone(text),
        "City":                          city,
        "Tier":                          "",
        "Skills":                        extract_skills_nlp(text),
        "Experience":                    extract_experience_text(text),
        "Worked in Which Industry Type": extract_industry(text),
        "Education":                     extract_education(text),
        "Companies":                     extract_companies(text),
        "Years of Experience":           extract_years_of_experience(text) or "",
        "Source of Resume":              f"Downloaded ({os.path.splitext(filepath)[1].upper()})",
        "LinkedIn Profile URL":          extract_linkedin_url(text, source_url),
        "Resume File":                   os.path.basename(filepath),
        "Profile URL":                   source_url,
        "Data Confidence":               "",
        "Validation Score":              "",
        "Extraction Method":             get_extraction_method(),
    }
