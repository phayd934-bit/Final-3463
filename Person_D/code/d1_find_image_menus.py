"""Step D1: find menu IMAGES (and scanned PDFs) on the OCR target restaurants' sites.

Where it looks, in order:
  1. Person B's cached HTML (--html-dir Person_B/menu_scraper/data/raw_html) so nothing is re-fetched.
  2. With --fetch, the live page (home page + best "menu" link), politely: robots.txt checked,
     3 s delay, honest user agent (same rules as Person B).
  3. Person C's PDF links for the same restaurants (checked for a text layer in D2).

Run:
  python d1_find_image_menus.py --html-dir ../../Person_B/menu_scraper/data/raw_html --limit 20
  python d1_find_image_menus.py --fetch --tier 1            # live, most promising sites first
Safe to re-run: fetched pages are cached in data/raw_pages/.
"""
import argparse
import hashlib
import re
import time
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

from d_common import *

PAGES = DATA / "raw_pages"
PAGES.mkdir(exist_ok=True)

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp")
GOOD = re.compile(r"menu|food|lunch|dinner|brunch|breakfast|dessert|takeout|take-out|carte|dishes|prix", re.I)
BAD = re.compile(r"logo|icon|sprite|favicon|avatar|social|payment|badge|flag|arrow|star|rating|"
                 r"background|bg[-_]|banner|hero|slider|header|footer|instagram|facebook|map|pixel|"
                 r"spacer|placeholder|loading|\.svg|\.gif|gift", re.I)
SKIP_MENU_LINK = ("drink", "wine", "cocktail", "beer", "happy-hour", "happy hour", "catering", "gift")


def url_key(url: str) -> str:
    """Same short id Person B uses, so we can find B's cached files."""
    return hashlib.sha1(url.encode()).hexdigest()[:12]


_robots = {}


def allowed(url: str) -> bool:
    host = urlparse(url)
    root = f"{host.scheme}://{host.netloc}"
    if root not in _robots:
        rp = robotparser.RobotFileParser()
        try:
            r = requests.get(root + "/robots.txt", headers=HEADERS, timeout=TIMEOUT)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])   # no robots.txt = allowed
        except requests.RequestException:
            rp.parse([])
        _robots[root] = rp
    return _robots[root].can_fetch(USER_AGENT, url)


def get_page(url: str, html_dir, fetch: bool):
    """Return HTML text from B's cache, our own cache, or (if --fetch) the live site."""
    for d in (html_dir, PAGES):
        if d:
            for suffix in ("_home.html", "_menu.html", ".html"):
                p = Path(d) / f"{url_key(url)}{suffix}"
                if p.exists():
                    return p.read_text(encoding="utf-8", errors="ignore")
    if not fetch or not allowed(url):
        return None
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
    except requests.RequestException:
        return None
    finally:
        time.sleep(DELAY_SECONDS)
    (PAGES / f"{url_key(url)}.html").write_text(r.text, encoding="utf-8")
    return r.text


def menu_link(html, base):
    soup = BeautifulSoup(html, "html.parser")
    best, score = None, -1
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"]).split("#")[0]
        label = (a.get_text(" ", strip=True) + " " + href).lower()
        if "menu" not in label or urlparse(href).netloc != urlparse(base).netloc or href.rstrip("/") == base.rstrip("/"):
            continue
        if href.lower().split("?")[0].endswith(".pdf") or href.lower().split("?")[0].endswith(IMG_EXT):
            continue
        s = (2 if any(w in label for w in ("food", "dinner", "lunch")) else 0) - (3 if any(w in label for w in SKIP_MENU_LINK) else 0)
        if s > score:
            best, score = href, s
    return best


def image_candidates(html, page_url):
    """Score every <img>/<a href=image> on the page; menu-like names and big sizes score higher."""
    soup = BeautifulSoup(html, "html.parser")
    out = {}

    def add(url, text, w=None):
        url = urljoin(page_url, url.strip()).split("#")[0]
        path = urlparse(url).path.lower()
        if not path.endswith(IMG_EXT) or BAD.search(url + " " + text):
            return
        score = (3 if GOOD.search(url) else 0) + (3 if GOOD.search(text) else 0)
        score += 2 if (w and w >= 600) else (-1 if (w and w < 200) else 0)
        out[url] = max(score, out.get(url, -9))

    for img in soup.find_all("img"):
        text = " ".join(str(img.get(k) or "") for k in ("alt", "title", "class", "id"))
        w = int(re.sub(r"\D", "", str(img.get("width") or "")) or 0) or None
        srcs = [img.get("src"), img.get("data-src"), img.get("data-lazy-src")]
        if img.get("srcset"):   # take the largest candidate
            parts = [p.strip().split(" ") for p in img["srcset"].split(",") if p.strip()]
            srcs.append(parts[-1][0] if parts else None)
        for s in srcs:
            if s and not s.startswith("data:"):
                add(s, text, w)
    for a in soup.find_all("a", href=True):
        add(a["href"], a.get_text(" ", strip=True))
    return sorted(out.items(), key=lambda kv: -kv[1])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--html-dir", help="Person B's raw_html cache folder")
    ap.add_argument("--fetch", action="store_true", help="allow polite live fetching")
    ap.add_argument("--tier", type=int, help="only this tier from d0 (1 = most promising)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--min-score", type=int, default=1, help="keep images scoring at least this")
    args = ap.parse_args()

    targets = pd.read_csv(OCR_TARGETS)
    if args.tier:
        targets = targets[targets.tier == args.tier]
    if args.limit:
        targets = targets.head(args.limit)
    links = pd.read_csv(C_LINKS_CSV) if C_LINKS_CSV.exists() else pd.DataFrame(columns=["restaurant_id", "pdf_url"])

    rows, no_page = [], 0
    for i, t in enumerate(targets.itertuples(), 1):
        site = t.website if str(t.website).startswith("http") else "https://" + str(t.website)
        html = get_page(site, args.html_dir, args.fetch)
        pages = []
        if html:
            pages.append((site, html))
            m = menu_link(html, site)
            if m:
                h2 = get_page(m, args.html_dir, args.fetch)
                if h2:
                    pages.append((m, h2))
        else:
            no_page += 1
        found = 0
        for purl, phtml in pages:
            for img, score in image_candidates(phtml, purl):
                if score >= args.min_score:
                    rows.append({"restaurant_id": t.restaurant_id, "kind": "image", "source_page": purl,
                                 "image_url": img, "score": score, "found_date": TODAY})
                    found += 1
        for pdf in links[links.restaurant_id == t.restaurant_id].pdf_url.dropna().unique():
            rows.append({"restaurant_id": t.restaurant_id, "kind": "pdf_scan_check", "source_page": site,
                         "image_url": pdf, "score": 0, "found_date": TODAY})
        print(f"[{i}/{len(targets)}] {t.name[:30]:30s} images={found}")

    out = pd.DataFrame(rows, columns=["restaurant_id", "kind", "source_page", "image_url", "score", "found_date"])
    out = out.sort_values(["restaurant_id", "score"], ascending=[True, False]).drop_duplicates(["restaurant_id", "image_url"])
    out.to_csv(IMAGE_LINKS, index=False)
    n_img = out[out.kind == "image"].restaurant_id.nunique()
    print(f"\nimage links: {len(out)} | restaurants with >=1 menu-like image: {n_img} | no page available: {no_page}")
    log_step("d1_find_image_menus", targets=len(targets), restaurants_with_images=n_img,
             links=len(out), no_page=no_page, fetch=args.fetch)
