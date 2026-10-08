# Person A – API, Geospatial, Transform and Choropleth

These are Person A's duties from the group blueprint. A collects the restaurant list and the neighbourhood context, joins everything to Calgary's communities, makes the files the rest of the team builds on, and draws Figure 1.

## Folder
```
Person_A/
  code/       the scripts (run in order a1 -> a6)
  data/raw/       API responses exactly as received
  data/interim/   cleaned tables from each step
  data/logs/      acquisition_log.jsonl: what was downloaded, when, how many, data vintage
  handoff/    FOR TEAMMATES: restaurants_base.csv, scrape_candidates.csv,
              neighborhoods.csv/.gpkg, SCHEMA.md (the team data contract)
  figures/    fig1_restaurants_per_1000.png, fig1b_cuisine_diversity.png
  outputs/    filled after Person D integrates (price_tier, dietary shares, Fig 2/3 tables)
  REPORT_NOTES_PersonA.md   text and numbers for Person A's parts of the report
```

## Scripts
| Script | Blueprint step | What it does |
|---|---|---|
| `a1_osm_api.py` | API (OSM) | One Overpass query for every restaurant, café and fast-food place in Calgary. Removes duplicates, standardises cuisine, flags chains. |
| `a2_census_api.py` | API (Census) | **Statistics Canada** Census Profile API: population, households and median household income for 2,059 dissemination areas. **City of Calgary** API: exact 2021 population of each community. |
| `a3_geospatial.py` | Geospatial | Community boundaries, Calgary Transit GTFS stops and StatCan DA boundaries, all in EPSG:26911. Assigns each restaurant to a neighbourhood and measures distance to transit. Rolls DA income up to neighbourhoods. |
| `a4_transform.py` | Step 4 Transform | Builds the handoff files and the neighbourhood summary: restaurants per 1,000 residents, Shannon cuisine diversity, share of chains, transit distance, income quartile. With `--integrated` it adds `price_tier` and the dietary shares. |
| `a5_choropleth.py` | Figure 1 | Choropleth maps of restaurants per 1,000 residents and of cuisine diversity. |
| `a6_licence_check.py` | Data quality (optional) | Compares OSM with the City's business licences to measure how complete OSM is. |

## Run it (Windows)
1. Double-click **`code\setup_windows.bat`**. You only do this once. It installs Python packages into `code\.venv`.
2. Double-click **`code\run_person_a.bat`**. It takes about 3–5 minutes and needs internet.
3. After Person D sends the integrated file, run `code\run_person_a.bat --integrated "path\to\D_integrated.csv"`.

All three APIs are free and need no key. Some government servers fail now and then, so the scripts retry automatically, waiting up to about a minute.
