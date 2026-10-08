"""
a1_osm_api.py - PERSON A, MODALITY: API (OpenStreetMap Overpass API)

What it does
  1. Sends ONE Overpass QL query for every amenity=restaurant, cafe and
     fast_food inside the City of Calgary boundary (OSM relation 3227127).
  2. Saves the raw JSON response unchanged          -> data/raw/osm/
  3. Flattens it to one row per place               -> data/interim/osm_restaurants.csv
     with name, coordinates, cuisine, brand, diet:* tags, opening hours, website.
  4. Cleans it:
       - removes duplicates (same place mapped as a point AND a building outline,
         i.e. same normalised name within 30 m; the record with more tags is kept)
       - standardises ~130 raw cuisine values into ~22 groups (cuisine_primary)
       - is_chain = has an OSM brand tag OR the name appears 3+ times in Calgary
  5. Logs the query, the time it ran and the OSM data timestamp (data vintage).

Run:  python a1_osm_api.py
Licence: (c) OpenStreetMap contributors, ODbL 1.0 - attribution required; a
         published database built from it must also be shared under ODbL.
"""

import time

import pandas as pd

from common import (CALGARY_OVERPASS_AREA, INTERIM, RAW, TODAY, get_session, haversine_m,
                    log_step, normalize_name, save_json, standardize_cuisine)

# Public Overpass servers run the same software; try them in order.
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

QUERY = f"""
[out:json][timeout:180];
area(id:{CALGARY_OVERPASS_AREA})->.calgary;
nwr["amenity"~"^(restaurant|cafe|fast_food)$"](area.calgary);
out center tags;
"""
DUPLICATE_DISTANCE_M = 30
CHAIN_MIN_LOCATIONS = 3


def run_query():
    session = get_session()
    for attempt in range(3):
        for url in OVERPASS_ENDPOINTS:
            try:
                print(f"Querying {url} ...")
                r = session.post(url, data={"data": QUERY}, timeout=240)
                if r.status_code == 200:
                    return r.json(), url
                print(f"  HTTP {r.status_code} - trying the next server")
            except Exception as e:
                print(f"  failed ({type(e).__name__}) - trying the next server")
        time.sleep(20 * (attempt + 1))
    raise RuntimeError("All Overpass servers failed - try again in a few minutes.")


def first_tag(tags, *keys):
    for k in keys:
        if tags.get(k):
            return tags[k]
    return None


def flatten(elements) -> pd.DataFrame:
    rows = []
    for el in elements:
        t = el.get("tags", {})
        rows.append({
            "restaurant_id": f"{el['type']}/{el['id']}",     # e.g. node/123456 (shared key)
            "name": t.get("name"),
            "amenity_type": t.get("amenity"),
            "lat": el.get("lat", el.get("center", {}).get("lat")),
            "lon": el.get("lon", el.get("center", {}).get("lon")),
            "cuisine_raw": t.get("cuisine"),
            "brand": t.get("brand"),
            "website": first_tag(t, "website", "contact:website", "url"),
            "opening_hours": t.get("opening_hours"),
            "osm_diet_vegan": t.get("diet:vegan"),
            "osm_diet_vegetarian": t.get("diet:vegetarian"),
            "osm_diet_halal": t.get("diet:halal"),
            "osm_diet_gluten_free": t.get("diet:gluten_free"),
            "addr_housenumber": t.get("addr:housenumber"),
            "addr_street": t.get("addr:street"),
            "n_tags": len(t),
        })
    return pd.DataFrame(rows)


def remove_duplicates(df):
    df = df.sort_values("n_tags", ascending=False).reset_index(drop=True)
    df["_key"] = df["name"].map(normalize_name)
    drop = set()
    for _, g in df[df["_key"] != ""].groupby("_key"):
        idx = list(g.index)
        for i, a in enumerate(idx):
            if a in drop:
                continue
            for b in idx[i + 1:]:
                if b not in drop and haversine_m(df.at[a, "lat"], df.at[a, "lon"],
                                                 df.at[b, "lat"], df.at[b, "lon"]) <= DUPLICATE_DISTANCE_M:
                    drop.add(b)
    return df.drop(index=list(drop)).drop(columns="_key"), len(drop)


def main():
    data, endpoint = run_query()
    raw_path = RAW / "osm" / f"osm_food_raw_{TODAY}.json"
    save_json(data, raw_path)

    df = flatten(data["elements"])
    n_raw = len(df)
    df = df.dropna(subset=["lat", "lon"])
    df, n_dupes = remove_duplicates(df)

    # --- cleaning -------------------------------------------------------------
    df["cuisine_primary"] = df["cuisine_raw"].map(standardize_cuisine)
    df["website"] = df["website"].str.strip()
    no_scheme = df["website"].notna() & ~df["website"].str.startswith("http", na=False)
    df.loc[no_scheme, "website"] = "https://" + df.loc[no_scheme, "website"]
    name_key = df["name"].map(normalize_name)
    name_counts = name_key[name_key != ""].value_counts()       # ignore blank / unnamed
    df["is_chain"] = df["brand"].notna() | (name_key.map(name_counts).fillna(0) >= CHAIN_MIN_LOCATIONS)
    df["date_acquired"] = TODAY

    out = INTERIM / "osm_restaurants.csv"
    df.drop(columns="n_tags").sort_values("restaurant_id").to_csv(out, index=False)
    log_step("a1_osm_api", endpoint=endpoint, query=" ".join(QUERY.split()),
             osm_data_timestamp=data.get("osm3s", {}).get("timestamp_osm_base"),
             records_raw=n_raw, duplicates_removed=n_dupes, records_clean=len(df),
             with_website=int(df["website"].notna().sum()),
             cuisine_missing_share=round(float(df["cuisine_primary"].isna().mean()), 3),
             chains=int(df["is_chain"].sum()), raw_file=raw_path.name, output=out.name)
    print(f"\nSaved {len(df)} places -> {out}")
    print(df["amenity_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
