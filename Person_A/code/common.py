"""
common.py - shared settings and helpers for Person A's scripts.

Person A (API + Geospatial + Transform) in the group blueprint:
  * acquires restaurants from the OpenStreetMap Overpass API
  * acquires census demographics from the Statistics Canada + City of Calgary APIs
  * acquires boundaries and transit stops (geospatial)
  * joins everything to neighbourhoods, transforms, aggregates, and maps it

Every script imports this file so all of them save to the same folders, log
what they downloaded (provenance), and identify themselves politely.
"""

from __future__ import annotations

import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --------------------------------------------------------------------------
# Folders  (Person_A/code/ holds the scripts; everything else is created)
# --------------------------------------------------------------------------
PERSON_A = Path(__file__).resolve().parent.parent
DATA = PERSON_A / "data"
RAW = DATA / "raw"              # API responses exactly as received
INTERIM = DATA / "interim"      # cleaned tables, one per step
LOGS = DATA / "logs"            # acquisition_log.jsonl (what / when / how many)
HANDOFF = PERSON_A / "handoff"  # files for teammates B, C and D
OUTPUTS = PERSON_A / "outputs"  # transform results after D's integration
FIGURES = PERSON_A / "figures"  # choropleth map(s)
for _d in (RAW, INTERIM, LOGS, HANDOFF, OUTPUTS, FIGURES):
    _d.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------
CONTACT_EMAIL = "your-group-email@mtroyal.ca"     # <- put a group e-mail here
USER_AGENT = (f"DATA3463-StudentProject/1.0 (Mount Royal University course project; "
              f"educational use; contact: {CONTACT_EMAIL})")

WGS84 = "EPSG:4326"        # latitude / longitude, what the APIs return
PROJECTED = "EPSG:26911"   # NAD83 / UTM zone 11N: metres, suitable for Calgary

CALGARY_OSM_RELATION = 3227127                         # City of Calgary boundary
CALGARY_OVERPASS_AREA = 3_600_000_000 + CALGARY_OSM_RELATION
CALGARY_CD = "4806"        # Statistics Canada census division (Division No. 6)

TODAY = datetime.now().strftime("%Y-%m-%d")


# --------------------------------------------------------------------------
# Provenance logging
# --------------------------------------------------------------------------
def log_step(step: str, **details) -> None:
    """Append one JSON line to data/logs/acquisition_log.jsonl."""
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "step": step, **details}
    with open(LOGS / "acquisition_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    print(f"[log] {step}: " + ", ".join(f"{k}={v}" for k, v in details.items()
                                        if not isinstance(v, (dict, list)) and len(str(v)) < 80))


def latest_log() -> dict:
    """Most recent log entry for each step (used for quality summaries)."""
    out = {}
    path = LOGS / "acquisition_log.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                out[e["step"]] = e
    return out


