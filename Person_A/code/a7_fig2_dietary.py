"""
a7_fig2_dietary.py - PERSON A, Figure 2: dietary options by neighbourhood income quartile

  figures/fig2_dietary_by_income_quartile.png

Reads outputs/restaurants_transformed.csv (made by a4_transform.py --integrated).
Answers the "dietary options vs income" part of the focal question.

Design choices (so they can be explained in the report):
  * Small multiples: one panel per dietary option (vegan, halal, gluten-free,
    high-protein), same 0-100% axis, so panels compare directly.
  * Quartiles are ordered, so they share ONE hue (blue), light -> dark = higher income.
  * Each bar = share of restaurants WHOSE MENU WAS READ that offer the option.
    Restaurants with no menu data are left out of the denominator, never counted as "no".
  * Thin whiskers = 95% Wilson confidence interval; n under every bar. The menu
    sample is small (Q4 especially), so the intervals matter more than the bar heights.
  * Restaurants in non-comparable neighbourhoods (industrial, parks, < 1,000 residents)
    have no income quartile and are not shown, as in Figure 1.
Run:  python a7_fig2_dietary.py
"""

import math

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from common import FIGURES, OUTPUTS, log_step  # noqa: E402

SURFACE = "#fcfcfb"
TEXT, TEXT_2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
QUARTILES = ["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"]
SHORT = ["Q1\nlowest", "Q2", "Q3", "Q4\nhighest"]
# ordinal blue ramp, light -> dark = higher income (same blues as Figure 1)
BLUES = ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
FLAGS = [("vegan_option", "Vegan"), ("halal_option", "Halal"),
         ("gluten_free_option", "Gluten-free"), ("high_protein_flag", "High-protein claim")]


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def to_bool(s):
    return s.map({True: True, False: False, "True": True, "False": False})


def main():
    rest = pd.read_csv(OUTPUTS / "restaurants_transformed.csv", low_memory=False)
    menu = rest[rest["has_menu_data"].astype(str) == "True"]
    menu = menu[menu["nbhd_income_quartile"].isin(QUARTILES)]

    rows = []
    for flag, label in FLAGS:
        for q in QUARTILES:
            x = to_bool(menu.loc[menu["nbhd_income_quartile"] == q, flag]).dropna()
            k, n = int(x.sum()), len(x)
            lo, hi = wilson(k, n)
            rows.append({"option": label, "quartile": q, "n": n, "k": k,
                         "share": k / n if n else float("nan"), "ci_low": lo, "ci_high": hi})
    tab = pd.DataFrame(rows)
    tab.round(3).to_csv(OUTPUTS / "fig2_dietary_by_income_quartile_long.csv", index=False)

    fig, axes = plt.subplots(1, 4, figsize=(9.6, 4.4), dpi=300, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (flag, label) in zip(axes, FLAGS):
        t = tab[tab["option"] == label].reset_index(drop=True)
        ax.set_facecolor(SURFACE)
        ax.bar(range(4), t["share"] * 100, width=0.72, color=BLUES, zorder=2)
        ax.errorbar(range(4), t["share"] * 100,
                    yerr=[(t["share"] - t["ci_low"]) * 100, (t["ci_high"] - t["share"]) * 100],
                    fmt="none", ecolor=TEXT_2, elinewidth=0.8, capsize=2.5, capthick=0.8, zorder=3)
        for i, r in t.iterrows():
            ax.text(i, r["ci_high"] * 100 + 2, f"{r['share'] * 100:.0f}%", ha="center", va="bottom",
                    fontsize=7, color=TEXT)
        ax.set_xticks(range(4))
        ax.set_xticklabels([f"{s}\nn={n}" for s, n in zip(SHORT, t["n"])], fontsize=6.5, color=TEXT_2)
        ax.set_title(label, fontsize=9, fontweight="bold", color=TEXT, loc="left")
        ax.set_ylim(0, 100)
        ax.yaxis.grid(True, color=GRID, linewidth=0.6, zorder=0)
        ax.tick_params(axis="both", length=0, labelsize=7, colors=TEXT_2)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
    axes[0].set_ylabel("Share of restaurants with a menu read (%)", fontsize=7.5, color=TEXT_2)

    fig.text(0.015, 0.965, "Dietary options by neighbourhood income quartile, Calgary",
             fontsize=12, fontweight="bold", color=TEXT, ha="left")
    fig.text(0.015, 0.915, "Share of restaurants whose menu was read (HTML, PDF or OCR) that offer each option. "
             "Whiskers = 95% confidence interval; n = restaurants per bar.",
             fontsize=8, color=TEXT_2, ha="left")
    fig.text(0.015, 0.025, "Sources: menus scraped from restaurant websites, PDF menus and OCR of image menus "
             "(Nov 2026); OpenStreetMap contributors (ODbL); Statistics Canada 2021 Census; City of Calgary "
             "Open Data.\nIncome quartiles cover residential communities with >= 1,000 residents. "
             "'High-protein' is a menu marketing claim, not verified nutrition.",
             fontsize=6, color=TEXT_2, ha="left")
    fig.subplots_adjust(left=0.07, right=0.99, top=0.82, bottom=0.2, wspace=0.12)
    out = FIGURES / "fig2_dietary_by_income_quartile.png"
    fig.savefig(out, facecolor=SURFACE)
    plt.close(fig)
    print(f"saved {out}")
    print(tab.round(3).to_string(index=False))

    log_step("a7_fig2_dietary", figure=out.name, restaurants_with_menu_in_quartiles=len(menu),
             n_by_quartile=menu["nbhd_income_quartile"].value_counts().reindex(QUARTILES).tolist())


if __name__ == "__main__":
    main()
