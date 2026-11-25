"""
a5_choropleth.py - PERSON A, Figure 1: choropleth maps of Calgary neighbourhoods

  figures/fig1_restaurants_per_1000.png   restaurants per 1,000 residents
  figures/fig1b_cuisine_diversity.png     Shannon cuisine diversity (>= 3 restaurants)

Design choices (so they can be explained in the report):
  * ONE hue, light -> dark = more (sequential scale), never a rainbow.
  * A few rounded classes instead of a continuous scale - easier to read in print.
  * Neighbourhoods where the measure is not meaningful (industrial, parks, or
    fewer than 1,000 residents; or < 3 restaurants for diversity) are shown in
    hatched grey and listed in the legend, rather than coloured as if they were low.
  * Thin white borders between neighbourhoods; labels only for the top three.

Reads handoff/neighborhoods.gpkg (made by a4_transform.py), or
outputs/neighborhood_summary.gpkg if it exists (after Person D's integration).
Run:  python a5_choropleth.py
"""

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from common import FIGURES, HANDOFF, OUTPUTS, TODAY, latest_log, log_step  # noqa: E402

SURFACE = "#fcfcfb"
TEXT, TEXT_2 = "#0b0b0b", "#52514e"
# Sequential blue ramp (light -> dark = more). 5 and 4 classes use evenly spaced steps.
RAMP = {5: ["#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"],
        4: ["#b7d3f6", "#5598e7", "#1c5cab", "#0d366b"]}
NA_FILL, NA_EDGE = "#e9e8e4", "#b5b3ad"


def load():
    path = OUTPUTS / "neighborhood_summary.gpkg"
    if not path.exists():
        path = HANDOFF / "neighborhoods.gpkg"
    return gpd.read_file(path), path


# Date the OSM data was downloaded (from the log), not the date the map was drawn
RETRIEVED = latest_log().get("a1_osm_api", {}).get("timestamp", TODAY)[:10]


def classify(values, breaks):
    """Return class index 0..len(breaks) for each value (breaks = upper limits)."""
    def one(v):
        for i, b in enumerate(breaks):
            if v <= b:
                return i
        return len(breaks)
    return values.map(one)


def draw(gdf, value_col, excluded_mask, breaks, labels, title, subtitle, legend_title, outfile):
    fig, ax = plt.subplots(figsize=(7.2, 8.2), dpi=300)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    shown = gdf[~excluded_mask].copy()
    shown["cls"] = classify(shown[value_col], breaks)
    blues = RAMP[len(labels)]
    for i, colour in enumerate(blues):
        part = shown[shown["cls"] == i]
        if len(part):
            part.plot(ax=ax, color=colour, edgecolor=SURFACE, linewidth=0.35)
    gdf[excluded_mask].plot(ax=ax, color=NA_FILL, edgecolor=SURFACE, linewidth=0.35,
                            hatch="////", zorder=1)
    # hatch colour is taken from the edge colour in matplotlib -> draw hatch layer separately
    gdf[excluded_mask].plot(ax=ax, facecolor="none", edgecolor=NA_EDGE, linewidth=0, hatch="////")

    # selective direct labels: top three values only, offset to the east and
    # nudged apart vertically so they never overlap (units = metres, EPSG:26911)
    top = shown.nlargest(3, value_col)
    placed = []
    for _, row in sorted(top.iterrows(), key=lambda r: -r[1].geometry.representative_point().y):
        p = row.geometry.representative_point()
        tx, ty = p.x + 5500, p.y
        for (px, py) in placed:
            if abs(tx - px) < 12000 and abs(ty - py) < 2600:
                ty = py - 2600
        placed.append((tx, ty))
        ax.annotate(f"{row['neighborhood_name'].title()}  {row[value_col]:.1f}", xy=(p.x, p.y),
                    xytext=(tx, ty), textcoords="data", fontsize=6.5, color=TEXT, va="center",
                    arrowprops=dict(arrowstyle="-", color=TEXT_2, lw=0.5),
                    bbox=dict(boxstyle="round,pad=0.25", fc=SURFACE, ec="none", alpha=0.9))

    handles = [Patch(facecolor=blues[i], edgecolor="none", label=lab) for i, lab in enumerate(labels)]
    handles.append(Patch(facecolor=NA_FILL, edgecolor=NA_EDGE, hatch="////",
                         label="Not comparable (see subtitle)"))
    leg = ax.legend(handles=handles, title=legend_title, loc="lower left", frameon=False,
                    fontsize=7, title_fontsize=7.5, labelcolor=TEXT)
    leg.get_title().set_color(TEXT)
    ax.set_axis_off()
    fig.text(0.04, 0.965, title, fontsize=12, fontweight="bold", color=TEXT, ha="left")
    fig.text(0.04, 0.94, subtitle, fontsize=8, color=TEXT_2, ha="left")
    fig.text(0.04, 0.025, "Sources: OpenStreetMap contributors (ODbL), Overpass API; City of Calgary "
             "Open Data (community boundaries, 2021 Federal Census by Community);\nStatistics Canada "
             f"2021 Census. Restaurants = restaurant, cafe and fast-food places. Data retrieved {RETRIEVED}.",
             fontsize=6, color=TEXT_2, ha="left")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.06)
    fig.savefig(outfile, facecolor=SURFACE)
    plt.close(fig)
    print(f"saved {outfile}")


def main():
    gdf, src = load()
    not_comparable = gdf["low_residential_flag"].astype(str).str.lower().isin(["true", "1"])

    # ---- Figure 1: restaurants per 1,000 residents ------------------------------
    draw(gdf, "restaurants_per_1000", not_comparable | gdf["restaurants_per_1000"].isna(),
         breaks=[0, 1, 2.5, 5], labels=["0", "0.1 – 1", "1 – 2.5", "2.5 – 5", "more than 5"],
         title="Restaurants per 1,000 residents, Calgary communities",
         subtitle="Restaurants are concentrated in and around the downtown core. Hatched: industrial, "
                  "park or < 1,000 residents.",
         legend_title="Restaurants per 1,000 residents", outfile=FIGURES / "fig1_restaurants_per_1000.png")

    # ---- Figure 1b: cuisine diversity --------------------------------------------
    few = gdf["n_restaurants"].fillna(0) < 3
    draw(gdf, "cuisine_diversity", not_comparable | few | gdf["cuisine_diversity"].isna(),
         breaks=[1.0, 1.5, 2.0], labels=["up to 1.0", "1.0 – 1.5", "1.5 – 2.0", "more than 2.0"],
         title="Cuisine diversity (Shannon index), Calgary communities",
         subtitle="Higher = restaurants spread over more cuisine types. Hatched: industrial, park, "
                  "< 1,000 residents or < 3 restaurants.",
         legend_title="Shannon diversity index", outfile=FIGURES / "fig1b_cuisine_diversity.png")

    log_step("a5_choropleth", figures=["fig1_restaurants_per_1000.png", "fig1b_cuisine_diversity.png"],
             comparable_neighbourhoods=int((~not_comparable).sum()),
             source_layer=f"{src.parent.name}/{src.name}", data_retrieved=RETRIEVED)


if __name__ == "__main__":
    main()
