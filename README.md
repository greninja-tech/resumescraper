# Resume Scraper V5 – Setup & Configuration Guide

## Overview

Resume Scraper V5 is a multi-source resume discovery and extraction system designed to:

* Discover resumes from public sources
* Parse PDF/DOC/DOCX/TXT and image-based resumes
* Extract:

  * Name
  * Email
  * Phone
  * Skills
  * Education
  * Experience
  * Companies
  * LinkedIn URLs
* Enrich candidate information using APIs
* Export structured results
* Provide dashboard support

---

# Project Structure

```
resume_scraper_v5/
│
├── config/                 # Settings and API configuration
├── src/                    # Core scraping and parsing logic
├── webapp/                 # Dashboard frontend/backend
├── output/                 # Generated results
├── main.py                 # Main entry point
├── requirements.txt
├── start_dashboard.bat
├── start_dashboard.sh
└── .env
```

---

# Step 1: Clone Repository

```bash
git clone https://github.com/greninja-tech/resumescraper.git

cd resumescraper
```

---

# Step 2: Create Virtual Environment

Windows:

```bash
python -m venv venv
```

Activate:

```bash
venv\Scripts\activate
```

Linux/Mac:

```bash
python3 -m venv venv

source venv/bin/activate
```

After activation:

```bash
(venv)
```

should appear in terminal.

---

# Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

Optional:

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

---

# Step 4: Install Tesseract OCR

Tesseract is used for:

* image resumes
* scanned PDFs
* OCR extraction

Download:

[https://github.com/UB-Mannheim/tesseract/wiki](https://github.com/UB-Mannheim/tesseract/wiki)

Install and remember path.

Typical path:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

Open:

```python
config/settings.py
```

Set:

```python
TESSERACT_PATH=r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

Verify:

```bash
tesseract --version
```

---

# Step 5: Create .env File

Create:

```text
.env
```

Add:

```env
ANTHROPIC_API_KEY=
GITHUB_TOKEN=
SERP_API_KEY=
HUNTER_API_KEY=
BING_API_KEY=
```

Never commit .env.

---

# Step 6: Configure APIs

## Anthropic API

Purpose:

* AI enrichment
* classification
* resume understanding

Get key:

[https://console.anthropic.com/settings/keys](https://console.anthropic.com/settings/keys)

Add to:

```env
ANTHROPIC_API_KEY=your_key
```

---

## GitHub Token

Purpose:

* GitHub profile discovery
* increased API limits

Without token:

60 req/hr

With token:

5000 req/hr

Create:

[https://github.com/settings/tokens](https://github.com/settings/tokens)

Permissions:

* public repositories only

Add:

```env
GITHUB_TOKEN=your_token
```

---

## SerpAPI

Purpose:

* Google search results
* LinkedIn discovery
* structured search

Create account:

[https://serpapi.com](https://serpapi.com)

Free:

100 searches/month

Add:

```env
SERP_API_KEY=your_key
```

---

## Hunter.io

Purpose:

* Email enrichment

Create:

[https://hunter.io](https://hunter.io)

Free:

25 searches/month

Add:

```env
HUNTER_API_KEY=your_key
```

---

## Bing Search API

Purpose:

Alternative search source

Create:

Azure Portal → Bing Search v7

Add:

```env
BING_API_KEY=your_key
```

---

# Step 7: Verify Configuration

Run:

```bash
python main.py
```

If no API errors appear:

Configuration successful.

---

# Step 8: Run Resume Scraper

Example:

```bash
python main.py --cities Mumbai
```

Multiple cities:

```bash
python main.py --cities Mumbai Delhi Bengaluru Pune
```

---

# Dashboard

Windows:

```bash
start_dashboard.bat
```

Linux:

```bash
chmod +x start_dashboard.sh

./start_dashboard.sh
```

Open browser:

```text
http://localhost:5000
```

---

# Output

Generated results:

```text
output/
```

Includes:

* Excel reports
* downloaded resumes
* extracted metadata
* candidate information

---

# Troubleshooting

## Tesseract not found

Error:

```text
TesseractNotFoundError
```

Fix:

Check:

```python
TESSERACT_PATH
```

---

## API key missing

Check:

```text
.env
```

Verify:

```python
load_dotenv()
```

---

## Module not found

Run:

```bash
pip install -r requirements.txt
```

---

## Virtual environment issue

Deactivate:

```bash
deactivate
```

Activate again.

---

# Notes

* Never upload API keys
* Never upload .env
* Keep venv in .gitignore
* Rotate exposed API keys immediately

---

# Author

Karthikeya
Resume Scraper V5
