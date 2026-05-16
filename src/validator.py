"""
===================================================
  RESUME VALIDATOR (Report Section 6.4 — Highest Priority)
===================================================
Validates whether a document/text is an ACTUAL resume
vs a template, job description, academic paper, etc.

This is the most important fix from the review.
Previously the system accepted ANY PDF/DOC — now
every document passes through this validation gate.

WHAT IT REJECTS:
  ✗ Resume templates ("Sample Resume", "CV Template")
  ✗ Job descriptions ("We are hiring", "JD for")
  ✗ Academic papers (thesis, research, textbook)
  ✗ DOCX viewers / resume builders
  ✗ Documents with no personal information signals
  ✗ Documents too short to be a real resume

WHAT IT ACCEPTS:
  ✓ Documents with real name + contact + experience
  ✓ Documents with skills + employment history
  ✓ Documents with education + work details
  ✓ Documents mentioning years of experience

HOW SCORING WORKS:
  Each positive signal adds points.
  Each negative signal (red flag) subtracts points.
  Only documents scoring >= VALIDATION_MIN_SCORE pass.
"""

import re
from typing import Tuple

from config.settings import (
    REJECT_KEYWORDS,
    RESUME_REQUIRED_SIGNALS,
    VALIDATION_MIN_SCORE,
)
from src.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────
# POSITIVE SIGNALS — indicate this is a real resume
# ─────────────────────────────────────────────────────────

# Personal contact patterns
EMAIL_RE   = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE   = re.compile(r"(?:\+91[\s\-]?|0)?[6-9]\d{9}")
LINKEDIN_RE= re.compile(r"linkedin\.com/in/[\w\-]+")

# Experience mention patterns
EXPERIENCE_RE = re.compile(
    r"\b(\d+)\s*[\+\-]?\s*(?:to\s*\d+\s*)?years?\s*(?:of\s*)?(?:experience|exp\.?)\b",
    re.IGNORECASE
)

# Resume section headers (strong positive signals)
RESUME_SECTIONS = [
    r"\bwork\s+experience\b",
    r"\bemployment\s+history\b",
    r"\bprofessional\s+experience\b",
    r"\bcareer\s+objective\b",
    r"\bprofessional\s+summary\b",
    r"\bkey\s+skills\b",
    r"\bcore\s+competencies\b",
    r"\beducational?\s+qualification\b",
    r"\bacademic\s+background\b",
    r"\bachievements?\b",
    r"\bcertification\b",
    r"\bpersonal\s+details?\b",
    r"\bdate\s+of\s+birth\b",
    r"\bnationality\b",
    r"\blanguages?\s+known\b",
    r"\bhobbies?\b",
    r"\bdeclaration\b",
]
SECTION_PATTERNS = [re.compile(p, re.IGNORECASE) for p in RESUME_SECTIONS]

# Job role keywords (strong positive signals for sales resumes)
SALES_ROLE_RE = re.compile(
    r"\b(sales\s+executive|business\s+development|commission\s+sales|"
    r"b2b\s+sales|field\s+sales|account\s+manager|sales\s+manager|"
    r"bdm|bde|sales\s+officer|territory\s+manager)\b",
    re.IGNORECASE
)

# Company worked at patterns
COMPANY_RE = re.compile(
    r"\b(?:at|with|worked\s+at|employed\s+at|company\s*:?)\s+"
    r"([A-Z][a-zA-Z\s&\.]{2,40}(?:Ltd|Pvt|Inc|Corp|Solutions|Technologies|Services)?)",
    re.IGNORECASE
)


# ─────────────────────────────────────────────────────────
# NEGATIVE SIGNALS — indicate this is NOT a resume
# ─────────────────────────────────────────────────────────

# Job description patterns
JD_PATTERNS = [
    re.compile(r"\bwe\s+are\s+(?:looking|hiring|seeking)\b", re.IGNORECASE),
    re.compile(r"\bjob\s+(?:description|responsibilities|requirements)\b", re.IGNORECASE),
    re.compile(r"\brequired\s+qualifications?\b", re.IGNORECASE),
    re.compile(r"\bapply\s+(?:now|online|here)\b", re.IGNORECASE),
    re.compile(r"\bsalary\s*(?:offered|range|package)\b", re.IGNORECASE),
    re.compile(r"\bequal\s+opportunity\s+employer\b", re.IGNORECASE),
]

# Template patterns
TEMPLATE_PATTERNS = [
    re.compile(r"\[your\s+name\]", re.IGNORECASE),
    re.compile(r"\[email\s+address\]", re.IGNORECASE),
    re.compile(r"\bcv\s+template\b", re.IGNORECASE),
    re.compile(r"\bresume\s+template\b", re.IGNORECASE),
    re.compile(r"\bsample\s+(?:resume|cv)\b", re.IGNORECASE),
    re.compile(r"\bexample\s+(?:resume|cv)\b", re.IGNORECASE),
    re.compile(r"\byour\s+name\s+here\b", re.IGNORECASE),
    re.compile(r"lorem\s+ipsum", re.IGNORECASE),
]

