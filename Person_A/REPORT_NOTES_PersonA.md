# Report notes – Person A (API, geospatial, transform, Figure 1)

These are draft text and numbers for the group report. All figures come from the run on **8 October 2026**; see `data/logs/acquisition_log.jsonl`. If you re-run, update them from the log.

## Data sources (for the Sources table)

How this maps to the group question — *How do cuisine diversity, price level and dietary options vary across neighbourhoods, and how do they relate to income and transit access?*
- **Neighbourhoods** = the City of Calgary's 313 communities (official boundaries, so every other source can be joined to them).
- **Cuisine diversity** = Shannon index of `cuisine_primary` per community (A).
- **Income** = `nbhd_median_income` and its quartile (A, from the census APIs).
- **Transit access** = `dist_nearest_transit_m` per restaurant, and stop density per community (A, from GTFS).
- **Price level and dietary options** come from B, C and D's menus and are joined to A's table by `restaurant_id`; A then computes `price_tier` and the neighbourhood shares.

| Modality | Source | Access | Licence |
|---|---|---|---|
| API | OpenStreetMap, via the Overpass API (relation 3227127 = City of Calgary) | 1 query; OSM data as of 2026-10-08 18:20 UTC | ODbL 1.0, © OpenStreetMap contributors. Attribution required; a published derived database must stay ODbL. |
| API | Statistics Canada 2021 Census Profile Web Data Service (SDMX REST), dissemination areas | 21 calls of 100 DAs each | Statistics Canada Open Licence |
| API | City of Calgary, *2021 Federal Census Population and Dwellings by Community* (Socrata, `f9wk-wej9`) | 1 call | Open Government Licence – City of Calgary |
| Geospatial | City of Calgary *Community District Boundaries* (`surr-xmvs`), last modified 2026-08-27 | GeoJSON | Open Government Licence – City of Calgary |
| Geospatial | Calgary Transit GTFS static feed (`npk7-z3bj`), service dates 2026-09-29 to 2026-12-20 | `stops.txt` | Open Government Licence – City of Calgary |
| Geospatial | Statistics Canada 2021 cartographic boundary files, dissemination areas (ArcGIS REST) | 9 pages of 250 | Open Government Licence – Canada |
| API (quality check) | City of Calgary *Business Licences* (`vdjc-pybd`) | 2 pages | Open Government Licence – City of Calgary |

## How the data was acquired and joined (Person A)

**OSM.** One Overpass QL query requested every `amenity=restaurant|cafe|fast_food` inside the Calgary boundary relation. It returned 2,645 places. Six were the same place mapped twice (same normalised name within 30 m) and were removed, leaving **2,639**. The ~130 raw OSM cuisine tags were grouped into 22 categories. A place counts as a chain if it carries an OSM `brand` tag or its name appears three or more times in the city (1,181 places).

**Census.** Neighbourhood income isn't published for City communities, so it comes from Statistics Canada at dissemination-area (DA) level:
- 2,059 DAs in census division 4806
- median household income, households and population
- 69 DAs had income suppressed by StatCan

Exact community population came from the City's 2021 Federal Census by Community API.

**Geospatial.** All layers were converted to **EPSG:26911 (NAD83 / UTM 11N)** so that distances are in metres.
- **Restaurants to communities:** each restaurant was placed in its City community by point-in-polygon, with the nearest polygon within 50 m as a fallback. All 2,639 restaurants were assigned.
- **Transit access:** distance to the nearest of 6,220 transit stops (median **84 m**) and the number of stops within 400 m.
- **DAs to communities:** DAs were overlaid on communities and split by area share. Neighbourhood income is the household-weighted mean of the DA medians. This gives income for **219 of 223** residential communities.

**Transform.** For each community the summary computes:
- restaurants per 1,000 residents
- Shannon cuisine diversity, H = −Σ p ln p
- share of chains
- median and mean transit distance
- income quartile, using only communities with ≥ 1,000 residents

After Person D's integration it also computes `price_tier` (citywide thirds of `median_entree_price`) and each dietary flag's share.

