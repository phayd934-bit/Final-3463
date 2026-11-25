"""Day 30: chain vs independent high-protein share (Figure 3).
  python 10_chain_protein_chart.py path/to/integrated_dataset.csv

Saves figures/chain_vs_independent_protein.png next to this script.
  * Denominator = restaurants whose menu was read (HTML, PDF or OCR); no menu is never counted as "no".
  * Whiskers = 95% Wilson confidence interval (works when a group has 0 hits, unlike +/- 1.96 SE).
  * Fisher exact test is computed directly, so scipy is not needed.
"""
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

SURFACE, TEXT, TEXT_2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE = "#1c5cab"  # same blue family as Figures 1 and 2


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def fisher_two_sided(a, b, c, d):
    """2x2 table [[a, b], [c, d]]; two-sided p = sum of tables no more likely than the observed one."""
    r1, c1, n = a + b, a + c, a + b + c + d
    prob = lambda x: math.comb(c1, x) * math.comb(n - c1, r1 - x) / math.comb(n, r1)
    p_obs = prob(a)
    lo, hi = max(0, r1 + c1 - n), min(r1, c1)
    return min(1.0, sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p_obs * (1 + 1e-9)))


df = pd.read_csv(sys.argv[1], low_memory=False)
d = df[df["high_protein_flag"].notna() & df["menu_source"].ne("none")].copy()
d["high_protein_flag"] = d["high_protein_flag"].astype(str).str.lower().eq("true")
d["is_chain"] = d["is_chain"].astype(str).str.lower().eq("true")

rows = []
for is_chain, label in [(False, "Independent"), (True, "Chain")]:
    x = d.loc[d["is_chain"] == is_chain, "high_protein_flag"]
    k, n = int(x.sum()), len(x)
    lo, hi = wilson(k, n)
    rows.append({"group": label, "k": k, "n": n, "share": k / n if n else float("nan"),
                 "ci_low": lo, "ci_high": hi})
g = pd.DataFrame(rows)
print(g.round(3).to_string(index=False))

p = fisher_two_sided(int(g.loc[0, "k"]), int(g.loc[0, "n"] - g.loc[0, "k"]),
                     int(g.loc[1, "k"]), int(g.loc[1, "n"] - g.loc[1, "k"]))
print("Fisher exact p =", round(p, 4))

fig, ax = plt.subplots(figsize=(6, 4.2), dpi=300)
fig.patch.set_facecolor(SURFACE)
ax.set_facecolor(SURFACE)
xs = range(len(g))
ax.bar(xs, g["share"] * 100, width=0.55, color=BLUE, zorder=2)
ax.errorbar(xs, g["share"] * 100,
            yerr=[(g["share"] - g["ci_low"]) * 100, (g["ci_high"] - g["share"]) * 100],
            fmt="none", ecolor=TEXT_2, elinewidth=0.9, capsize=4, capthick=0.9, zorder=3)
for i, r in g.iterrows():
    ax.text(i, r["ci_high"] * 100 + 0.4, f"{r['share'] * 100:.1f}%  ({r['k']} of {r['n']})",
            ha="center", va="bottom", fontsize=8, color=TEXT)
ax.set_xticks(list(xs))
ax.set_xticklabels([f"{r['group']}\nn = {r['n']}" for _, r in g.iterrows()], fontsize=8, color=TEXT_2)
ax.set_ylim(0, max(10, math.ceil(g["ci_high"].max() * 100 / 2) * 2 + 2))
ax.set_ylabel("Restaurants with a high-protein claim (%)", fontsize=8, color=TEXT_2)
ax.yaxis.grid(True, color=GRID, linewidth=0.6, zorder=0)
ax.tick_params(axis="both", length=0, labelsize=7.5, colors=TEXT_2)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(GRID)

fig.text(0.02, 0.96, "High-protein menu claims: chains vs. independents, Calgary",
         fontsize=11, fontweight="bold", color=TEXT, ha="left")
fig.text(0.02, 0.905, f"Share of restaurants whose menu was read. Whiskers = 95% confidence interval. "
         f"Fisher exact p = {p:.2f}.", fontsize=7.5, color=TEXT_2, ha="left")
fig.text(0.02, 0.025, "Flag = menu claim or gram figure; not verified nutrition. Sources: restaurant websites, "
         "PDF menus and OCR of image menus (Nov 2026);\nOpenStreetMap contributors (ODbL). "
         "Chain = OSM brand tag or same name at 3+ Calgary locations.", fontsize=6, color=TEXT_2, ha="left")
fig.subplots_adjust(left=0.11, right=0.98, top=0.83, bottom=0.2)

out = Path(__file__).resolve().parent / "figures" / "chain_vs_independent_protein.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, facecolor=SURFACE)
print("Saved", out)
