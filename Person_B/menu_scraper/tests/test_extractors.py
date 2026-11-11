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



# Prices without a $ (menu pages only)
salt = ["To Start", "Buttermilk Biscuits", "aged cheddar, scallions", "12",
        "Tuna Stack", "yuzu, wonton wrappers", "23", "Grilled Steak 18.5", "Creamy Burrata 9",
        "Premium Steak Sandwich", "garlic bread, fries", "41 / 57", "sub Lobster Crunch Roll +6",
        "Bone-In Ribeye, 22oz"]
bare = parse_items(salt, allow_bare=True)
assert [i["price"] for i in bare] == [12.0, 23.0, 18.5, 9.0, 41.0]
assert bare[0]["item_name"] == "Buttermilk Biscuits"
assert parse_items(salt) == []                                   # off unless it's a menu page
assert parse_items(["Open 11 to 9", "Slide 1 of 4"], allow_bare=True) == []   # fewer than 5: not a menu
assert len(parse_items(["Pad Thai $13", "Spring rolls 6"], allow_bare=True)) == 1  # $ prices win

# <header> inside menu content is kept; the site's top banner <header> is removed
html = """<body><header>Logo Menus $5 off today</header><ul>
<li><header><span>Buttermilk Biscuits</span><p>aged cheddar</p><span>12</span></header></li>
</ul></body>"""
assert page_lines(html) == ["Buttermilk Biscuits", "aged cheddar", "12"]

# --- Session 7: names, labels, cookie banners, bare-price sanity ---
def names(lines, **kw): return [(i["item_name"], i["variant"], i["price"]) for i in parse_items(lines, **kw)]

# Size labels and buttons are not names: walk back to the dish, keep the size as the variant
pizza = ["Margherita", "tomato, basil, mozzarella", "10inch Small", "$15.99", "12inch Medium", "$19.99"]
assert names(pizza) == [("Margherita", "10inch Small", 15.99), ("Margherita", "12inch Medium", 19.99)]
assert names(["Butter Chicken", "Order this item for takeout", "$18.00"])[0][:2] == ("Butter Chicken", "Order this item for takeout")
assert names(["Pad See Ew", "CAD$5.49 - CAD$8.99"])[0][0] == "Pad See Ew"
assert names(["Fries", "Only $6.00"])[0][0] == "Fries"
assert names(["Pop", "S $2.00 M $3.00 L $4.00"])[0][0] == "Pop"
assert names(["Mini Short Rib Dips", "au jus", "2 ea", "13.75", "4 ea", "26.5"] + ["X Dish 10"] * 3, allow_bare=True)[:2] == \
    [("Mini Short Rib Dips", "2 ea", 13.75), ("Mini Short Rib Dips", "4 ea", 26.5)]
for lab in ["CAD", "S  M  L", "Regular | Large", "2 ea", "+39", "/(473ml)", '8" small', "Serves", "$26.00"]:
    assert is_label(lab), lab
for dish in ["Pho", "Garlic Naan", "Large Poutine", "Spring Rolls", "Two for"]:
    assert not is_label(dish), dish

# Non-menu priced lines are dropped; trailing slashes and leading * are cleaned
assert names(["Coffee club per month $9.99"]) == []
assert names(["LOW CARB BREAKFAST / $10.00"])[0][0] == "LOW CARB BREAKFAST"
assert names(["*Chips & Dips $14.00"])[0][0] == "Chips & Dips"

# Bare prices: serving counts ("Serves 1") have a median below 5, so the page is not a menu
assert parse_items(["Serves 1", "Serves 2", "Serves 2", "Serves 4", "Serves 8"], allow_bare=True) == []

# Cookie banners are removed before parsing
html = '<body><div id="CybotCookiebotDialog"><p>Necessary 17</p></div><p>Pad Thai $13</p></body>'
assert page_lines(html) == ["Pad Thai $13"]

# Blanco Cantina labels gluten-free dishes "Gluten Intolerant Friendly"
assert dietary_flags("Gluten Intolerant Friendly")["gluten_free"]

# Round 2: a pizza with four sizes (name is 9+ lines above the last price), more button text, junk lines
four = ["Hawaiian", "ham, pineapple, cheese", "10inch Small", "$15.99", "12inch Medium", "$19.99",
        "14inch Large", "$23.99", "16inch X Large", "$27.99"]
assert [n for n, v, p in names(four)] == ["Hawaiian"] * 4
assert names(["Latte", "Place Your Order", "$5.00"])[0][0] == "Latte"
assert names(["Mocha", "Sale price From $6.00 CAD"])[0][0] == "Mocha"
assert names(["Save $10"]) == [] and names(["Online Order 25 km $5.00"]) == []
assert page_lines("<p>Flat\u200b White $4.00</p>") == ["Flat White $4.00"]

# Found while preparing validation: delivery-distance variants, parked domains
assert names(["Online Order", "25 km", "$5.00"]) == []
assert parse_items(["mazajlounge.com", "This domain is for sale", "Buy-it-now", "$195"]) == []

# Session 9 validation misses: wording variants for gluten-free
for s in ["Ask your server about Gluten- Free availability", "Glutenwise options", "gluten friendly crust"]:
    assert dietary_flags(s)["gluten_free"], s
assert not dietary_flags("contains gluten")["gluten_free"]

print("all tests passed")
