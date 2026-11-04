# Team data contract (SCHEMA)

This file implements the blueprint's Day-1 risk fix: everyone agrees on the key and the column names, so outputs merge cleanly.

## The shared key
`restaurant_id` is the OSM element id, e.g. `node/2246436421` or `way/123456`. It comes from Person A's `restaurants_base.csv`.

- Every person's restaurant-level file **must** contain `restaurant_id`, copied exactly.
- Don't invent new ids. A restaurant that isn't in the base table can't be joined.
- Use **one row per restaurant** in each file you hand to D.

## Files and owners

| Owner | File | Rows | Notes |
|---|---|---|---|
| A | `handoff/restaurants_base.csv` | 2,639 restaurants, cafés and fast-food places | Master list. Everyone joins to this. |
| A | `handoff/scrape_candidates.csv` | 1,166 with a website | Input for B's sample. Includes `neighborhood_id`, `nbhd_income_quartile`, `website_host`, `platform_site`, plus the raw OSM tags B asked for: `cuisine`, `diet:vegan`, `diet:halal`, `diet:gluten_free`, `brand` (exact OSM values; blank = not tagged, never "no"). |
| A | `handoff/neighborhoods.csv` / `.gpkg` | 313 City communities | Demographics plus the neighbourhood summary. |
| B | `B_html_menus.csv` | one per scraped restaurant | Menu fields below, with `menu_source = "html"`. |
| C | `C_pdf_menus.csv` | one per restaurant with a PDF menu | Menu fields below, with `menu_source = "pdf"`. |
| D | `D_ocr_menus.csv` | one per restaurant with an image menu | Menu fields below, with `menu_source = "ocr"`. |
| D | `D_integrated.csv` | one per restaurant | B + C + D merged onto the base table. A then runs `a4_transform.py --integrated D_integrated.csv`. |

## Columns Person A delivers (`restaurants_base.csv`)

| Column | Type | Source | Meaning |
|---|---|---|---|
| restaurant_id | string | OSM API | Shared key |
| name | string | OSM API | Name as mapped (0.6% blank) |
| lat, lon | float | OSM API | WGS84; buildings use their centre point |
| amenity_type | category | OSM API | restaurant / fast_food / cafe |
| is_chain | bool | OSM API, derived | Has a `brand` tag, or the same name appears 3+ times in Calgary |
| brand | string | OSM API | Blank for independents |
| cuisine_primary | category | OSM API | 22 standard groups (20% blank). B may fill blanks from menu keywords. |
| cuisine_raw | string | OSM API | Original OSM value, e.g. `pizza;italian` |
| website | string | OSM API | 44% of places have one |
| opening_hours | string | OSM API | OSM format (60% blank) |
| osm_diet_vegan / _vegetarian / _halal / _gluten_free | string | OSM API | OSM diet tags (`yes`/`only`/`no`). Mostly blank. D ORs these with menu flags. |
| neighborhood_id | string | Geospatial | City community code, e.g. `BLN` (Beltline). "Neighbourhood" in the blueprint = a City of Calgary community (313 in total). |
| neighborhood_name | string | Geospatial | e.g. `BELTLINE` |
| sector | string | Geospatial | City sector |
| dist_nearest_transit_m | float | Geospatial (GTFS) | Metres to the nearest Calgary Transit stop |
| stops_within_400m | int | Geospatial (GTFS) | Stops within a 5-minute walk |
| nbhd_median_income | float | Census API + geospatial | Neighbourhood median household income, 2020 (estimate; see the report notes) |
| nbhd_pop_density | float | Census API + geospatial | Residents per km² |
| date_acquired | date | Provenance | When A downloaded it |
| source_flags | string | Provenance | e.g. `osm_api;geospatial;census_api`. B, C and D append theirs. |

## Menu columns B, C and D must use (identical names)

| Column | Type | Rule |
|---|---|---|
| restaurant_id | string | From `restaurants_base.csv` |
| menu_source | category | `html` / `pdf` / `ocr`, or `none` if no menu was found |
| n_menu_items | int | Number of prices extracted |
| median_entree_price | float, CAD | Typical **main-dish** price. Leave out sides, drinks and add-ons. A test run on Oct 1 found that the median of every price on a menu falls to about $5–8 because of these, so take the median of prices ≥ $8, or the 75th percentile of all prices. State which one the team uses. |
| vegan_option, halal_option, gluten_free_option | bool | `True`/`False`; leave blank if no menu text was read |
| high_protein_flag | bool | A "high protein / protein bowl …" claim, or "NN g protein" |
| date_acquired | date | When the page or file was fetched |

Booleans can be written as True/False, yes/no or 1/0. A's script accepts all of them.

## Missing values and exclusions (how A handled them)

| Field | Blank means | What A did |
|---|---|---|
| `cuisine_primary` (20% blank) | OSM has no cuisine tag | Left blank. B can fill from menu keywords. Blank cuisines are excluded from the diversity index. |
| `website` (56% blank) | No website tag in OSM | Left blank. Only places with a website are scrape candidates. |
| `brand` (64% blank) | Independent, or chain without a brand tag | `is_chain` also uses "same name 3+ times in Calgary". Unnamed places are never flagged as chains. |
| `osm_diet_*` (97%+ blank) | Not tagged | Blank, not "no". D should treat blank as unknown. |
| `nbhd_median_income` (4% blank) | Neighbourhood has no census income (industrial, park, new suburb, or StatCan suppressed it) | Left blank. 69 of 2,059 DAs had income suppressed by StatCan. |
| `nbhd_income_quartile` (in `scrape_candidates.csv`) | Neighbourhood is industrial, a park, or has fewer than 1,000 residents (575 restaurants, 22%) | Blank. Income quartiles are only meaningful for residential communities. Figure 2 compares the other 78%. |
| `name` (0.6% blank) | Unnamed in OSM | Kept. The place still counts in totals. |
| Duplicates | Same name within 30 m (6 cases) | Removed, keeping the record with more tags. |

`platform_site = True` in `scrape_candidates.csv` marks links to Facebook, Instagram, Google Sites and similar (8 places). Their terms forbid scraping, so B should skip them.

## Sampling tip for Person B
Only 72 of the 1,166 website candidates are in the **highest-income quartile** (Q1 has 472). If the sample is only spread across neighbourhoods, Q4 ends up with very few menus, and Figure 2 can't compare it. Sample by `nbhd_income_quartile` instead, for example about 60 per quartile with all Q4 candidates included. Within each quartile, spread the sample across neighbourhoods.
