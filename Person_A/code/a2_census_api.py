"""
a2_census_api.py - PERSON A, MODALITY: API (Census demographics)

Two census APIs, both from the 2021 Census of Population:

  1. Statistics Canada - 2021 Census Profile Web Data Service (SDMX REST API)
     Level: dissemination area (DA) - the smallest area StatCan publishes for
     (~400-700 people each). For every DA in census division 4806 we request:
        characteristic 1   = Population, 2021
        characteristic 50  = Total private households
        characteristic 229 = Median total income of household in 2020 ($)
     The list of Calgary-area DA codes comes from StatCan's boundary map service.
     Requests are sent in batches of 100 DAs (~21 calls).

  2. City of Calgary Open Data - "2021 Federal Census Population and Dwellings
     by Community" (Socrata SODA API, dataset f9wk-wej9).
     Gives the exact 2021 population of each City community (neighbourhood),
     already matched to the same community codes as the City's boundary map.

Why both? Population is published per community by the City (exact), but
income is not. Income therefore comes from StatCan at DA level and is rolled
up to neighbourhoods in a3_geospatial.py. The DA population totals are also
compared with the City's exact figures as a quality check.

Outputs: data/interim/census_da.csv, data/interim/census_community_city.csv
Run:     python a2_census_api.py
Licences: Statistics Canada Open Licence; Open Government Licence - City of Calgary.
"""

import io

import pandas as pd

from common import CALGARY_CD, INTERIM, RAW, TODAY, get_session, log_step, save_json

SDMX_BASE = "https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/data/STC_CP,DF_DA"
DA_LAYER = ("https://geo.statcan.gc.ca/geo_wa/rest/services/2021/"
            "Cartographic_boundary_files/MapServer/12/query")
CITY_CENSUS = "https://data.calgary.ca/resource/f9wk-wej9.json"
CHARACTERISTICS = {"1": "population_2021", "50": "households_2021",
                   "229": "median_hh_income_2020"}
BATCH = 100
CENSUS_RAW = RAW / "census"
CENSUS_RAW.mkdir(parents=True, exist_ok=True)


DA_LIST_CACHE = CENSUS_RAW / f"da_list_cd{CALGARY_CD}.csv"
SDMX_GEO_CODELIST = "https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/codelist/STC_CP/CL_GEO_DA/latest"


def list_das(session) -> list[str]:
    """DGUIDs of every dissemination area in census division 4806.

    Source 1: StatCan's boundary map service (fast, but the server fails
              intermittently with HTTP 500).
    Source 2: StatCan's SDMX geography codelist (23 MB XML, slower, reliable).
    The result is cached so later runs never need either server."""
    if DA_LIST_CACHE.exists():
        print(f"  using cached DA list {DA_LIST_CACHE.name}")
        return pd.read_csv(DA_LIST_CACHE, dtype=str)["dguid"].tolist()
    dguids = []
    try:
        params = {"where": f"DAUID LIKE '{CALGARY_CD}%'", "outFields": "DAUID,DGUID",
                  "returnGeometry": "false", "f": "json"}
        r = session.get(DA_LAYER, params=params, timeout=120)
        r.raise_for_status()
        dguids = sorted(f["attributes"]["DGUID"] for f in r.json()["features"])
        print(f"  DA list from the boundary service: {len(dguids)}")
    except Exception as e:
        print(f"  boundary service unavailable ({type(e).__name__}); using the SDMX codelist instead")
        r = session.get(SDMX_GEO_CODELIST, timeout=300)
        r.raise_for_status()
        import re
        dguids = sorted(d for d in re.findall(r'<structure:Code id="(2021S0512\d{8})"', r.text)
                        if d[9:13] == CALGARY_CD)
        print(f"  DA list from the SDMX codelist: {len(dguids)}")
    pd.DataFrame({"dguid": dguids}).to_csv(DA_LIST_CACHE, index=False)
    return dguids


def fetch_statcan(session, dguids: list[str]) -> pd.DataFrame:
    """SDMX key = FREQ.GEOGRAPHY.GENDER.CHARACTERISTIC.STATISTIC
    A5 = census frequency, gender 1 = total, statistic 1 = count / value."""
    frames = []
    chars = "+".join(CHARACTERISTICS)
    for i in range(0, len(dguids), BATCH):
        batch = dguids[i:i + BATCH]
        url = f"{SDMX_BASE}/A5.{'+'.join(batch)}.1.{chars}.1"
        r = session.get(url, params={"format": "csv"}, timeout=180)
        r.raise_for_status()
        if r.text.strip() != "NoRecordsFound":
            frames.append(pd.read_csv(io.StringIO(r.text), dtype={"REF_AREA": str}))
        print(f"  StatCan batch {i // BATCH + 1}/{-(-len(dguids) // BATCH)} ok")
    return pd.concat(frames, ignore_index=True)


def fetch_city_census(session) -> list[dict]:
    r = session.get(CITY_CENSUS, params={"$select": "community_code,community_name,total_pop_household",
                                         "$limit": 5000}, timeout=120)
    r.raise_for_status()
    return r.json()


def main():
    session = get_session()

    # ---- 1. Statistics Canada, dissemination areas ---------------------------
    dguids = list_das(session)
    print(f"{len(dguids)} dissemination areas in census division {CALGARY_CD}")
    raw = fetch_statcan(session, dguids)
    raw_path = CENSUS_RAW / "statcan_census_profile_da_cd4806.csv"
    raw.to_csv(raw_path, index=False)

    raw["CHARACTERISTIC"] = raw["CHARACTERISTIC"].astype(str)
    tidy = (raw.pivot_table(index="REF_AREA", columns="CHARACTERISTIC", values="OBS_VALUE",
                            aggfunc="first")
               .rename(columns=CHARACTERISTICS)
               .reindex(columns=list(CHARACTERISTICS.values()))
               .reset_index().rename(columns={"REF_AREA": "dguid"}))
    tidy = pd.DataFrame({"dguid": dguids}).merge(tidy, on="dguid", how="left")
    tidy["dauid"] = tidy["dguid"].str[-8:]
    tidy["date_acquired"] = TODAY
    tidy.to_csv(INTERIM / "census_da.csv", index=False)

    # ---- 2. City of Calgary, communities -----------------------------------------
    city = fetch_city_census(session)
    save_json(city, CENSUS_RAW / f"city_census_2021_by_community_{TODAY}.json")
    city = pd.DataFrame(city).rename(columns={"total_pop_household": "city_census_pop_2021"})
    city["city_census_pop_2021"] = pd.to_numeric(city["city_census_pop_2021"]).round().astype("Int64")
    city["date_acquired"] = TODAY
    city.to_csv(INTERIM / "census_community_city.csv", index=False)

    log_step("a2_census_api",
             statcan_endpoint=SDMX_BASE, statcan_characteristics=CHARACTERISTICS,
             census_vintage="2021 Census of Population (income reference year 2020)",
             dissemination_areas=len(dguids), api_calls_statcan=-(-len(dguids) // BATCH),
             das_with_population=int(tidy["population_2021"].notna().sum()),
             das_income_suppressed=int(tidy["median_hh_income_2020"].isna().sum()),
             city_endpoint=CITY_CENSUS, city_communities=len(city),
             city_total_population=int(city["city_census_pop_2021"].sum()))
    print(f"\nDA table: {len(tidy)} rows | City communities: {len(city)}")
    print(tidy.describe().round(0).to_string())


if __name__ == "__main__":
    main()