## Data quality (Person A's part)
- **Completeness of OSM tags.** Cuisine is missing for 20% of places, website for 56% and opening hours for 60%. Diet tags appear on fewer than 3%, so dietary information has to come from menus (B, C, D).
- **OSM coverage.** Only **37%** of the City's restaurant-type business licences match an OSM place (within 50 m and with a name similarity ≥ 85). 69% of OSM places match a licence. OSM therefore under-counts restaurants, so per-capita figures are lower bounds. The matching rule also misses some true matches, such as numbered companies or different trade names.
- **Income estimate check.**
  - The population re-built from DAs is within 10% of the City's exact count for 61% of communities (median difference 6.5%).
  - The largest errors are in new suburbs, where one DA covers several half-built communities.
  - A one-off spot check against the City's published community profiles found the DA-based income within 10% for 80% of communities (median difference 3.9%).
- **Join integrity.** There are 0 duplicate `restaurant_id`s, 0 restaurants outside the city boundary, and 0 restaurants without a community.
- **Exclusions.** 575 restaurants (22%) sit in industrial areas, parks or communities with fewer than 1,000 residents. They stay in the dataset and in the city-wide counts, but they get no income quartile, so Figures 2 and 3 compare the remaining 78%.
- **Server reliability.** Statistics Canada's boundary map service returned HTTP 500 errors on one run. The scripts retry, fall back to StatCan's SDMX geography list, and cache the result, so a re-run never depends on that server.

## Bias and limitations
- **Volunteer mapping.** OSM is better mapped downtown and in older neighbourhoods than in new suburbs.
- **Workers, not residents.** Restaurants serve workers and visitors as well as residents. Downtown and industrial areas have few residents, so per-resident rates there are misleading. These areas are flagged and hatched on the map rather than ranked.
- **Different dates.** Census data is from 2021 (income from 2020), while the restaurants are a 2026 snapshot. The gap is largest in fast-growing suburbs.
- **Income is approximate.** Neighbourhood income is an estimate, because medians can't be added up exactly across DAs.

## Key observations (Figure 1 and the neighbourhood table)
Out of 189 comparable communities (residential, ≥ 1,000 residents), **32 have no restaurant in OSM**.

Restaurant density **falls as income rises**. The median restaurants per 1,000 residents is:

| Income quartile | Restaurants per 1,000 residents (median) |
|---|---|
| Q1 (lowest) | 2.27 |
| Q2 | 0.82 |
| Q3 | 0.57 |
| Q4 (highest) | 0.24 |

Spearman correlations across communities:
- density and income: ρ = −0.45
- density and transit stop density: ρ = +0.42
- cuisine diversity and income: ρ = −0.20, a weak relationship

Transit access barely separates communities: in 98% of communities with restaurants, every restaurant is within 400 m of a stop (median distance 84 m). Stop *density* (stops per km²) is the better transit measure for the neighbourhood comparison.

Density is highest in Chinatown (19 per 1,000), the Downtown Commercial Core (14) and Hillhurst (11). Lower-income inner-city communities are also the commercial and transit hubs, so income and centrality are confounded. Say this in the report and don't claim that income causes density.

## References (APA 7)
- City of Calgary. (2024). *2021 federal census population and dwellings by community* [Data set]. Open Calgary. https://data.calgary.ca/d/f9wk-wej9
- City of Calgary. (2026). *Calgary business licences* [Data set]. Open Calgary. https://data.calgary.ca/d/vdjc-pybd
- City of Calgary. (2026). *Calgary Transit scheduling data (GTFS)* [Data set]. Open Calgary. https://data.calgary.ca/d/npk7-z3bj
- City of Calgary. (2026). *Community district boundaries* [Data set]. Open Calgary. https://data.calgary.ca/d/surr-xmvs
- OpenStreetMap contributors. (2026). *OpenStreetMap* [Data set; retrieved via the Overpass API]. https://www.openstreetmap.org
- Statistics Canada. (2022). *2021 Census Profile web data service* [Data set]. https://www12.statcan.gc.ca/wds-sdw/2021profile-profil2021-eng.cfm
- Statistics Canada. (2022). *2021 Census – Boundary files: Dissemination areas* [Data set]. https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer
