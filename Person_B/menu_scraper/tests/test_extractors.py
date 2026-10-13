"""Day 17: run with  python tests/test_extractors.py  . Add a case every time you find a bug."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Ignore red underline because the sys.path.insert tells python to look
# in the parent folder for extractors.py
from extractors import *

def prices(s): return [i["price"] for i in parse_items([s])]

assert prices("Margherita Pizza ........ $14.50") == [14.5]
assert prices("Pad Thai $13") == [13.0]
assert prices("Two for $20.") == [20.0]
assert prices("Catering from $1,200") == []
assert prices("No prices here") == []
items = parse_items(["Burger", "$12.00"])
assert items[0]["item_name"] == "Burger" and items[0]["price"] == 12.0

assert dietary_flags("Vegan curry (GF)")["vegan"] and dietary_flags("Vegan curry (GF)")["gluten_free"]
assert dietary_flags("100% Halal chicken")["halal"]
assert not dietary_flags("Beef burger")["vegan"]

assert protein_flag("Our high-protein bowls")
assert protein_flag("Chicken plate, 35g protein")
assert protein_flag("Protein: 28 grams")
assert not protein_flag("Add a side of fries, 3g sugar")
assert not protein_flag("Chicken sandwich $9")

assert infer_cuisine("photo photos gallery") is None
assert infer_cuisine("Tacos, burritos and nachos") == "mexican"
assert infer_cuisine("Tacos, burrito, nachos") == "mexican"
assert infer_cuisine("Just a plate") is None
assert infer_cuisine("Beef pho and banh mi") == "vietnamese"

print("all tests passed")
