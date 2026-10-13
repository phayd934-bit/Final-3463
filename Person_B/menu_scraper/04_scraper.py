"""Days 8-15: the scraper.
  python 04_scraper.py --batch 1        run one batch (static pages)
  python 04_scraper.py --js             re-run sites logged as js_needed, using Playwright
  python 04_scraper.py --retry          re-run sites logged as error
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


def fetch(url, use_js=False):
    """Return (html or None, is_pdf)."""
    if use_js:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto(url, timeout=30000, wait_until="networkidle")
            html = page.content()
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


def find_links(html, base):
    """First same-site link mentioning 'menu', plus every PDF link on the page."""
    soup = BeautifulSoup(html, "html.parser")
    menu_url, pdfs = None, set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"])
        if href.startswith("mailto:") or href.startswith("tel:"):
            continue
        if href.lower().split("?")[0].endswith(".pdf"):
            pdfs.add(href)
            continue
        same_site = urlparse(href).netloc == urlparse(base).netloc
        if menu_url is None and same_site and "menu" in (a.get_text(" ", strip=True) + href).lower():
            menu_url = href
    return menu_url, sorted(pdfs)


def visible_len(html):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    return len(soup.get_text(" ", strip=True))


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

    menu_url, pdfs = find_links(html, url)
    out["n_pdf_links"] = len(pdfs)
    if pdfs:
        _save_pdf_links(row.restaurant_id, pdfs)

    menu_html = None
    if menu_url and menu_url.rstrip("/") != url.rstrip("/"):
        menu_path = HTML_DIR / f"{key}_menu.html"
        menu_html, _ = cached_fetch(menu_path, menu_url, use_js)
        if menu_html:
            out["menu_file"], out["menu_url"] = menu_path.name, menu_url

    best = menu_html or html
    if visible_len(best) < 300 and not use_js:
        out["page_type"] = "js_needed"
    elif menu_html or "$" in best:
        out["page_type"] = "html_menu"
    elif pdfs:
        out["page_type"] = "pdf_only"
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
    ap.add_argument("--limit", type=int, help="only first N sites (for testing)")
    args = ap.parse_args()

    sample = pd.read_csv(SAMPLE_OK)
    log = read_log()
    if args.js:
        ids = log[log.page_type == "js_needed"].restaurant_id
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
            result = scrape_one(row, args.js)
        except Exception as e:
            result = {"restaurant_id": row.restaurant_id, "url": row.website,
                      "date": date.today().isoformat(), "page_type": "error", "status": "error",
                      "home_file": "", "menu_file": "", "menu_url": "", "n_pdf_links": 0,
                      "error": str(e)[:200]}
        append_log(result)
        print(f"[{i}/{len(todo)}] {result['page_type']:14s} {row.website}")