# Academic document patterns
ACADEMIC_PATTERNS = [
    re.compile(r"\babstract\b.{0,50}\bintroduction\b", re.IGNORECASE | re.DOTALL),
    re.compile(r"\bchapter\s+\d+\b", re.IGNORECASE),
    re.compile(r"\breferences?\b.{0,20}\bbibliograph", re.IGNORECASE),
    re.compile(r"\bthesis\s+submitted\b", re.IGNORECASE),
    re.compile(r"\bpublished\s+in\s+journal\b", re.IGNORECASE),
]


def validate_resume(text: str, title: str = "") -> Tuple[bool, int, str]:
    """
    Validate whether a document is an actual candidate resume.

    Args:
        text:  Full text content of the document.
        title: Document title (from search result or filename).

    Returns:
        Tuple of:
          - is_valid (bool): True if document is a real resume
          - score (int):     Validation score (higher = more confident)
          - reason (str):    Human-readable explanation
    """
    if not text or len(text.strip()) < 100:
        return False, 0, "Document too short"

    text_lower  = text.lower()
    title_lower = title.lower()
    score       = 0
    reasons     = []

    # ── HARD REJECT: Known bad keywords in title ──
    for kw in REJECT_KEYWORDS:
        if kw in title_lower:
            return False, 0, f"Rejected: title contains '{kw}'"

    # ── HARD REJECT: Job description patterns ──
    jd_hits = sum(1 for p in JD_PATTERNS if p.search(text))
    if jd_hits >= 2:
        return False, 0, f"Rejected: looks like a job description ({jd_hits} JD signals)"

    # ── HARD REJECT: Template patterns ──
    tmpl_hits = sum(1 for p in TEMPLATE_PATTERNS if p.search(text))
    if tmpl_hits >= 1:
        return False, 0, f"Rejected: looks like a template"

    # ── HARD REJECT: Academic paper ──
    acad_hits = sum(1 for p in ACADEMIC_PATTERNS if p.search(text))
    if acad_hits >= 2:
        return False, 0, f"Rejected: looks like an academic paper"

    # ── POSITIVE: Has contact info ──
    if EMAIL_RE.search(text):
        score += 3
        reasons.append("has email")
    if PHONE_RE.search(text):
        score += 3
        reasons.append("has phone")
    if LINKEDIN_RE.search(text):
        score += 2
        reasons.append("has LinkedIn")

    # ── POSITIVE: Has experience mention ──
    exp_match = EXPERIENCE_RE.search(text)
    if exp_match:
        years = int(exp_match.group(1))
        if MIN_EXP <= years <= MAX_EXP:
            score += 3
            reasons.append(f"{years} years experience")
        else:
            score += 1   # Has experience but out of target range

    # ── POSITIVE: Has resume section headers ──
    section_hits = sum(1 for p in SECTION_PATTERNS if p.search(text))
    score += min(section_hits, 4)    # Cap at 4 points
    if section_hits > 0:
        reasons.append(f"{section_hits} resume sections")

    # ── POSITIVE: Has sales role keywords ──
    if SALES_ROLE_RE.search(text):
        score += 3
        reasons.append("sales role keywords")

    # ── POSITIVE: Has required resume signals ──
    signal_hits = sum(1 for s in RESUME_REQUIRED_SIGNALS if s in text_lower)
    score += min(signal_hits, 3)
    if signal_hits >= 2:
        reasons.append(f"{signal_hits} resume signals")

    # ── POSITIVE: Document length (real resumes are 200-5000 words) ──
    word_count = len(text.split())
    if 150 <= word_count <= 5000:
        score += 1
        reasons.append(f"{word_count} words")
    elif word_count > 5000:
        score -= 1   # Very long = likely academic/book

    # ── NEGATIVE: Rejected keywords in body ──
    body_rejects = sum(1 for kw in REJECT_KEYWORDS if kw in text_lower)
    score -= body_rejects

    is_valid = score >= VALIDATION_MIN_SCORE
    reason   = ", ".join(reasons) if reasons else "no positive signals"

    if not is_valid:
        logger.debug(f"❌ Rejected (score={score}): {title[:60]} — {reason}")
    else:
        logger.debug(f"✅ Valid resume (score={score}): {title[:60]} — {reason}")

    return is_valid, score, reason


def validate_url_title(title: str, url: str) -> bool:
    """
    Quick validation of a search result URL+title BEFORE downloading.
    Filters obvious non-resumes early to save bandwidth.

    Args:
        title: Search result title.
        url:   Result URL.

    Returns:
        True if worth downloading, False to skip.
    """
    title_lower = title.lower()
    url_lower   = url.lower()

    # Reject known bad URL patterns
    bad_url_patterns = [
        "template", "sample", "example", "builder", "maker",
        "textbook", "chapter", "journal", "thesis", "syllabus",
        "course", "tutorial", "howto", "format",
    ]
    if any(p in url_lower for p in bad_url_patterns):
        return False

    # Reject known bad title patterns
    bad_title_patterns = [
        "job description", "jd for", "hiring", "we are looking",
        "resume template", "cv template", "sample resume",
        "resume format", "resume builder", "docx viewer",
        "textbook", "lecture", "course material",
    ]
    if any(p in title_lower for p in bad_title_patterns):
        return False

    return True


# Import here to avoid circular imports
from config.settings import MIN_EXPERIENCE_YEARS as MIN_EXP, MAX_EXPERIENCE_YEARS as MAX_EXP
