# Person B: Scraping Workstream, Combined Schedule

Your 31 days collapse into 11 work sessions. Real deadlines to others stay on their ORIGINAL day numbers
(finishing early is fine, finishing late blocks them).

| Session | Original days | Time | Do | Files | Send / depends on |
|---|---|---|---|---|---|
| 1 | 1-2 (+ 7 early) | ~2.5h | Confirm schema, set up Python, folders. `keywords.py` is already drafted | requirements.txt, config.py, keywords.py | **Send keywords.py to Person C now** (due Day 7). Ask Person A for the OSM list date |
| 2 | 3-5 | ~3h | Sample, then robots.txt check | 01_make_sample.py, 02_check_robots.py | **Needs Person A's CSV.** Read ToS by hand for doubtful sites |
| 3 | 6 | ~1.5h | Probe 20 sites; tweak keywords if you see misses | 03_probe_sites.py | Send the final keywords.py to C if changed |
| 4 | 8-9 | ~3h | Scraper plus menu-link finding and error handling | 04_scraper.py | Test with `--batch 1 --limit 10` |
| 5 | 10-11 | ~2.5h | Run batch 1, send PDF links, install Playwright | (run 04) | **Send data/logs PDF links to C (Day 10)** |
| 6 | 12-15 | ~3h | Batches 2-4 (about 30 min total of waiting), JS pass, retry, stats, freeze | 05_report_and_freeze.py | **Send pdf_links_for_person_C.csv to C (Day 15)** |
| 7 | 16-19 | ~4h | Parser, price tests, dietary and protein flags | extractors.py, tests/test_extractors.py | Spare buffer goes here |
| 8 | 20-22 | ~3h | Cuisine inference, full run, build table | 06_run_extraction.py, 07_build_table.py | **Send restaurants_raw.csv to D (Day 22)** |
| 9 | 23-25 | ~4.5h, two sittings | Manual validation, score, fix repeat errors | 08_validation.py | **Send accuracy rate to team (Day 25)** |
| 10 | 26-28 | ~3.5h | Clean, missing-value doc, data dictionary | 09_clean.py | **Send restaurants_clean.csv to D (Day 27)**; dictionary Day 28 |
| 11 | 29-31 | ~4h | Report, chart, slides | 10_chain_protein_chart.py | Needs D's integrated dataset |

## Commands, in order
```
pip install -r requirements.txt
python 01_make_sample.py
python 02_check_robots.py
python 03_probe_sites.py
python 04_scraper.py --batch 1 --limit 10      # test first
python 04_scraper.py --batch 1                 # then 2, 3, 4
playwright install chromium                    # Session 5
python 04_scraper.py --js                      # JS-heavy sites
python 04_scraper.py --retry
python 05_report_and_freeze.py
python tests/test_extractors.py
python 06_run_extraction.py
python 07_build_table.py
python 08_validation.py make                   # fill sheets by hand
python 08_validation.py score
python 09_clean.py
python 10_chain_protein_chart.py path/to/integrated.csv
```

## What to know before combining
- **Don't combine across a dependency.** Session 2 can't start until Person A delivers, and Session 11 needs Person D's integrated data.
- **Validation (Session 9) is manual.** Don't squeeze it below about 4 hours.
- **Scraping is faster than the plan assumes.** At 3 s delay and 2 requests per site, 250 sites takes ~25-30 min. Playwright sites are slower.
- **Keep the 3 s delay.** Batches don't need to be shorter, but do keep the delay.
- **Cached HTML is reused,** so re-running costs nothing and sends no extra requests.
- **Chains share websites.** Cache is keyed by URL, so a chain's site is fetched once but every location gets its own row.
- Spare days: keep one after Session 6 and one after Session 8.

## Assumptions about Person A's file (data/osm_restaurants.csv)
Columns: restaurant_id, name, lat, lon, cuisine, brand, website, neighborhood_id.
Optional: diet:vegan, diet:halal, diet:gluten_free (merged with scraped flags if present).
If names differ, edit 01_make_sample.py and 07_build_table.py.

## Your data dictionary entries (Day 28)
| Field | Meaning | Missing means |
|---|---|---|
| menu_source | html / pdf / none; where menu text came from | none = no menu text obtained |
| n_menu_items | priced items found after cleaning | not scraped or no prices |
| median_entree_price | median of all priced items kept (not entrees only; regex cannot separate entrees) | unknown, never 0 |
| vegan_option, halal_option, gluten_free_option | keyword on menu page OR OSM diet tag | NaN if no menu scraped |
| high_protein_flag | menu claim ("high protein", etc.) or "Ng ... protein"; marketing claim, not verified nutrition | NaN if no menu scraped |
| date_acquired | date the page was fetched | |
