"""Shared paths and helpers for Person D's scripts (OCR + integration)."""
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

D_ROOT = Path(__file__).resolve().parents[1]          # Person_D/
REPO = D_ROOT.parent                                    # Final-3463/
DATA = D_ROOT / "data"
INPUTS = DATA / "inputs"
OUTPUTS = D_ROOT / "outputs"
FIGS = D_ROOT / "figures"
RAW_IMAGES = DATA / "raw_images"
for p in (DATA, INPUTS, OUTPUTS, FIGS, RAW_IMAGES):
    p.mkdir(parents=True, exist_ok=True)

# Teammates' files (relative to the repo root, so this works after `git clone`)
BASE_CSV = REPO / "Person_A" / "handoff" / "restaurants_base.csv"
CANDIDATES_CSV = REPO / "Person_A" / "handoff" / "scrape_candidates.csv"
B_CLEAN_CSV = INPUTS / "restaurants_clean.csv"          # Ella (Person B) sent this file
C_ITEMS_CSV = REPO / "Person_C" / "output" / "pdf_menu_items_validated.csv"
C_LINKS_CSV = REPO / "Person_C" / "data" / "pdf_links.csv"

# Person D's own files
OCR_TARGETS = DATA / "ocr_targets.csv"
IMAGE_LINKS = DATA / "image_menu_links.csv"
OCR_TEXT = DATA / "ocr_text.csv"
D_OCR_MENUS = DATA / "D_ocr_menus.csv"
D_INTEGRATED = OUTPUTS / "D_integrated.csv"
LOG_FILE = DATA / "d_log.jsonl"

# Same scraping etiquette as Person B (config.py): honest user agent, 3 s delay
USER_AGENT = "StudentResearchBot/1.0 (course project; contact: esado932@mtroyal.ca)"
HEADERS = {"User-Agent": USER_AGENT}
DELAY_SECONDS = 3
TIMEOUT = 15

# Sites whose terms forbid scraping (same list Person A used)
PLATFORM_HOSTS = re.compile(r"facebook|instagram|yelp|doordash|skipthedishes|ubereats|tripadvisor|"
                            r"linktr\.ee|google\.|tiktok|twitter|x\.com", re.I)

TODAY = date.today().isoformat()


def use_person_b_extractors():
    """Import Person B's extractors.py / keywords.py so OCR text is parsed with the SAME
    price regex and keyword lists as the HTML and PDF menus."""
    b_dir = REPO / "Person_B" / "menu_scraper"
    if str(b_dir) not in sys.path:
        sys.path.insert(0, str(b_dir))
    import extractors, keywords          # noqa: E402
    return extractors, keywords


def log_step(step: str, **info):
    rec = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "step": step, **info}
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    return rec


def to_bool_series(s):
    """True/False/yes/no/1/0 -> pandas nullable boolean; blanks stay missing."""
    import pandas as pd
    mapping = {"true": True, "yes": True, "1": True, "y": True, "1.0": True,
               "false": False, "no": False, "0": False, "n": False, "0.0": False}
    return s.map(lambda x: x if isinstance(x, bool) else mapping.get(str(x).strip().lower())).astype("boolean")
