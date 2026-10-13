"""Day 15: success rate, complete PDF link list for Person C, freeze raw HTML."""
import os
import pandas as pd
from config import *

log = read_log()
total = len(log)
print("Sites attempted:", total)
print(log["page_type"].value_counts().to_string())
usable = log["page_type"].eq("html_menu").sum()
print(f"\nScrape success rate (html_menu / attempted): {usable}/{total} = {usable/total:.1%}")
print(f"Any page fetched (status ok): {(log.status == 'ok').mean():.1%}")

if PDF_LINKS.exists():
    pdfs = pd.read_csv(PDF_LINKS).drop_duplicates(["restaurant_id", "pdf_url"])
    pdfs.to_csv(DATA / "pdf_links_for_person_C.csv", index=False)
    print(f"\n{len(pdfs)} PDF links for {pdfs.restaurant_id.nunique()} restaurants -> data/pdf_links_for_person_C.csv")

# Freeze: read-only files + manifest, so extraction always runs on the same snapshot.
files = sorted(HTML_DIR.glob("*.html"))
for f in files:
    os.chmod(f, 0o444)
pd.DataFrame({"file": [f.name for f in files], "bytes": [f.stat().st_size for f in files]}).to_csv(
    DATA / "raw_html_manifest.csv", index=False)
print(f"Froze {len(files)} HTML files.")