def save_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
def get_session() -> requests.Session:
    """requests Session that retries temporary errors (429/5xx) with back-off
    (waits 2, 4, 8, 16, 32 s) - some government map servers fail intermittently."""
    s = requests.Session()
    retry = Retry(total=6, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET", "POST"))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = USER_AGENT
    return s


def download_once(url: str, path: Path, timeout: int = 180) -> Path:
    """Download a file the first time; reuse the saved copy afterwards."""
    if path.exists() and path.stat().st_size > 0:
        print(f"  using cached {path.name}")
        return path
    print(f"  downloading {url}")
    r = get_session().get(url, timeout=timeout)
    r.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return path


# --------------------------------------------------------------------------
# Text cleaning
# --------------------------------------------------------------------------
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍﻿­"), None)
_STOP_WORDS = {"the", "restaurant", "restaurants", "ltd", "inc", "corp", "co", "and",
               "bar", "grill", "cafe", "kitchen", "calgary"}


def clean_text(s):
    return s.translate(_INVISIBLE) if isinstance(s, str) else s


def normalize_name(name) -> str:
    """'The Keg Steakhouse + Bar - Calgary' -> 'keg steakhouse' (for matching)."""
    if not isinstance(name, str):
        return ""
    s = clean_text(name).lower().replace("&", " and ").replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return " ".join(w for w in s.split() if w not in _STOP_WORDS)


# --------------------------------------------------------------------------
# Cuisine standardisation (OSM has 100+ raw values -> ~22 groups)
# --------------------------------------------------------------------------
CUISINE_GROUPS = {
    "Coffee & Tea": ["coffee_shop", "coffee", "tea", "bubble_tea", "cafe", "juice", "acai"],
    "Pizza & Italian": ["pizza", "italian", "pasta", "italian_pizza"],
    "Burgers & American": ["burger", "american", "hot_dog", "diner", "fries", "poutine",
                           "canadian", "regional", "local", "bar_and_grill", "grill", "pub"],
    "Chicken & Wings": ["chicken", "wings", "fried_chicken"],
    "Steak & BBQ": ["steak_house", "barbecue", "bbq", "smoked_meat", "cajun"],
    "Sandwich & Deli": ["sandwich", "deli", "bagel", "sub", "pita"],
    "Breakfast & Brunch": ["breakfast", "brunch", "pancake", "waffle", "crepe"],
    "Bakery & Dessert": ["ice_cream", "dessert", "pastry", "bakery", "donut", "cake",
                         "pretzel", "frozen_yogurt", "milkshake", "popcorn"],
    "Chinese": ["chinese", "dim_sum", "dum_sum", "hotpot", "hot_pot", "taiwanese", "mongolian"],
    "Japanese": ["japanese", "sushi", "ramen", "teppanyaki", "onigiri", "takoyaki", "poke"],
    "Korean": ["korean"],
    "Vietnamese": ["vietnamese", "pho", "rice_noodle"],
    "Thai & SE Asian": ["thai", "filipino", "indonesian", "malaysian", "laotian", "cambodian"],
    "Other Asian": ["asian", "noodle", "noodles", "asian_fusion", "asain", "oriental"],
    "South Asian": ["indian", "pakistani", "nepalese", "tibetan", "curry", "samosa", "sri_lankan"],
    "Middle Eastern": ["kebab", "shawarma", "donair", "lebanese", "middle_eastern", "arab",
                       "turkish", "persian", "afghan", "falafel", "moroccan"],
    "Mediterranean & Greek": ["greek", "mediterranean", "portuguese", "tapas", "balkan"],
    "Mexican & Latin": ["mexican", "tex-mex", "tacos", "latin_american", "brazilian",
                        "colombian", "peruvian", "rodizio", "salvadoran"],
    "European": ["french", "german", "british", "irish", "european", "swedish", "ukrainian",
                 "polish", "fondue"],
    "African & Caribbean": ["ethiopian", "african", "caribbean", "jamaican", "nigerian", "eritrean"],
    "Seafood": ["seafood", "fish_and_chips", "fish"],
    "Salad & Healthy": ["salad", "vegan", "vegetarian", "healthy"],
}
_CUISINE_LOOKUP = {raw: g for g, raws in CUISINE_GROUPS.items() for raw in raws}


def standardize_cuisine(raw):
    """'pizza;italian' -> 'Pizza & Italian'; blank -> None; unrecognised -> 'Other'."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    for token in re.split(r"[;,]", raw.lower()):
        token = token.strip().replace(" ", "_")
        if token in _CUISINE_LOOKUP:
            return _CUISINE_LOOKUP[token]
    return "Other"


# --------------------------------------------------------------------------
# Maths
# --------------------------------------------------------------------------
def shannon_diversity(counts):
    """Shannon index H = -sum(p ln p). 0 = one cuisine only; higher = more varied."""
    counts = [c for c in counts if c > 0]
    total = sum(counts)
    if total == 0:
        return None
    return round(-sum((c / total) * math.log(c / total) for c in counts), 3)


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))
