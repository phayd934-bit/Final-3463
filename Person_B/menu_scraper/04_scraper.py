"""Days 8-15: the scraper.
  python 04_scraper.py --batch 1        run one batch (static pages)
  python 04_scraper.py --js             re-run sites logged as js_needed, using Playwright
  python 04_scraper.py --retry          re-run sites logged as error
  python 04_scraper.py --recheck        re-run sites logged as no_menu_found, using Playwright
Safe to stop and restart: finished sites are skipped and raw HTML is cached on disk.
"""
import argparse
import csv
import time
from datetime import date
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from config import *
from extractors import page_lines, parse_items

# Menu links containing these words are drink/promo menus, not food
SKIP_MENU = ("drink", "wine", "cocktail", "tequila", "beer", "happy-hour", "happy hour", "catering", "gift")


def fetch(url, use_js=False):
    """Return (html or None, is_pdf)."""
    if use_js:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(user_agent=USER_AGENT)
                page.goto(url, timeout=30000, wait_until="load")
                page.wait_for_timeout(3000)   # give scripts time to fill in the menu
                html = page.content()
            finally:
                browser.close()
        return html, False
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    if "pdf" in r.headers.get("content-type", "").lower():
        return None, True
    return r.text, False


def cached_fetch(path, url, use_js):
    """Read from cache if present, else fetch politely and save raw HTML."""
    if path.exists() and not use_js:
        return path.read_text(encoding="utf-8", errors="ignore"), False
    html, is_pdf = fetch(url, use_js)
    if html:
        path.write_text(html, encoding="utf-8")
    time.sleep(DELAY_SECONDS)
    return html, is_pdf


def find_links(html, base, slug=""):
    """Best same-site menu link (prefers food menus and this location), plus every PDF link."""
    soup = BeautifulSoup(html, "html.parser")
    candidates, pdfs = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"]).split("#")[0]
        if href.startswith(("mailto:", "tel:")):
            continue
        if href.lower().split("?")[0].endswith(".pdf"):
            pdfs.add(href)
            continue
        if urlparse(href).netloc != urlparse(base).netloc or href.rstrip("/") == base.rstrip("/"):
            continue
        label = (a.get_text(" ", strip=True) + " " + href).lower()
        if "menu" not in label:
            continue
        score = 0
        if any(w in label for w in ("food", "dinner", "lunch")):
            score += 2
        if slug and slug in href.lower():
            score += 1
        if any(w in label for w in SKIP_MENU):
            score -= 3
        candidates.append((score, href))
    menu_url = max(candidates, key=lambda c: c[0])[1] if candidates else None
    return menu_url, sorted(pdfs)


def has_prices(html, is_menu_page):
    """Same rule as extraction: $ prices anywhere, or 5+ prices without a $ on a menu page."""
    return bool(parse_items(page_lines(html), allow_bare=is_menu_page))


def scrape_one(row, use_js):
    url, key = row.website, url_key(row.website)
    out = {"restaurant_id": row.restaurant_id, "url": url, "date": date.today().isoformat(),
           "page_type": "", "status": "ok", "home_file": "", "menu_file": "",
           "menu_url": "", "n_pdf_links": 0, "error": ""}
    home_path = HTML_DIR / f"{key}_home.html"
    html, is_pdf = cached_fetch(home_path, url, use_js)
    if is_pdf:
        out.update(page_type="pdf_only", n_pdf_links=1)
        _save_pdf_links(row.restaurant_id, [url])
        return out
    out["home_file"] = home_path.name

    slug = urlparse(url).path.rstrip("/").split("/")[-1].lower()
    if len(slug) < 4:
        slug = ""  # ignore short or empty paths like "/" or "/en"
    menu_url, pdfs = find_links(html, url, slug)
    out["n_pdf_links"] = len(pdfs)
    if pdfs:
        _save_pdf_links(row.restaurant_id, pdfs)

    menu_html = None
    if menu_url and menu_url.rstrip("/") != url.rstrip("/"):
        menu_path = HTML_DIR / f"{url_key(menu_url)}_menu.html"   # keyed by the menu URL itself
        menu_html, _ = cached_fetch(menu_path, menu_url, use_js)
        if menu_html:
            out["menu_file"], out["menu_url"] = menu_path.name, menu_url

    # Hub pages ("Menus" -> Food / Bar / Wine) link to the real menu one level down.
    # Only follow a food link or this location's own link, never another city's menu.
    if menu_html and not has_prices(menu_html, True):
        sub_url, _ = find_links(menu_html, menu_url, slug)
        if sub_url and ("food" in sub_url.lower() or (slug and slug in sub_url.lower())):
            sub_path = HTML_DIR / f"{url_key(sub_url)}_menu.html"
            sub_html, _ = cached_fetch(sub_path, sub_url, use_js)
            if sub_html and has_prices(sub_html, True):
                menu_html = sub_html
                out["menu_file"], out["menu_url"] = sub_path.name, sub_url

    best = menu_html or html
    if has_prices(best, menu_html is not None):
        out["page_type"] = "html_menu"
    elif pdfs:
        out["page_type"] = "pdf_only"
    elif not use_js:
        out["page_type"] = "js_needed"  # no prices in the raw HTML; try a real browser later
    else:
        out["page_type"] = "no_menu_found"
    return out


def _save_pdf_links(rid, links):
    new = not PDF_LINKS.exists()
    with open(PDF_LINKS, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["restaurant_id", "pdf_url", "found_date"])
        for l in links:
            w.writerow([rid, l, date.today().isoformat()])


def append_log(row):
    new = not SCRAPE_LOG.exists()
    with open(SCRAPE_LOG, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_COLS)
        if new:
            w.writeheader()
        w.writerow(row)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int)
    ap.add_argument("--js", action="store_true")
    ap.add_argument("--retry", action="store_true")
    ap.add_argument("--recheck", action="store_true", help="re-run no_menu_found sites with Playwright")
    ap.add_argument("--limit", type=int, help="only first N sites (for testing)")
    args = ap.parse_args()

    sample = pd.read_csv(SAMPLE_OK)
    log = read_log()
    if args.js:
        ids = log[log.page_type == "js_needed"].restaurant_id
    elif args.recheck:
        ids = log[log.page_type == "no_menu_found"].restaurant_id
    elif args.retry:
        ids = log[log.status == "error"].restaurant_id
    else:
        done = set(log[log.status == "ok"].restaurant_id)
        ids = sample[(sample.batch == args.batch) & ~sample.restaurant_id.isin(done)].restaurant_id
    todo = sample[sample.restaurant_id.isin(ids)]
    if args.limit:
        todo = todo.head(args.limit)
    print(f"{len(todo)} sites to scrape")

    for i, row in enumerate(todo.itertuples(), 1):
        try:
            result = scrape_one(row, args.js or args.recheck)
        except Exception as e:
            result = {"restaurant_id": row.restaurant_id, "url": row.website,
                      "date": date.today().isoformat(), "page_type": "error", "status": "error",
                      "home_file": "", "menu_file": "", "menu_url": "", "n_pdf_links": 0,
                      "error": str(e)[:200]}
        append_log(result)
        print(f"[{i}/{len(todo)}] {result['page_type']:14s} {row.website}")
