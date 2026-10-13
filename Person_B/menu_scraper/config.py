import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
HTML_DIR = DATA / "raw_html"
LOGS = ROOT / "logs"
for p in (DATA, HTML_DIR, LOGS):
    p.mkdir(parents=True, exist_ok=True)

OSM_FILE = DATA / "scrape_candidates.csv"   # from Person A
SAMPLE_FILE = DATA / "sample.csv"         # stratified draw (script 01)
SAMPLE_OK = DATA / "sample_ok.csv"        # after robots.txt filter (script 02)
SCRAPE_LOG = LOGS / "scrape_log.csv"
PDF_LINKS = LOGS / "pdf_links.csv"

# Put a real contact so site owners can reach you. This is part of scraping ethics.
USER_AGENT = "StudentResearchBot/1.0 (course project; contact: esado932@mtroyal.ca)"
HEADERS = {"User-Agent": USER_AGENT}
DELAY_SECONDS = 3
TIMEOUT = 15
SEED = 42
TARGET_SAMPLE = 300      # drawn before robots filter; ~250 should survive
N_BATCHES = 4

LOG_COLS = ["restaurant_id", "url", "date", "page_type", "status",
            "home_file", "menu_file", "menu_url", "n_pdf_links", "error"]


def url_key(url: str) -> str:
    """Short stable id so chains sharing one website share one cached file."""
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def clean_url(u) -> str:
    u = str(u).strip()
    return u if u.startswith("http") else "https://" + u


def read_log() -> pd.DataFrame:
    """Latest log row per restaurant (re-runs append, so keep the last)."""
    if not SCRAPE_LOG.exists():
        return pd.DataFrame(columns=LOG_COLS)
    return pd.read_csv(SCRAPE_LOG).drop_duplicates("restaurant_id", keep="last")
