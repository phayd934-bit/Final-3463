"""Day 30: chain vs independent high-protein share.
  python 10_chain_protein_chart.py path/to/integrated_dataset.csv
"""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv(sys.argv[1])
d = df[df["high_protein_flag"].notna() & df["menu_source"].ne("none")].copy()
d["high_protein_flag"] = d["high_protein_flag"].astype(str).str.lower().eq("true")
d["is_chain"] = d["is_chain"].astype(str).str.lower().eq("true")

g = d.groupby("is_chain")["high_protein_flag"].agg(["mean", "sum", "size"])
g.index = g.index.map({True: "Chain", False: "Independent"})
print(g)

try:
    from scipy.stats import fisher_exact
    ct = pd.crosstab(d["is_chain"], d["high_protein_flag"])
    print("Fisher exact p =", round(fisher_exact(ct.values)[1], 4))
except Exception as e:
    print("Skipped significance test:", e)

fig, ax = plt.subplots(figsize=(5, 4))
bars = ax.bar(g.index, g["mean"] * 100, color=["#4C72B0", "#DD8452"])
for b, (_, row) in zip(bars, g.iterrows()):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.5, f"n={int(row['size'])}", ha="center")
ax.set_ylabel("% with high-protein flag")
ax.set_title("High-protein menu items: chains vs. independents")
fig.text(0.5, -0.02, "Flag = menu claim or gram figure; not verified nutrition. Scraped sample only.",
         ha="center", fontsize=7)
fig.tight_layout()
fig.savefig("chain_vs_independent_protein.png", dpi=200, bbox_inches="tight")
print("Saved chain_vs_independent_protein.png")
