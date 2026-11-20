"""Clean PDF menu extraction results and flag uncertain records."""

import csv
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT = BASE / "output" / "pdf_menu_items.csv"
CLEAN = BASE / "output" / "pdf_menu_items_clean.csv"
REVIEW = BASE / "output" / "pdf_menu_items_review.csv"

with open(INPUT, encoding="utf-8-sig", newline="") as file:
    rows = list(csv.DictReader(file))

clean_items = []
review_items = []
seen = set()

drink_words = [
    "espresso", "latte", "coffee", "mimosa",
    "cocktail", "beer", "wine", "lager",
    "prosecco", "lambrusco"
]

for row in rows:
    name = " ".join(row["item_name"].split()).strip(" -–—|")
    restaurant = row["restaurant_name"].strip()
    price_text = row["price"].strip()

    try:
        price = float(price_text)
    except ValueError:
        continue

    if not name or price <= 0 or price > 200:
        continue

    key = (restaurant.lower(), name.lower(), round(price, 2))

    if key in seen:
        continue

    seen.add(key)

    result = {
        "restaurant_name": restaurant,
        "item_name": name,
        "price": f"{price:.2f}",
        "filename": row["filename"],
        "page_number": row["page_number"]
    }

    reasons = []

    if restaurant == "Unknown":
        reasons.append("Unknown restaurant")

    if any(word in name.lower() for word in drink_words):
        reasons.append("Possible drink")

    if len(name) > 70:
        reasons.append("Long item name")

    if re.search(r"[.!?]", name):
        reasons.append("Possible description")

    if re.search(r"\b\d+\s*(pcs|pieces|oz|ml)\b", name.lower()):
        reasons.append("Quantity included in name")

    if reasons:
        result["review_reason"] = "; ".join(reasons)
        review_items.append(result)
    else:
        clean_items.append(result)

fields = [
    "restaurant_name", "item_name", "price",
    "filename", "page_number"
]

with open(CLEAN, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(clean_items)

with open(REVIEW, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=fields + ["review_reason"]
    )
    writer.writeheader()
    writer.writerows(review_items)

print("Original extracted rows:", len(rows))
print("Unique candidate rows:", len(seen))
print("Automatically accepted candidates:", len(clean_items))
print("Rows requiring review:", len(review_items))
print("Cleaning files saved.")

# create a combined dataset for final review
FINAL_FILE = BASE / "output" / "pdf_menu_items_final_review.csv"

all_candidates = clean_items + review_items

review_fields = fields + ["review_reason"]

with open(FINAL_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=review_fields)
    writer.writeheader()

    for item in all_candidates:
        row = item.copy()
        row.setdefault("review_reason", "")
        writer.writerow(row)

print("Final review candidates:", len(all_candidates))
print("Final review file saved:", FINAL_FILE)

# separate likely usable records from uncertain records
READY_FILE = BASE / "output" / "pdf_menu_items_ready.csv"
UNCERTAIN_FILE = BASE / "output" / "pdf_menu_items_uncertain.csv"

ready_items = []
uncertain_items = []

for item in all_candidates:
    name = item["item_name"].strip()
    restaurant = item["restaurant_name"]

    uncertain = bool(item.get("review_reason", ""))

    if restaurant == "The Alley":
        uncertain = True

    if restaurant == "Mogouyan Hand Pulled Noodle":
        if name.lower().startswith((
            "regular", "large", "3 skewers",
            "2 skewers", "each", "spice level"
        )):
            uncertain = True

    if len(name.split()) < 2:
        uncertain = True

    if any(word in name.lower() for word in [
        "allergies", "dietary restrictions",
        "please inform", "when you order",
        "soy milk option", "milk option"
    ]):
        uncertain = True

    if uncertain:
        uncertain_items.append(item)
    else:
        ready_items.append(item)

with open(READY_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()

    for item in ready_items:
        writer.writerow({field: item[field] for field in fields})

with open(UNCERTAIN_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=review_fields)
    writer.writeheader()

    for item in uncertain_items:
        row = item.copy()
        row.setdefault("review_reason", "")
        writer.writerow(row)

print("Ready candidates:", len(ready_items))
print("Uncertain candidates:", len(uncertain_items))