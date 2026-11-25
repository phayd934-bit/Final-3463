"""
run_person_a.py - runs Person A's pipeline in order.

    python run_person_a.py                       # a1 -> a6 (acquire, join, handoff files, maps, licence check)
    python run_person_a.py --skip a6             # without the optional licence check
    python run_person_a.py --integrated D.csv    # after Person D integrates: transform, maps, Figure 2
"""

import argparse
import subprocess
import sys
from pathlib import Path

STEPS = ["a1_osm_api.py", "a2_census_api.py", "a3_geospatial.py", "a4_transform.py",
         "a5_choropleth.py", "a6_licence_check.py"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", nargs="*", default=[], help="e.g. --skip a6")
    ap.add_argument("--integrated", help="Person D's integrated restaurant CSV")
    a = ap.parse_args()
    here = Path(__file__).parent
    if a.integrated:
        runs = [["a4_transform.py", "--integrated", str(Path(a.integrated).resolve())], ["a5_choropleth.py"],
                ["a7_fig2_dietary.py"]]
    else:
        runs = [[s] for s in STEPS if s[:2] not in a.skip]
    for cmd in runs:
        print(f"\n=== {' '.join(cmd)} ===")
        if subprocess.run([sys.executable, str(here / cmd[0]), *cmd[1:]]).returncode != 0:
            sys.exit(f"{cmd[0]} failed - fix the error above, then re-run (finished steps can be skipped).")
    print("\nDone. Teammate files: Person_A/handoff/   Maps: Person_A/figures/   Log: Person_A/data/logs/")
