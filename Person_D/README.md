# Person D: 4th modality (OCR) and integration lead

| Job | Files |
|---|---|
| 4th modality: OCR of image-only menus | `code/d0` to `d4` -> `data/D_ocr_menus.csv` |
| Integration (A + B + C + D) | `code/d5_integrate.py` -> `outputs/D_integrated.csv` |
| Coverage report, data dictionary, checks | `outputs/coverage_*.csv`, `outputs/data_dictionary.csv`, `data/d_log.jsonl` |
| Evidence for the report | `D_integration_and_QA.ipynb`, `figures/`, `REPORT_NOTES_PersonD.md` |

## Run order (from `Person_D/code/`)
```
pip install -r requirements.txt            # + install Tesseract and Poppler, add to PATH
python d0_ocr_targets.py                   # who needs OCR (reads Ella's restaurants_clean.csv)
python d1_find_image_menus.py --html-dir ../../Person_B/menu_scraper/data/raw_html --limit 20   # test
python d1_find_image_menus.py --fetch --tier 1                                                 # polite live run
python d2_ocr_extract.py                   # OCR + parse -> data/D_ocr_menus.csv
python d3_synthetic_test.py                # pipeline sanity test (no internet needed)
python d4_validate_ocr.py make             # 15-restaurant sheet; fill true_* columns BY HAND
python d4_validate_ocr.py score            # accuracy numbers for the report
python d5_integrate.py                     # merge everything -> outputs/D_integrated.csv
jupyter nbconvert --to notebook --execute --inplace ../D_integration_and_QA.ipynb
```
Then Person A runs `python a4_transform.py --integrated "..\..\Person_D\outputs\D_integrated.csv"`.

## Re-running when teammates send more
* Person C's remaining PDF menus: replace `Person_C/output/pdf_menu_items_validated.csv`, re-run `d0` and `d5`.
* Person B updates: replace `data/inputs/restaurants_clean.csv`, re-run `d0` and `d5`.
`d5` is deterministic and takes seconds. `d1`/`d2` cache downloads, so re-runs send no extra requests.

## Rules followed (same as Person B)
robots.txt checked before fetching, 3 s delay, honest user agent with a contact address, platform sites
(Facebook, Instagram, ...) skipped, raw files cached and logged with dates.
