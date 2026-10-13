"""Day 6: test 15-20 sites and classify them (plain / js / pdf / error).
Output: data/probe_results.csv. Paste the counts into your notes; they decide how much Playwright work you need.
"""
import time
import pandas as pd
import requests
from bs4 import BeautifulSoup
from config import *
from keywords import PRICE_RE

sample = pd.read_csv(SAMPLE_OK).sample(20, random_state=SEED)
rows = []
for _, r in sample.iterrows():
    kind, note = "error", ""
    try:
        resp = requests.get(r.website, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for t in soup(["script", "style"]):
            t.decompose()
        text = soup.get_text(" ", strip=True)
        pdfs = [a["href"] for a in soup.find_all("a", href=True) if a["href"].lower().split("?")[0].endswith(".pdf")]
        has_menu_link = any("menu" in (a.get_text() + a["href"]).lower() for a in soup.find_all("a", href=True))
        if len(text) < 500:
            kind = "js_needed"
        elif pdfs and not PRICE_RE.search(text):
            kind = "pdf_only"
        else:
            kind = "plain"
        note = f"text_len={len(text)} prices_on_home={len(PRICE_RE.findall(text))} menu_link={has_menu_link} pdfs={len(pdfs)}"
    except Exception as e:
        note = str(e)[:120]
    rows.append({"restaurant_id": r.restaurant_id, "url": r.website, "kind": kind, "note": note})
    print(kind, r.website)
    time.sleep(DELAY_SECONDS)

out = pd.DataFrame(rows)
out.to_csv(DATA / "probe_results.csv", index=False)
print("\n", out["kind"].value_counts().to_string())
