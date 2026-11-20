
import csv
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT_FILE = BASE / "output" / "pdf_menu_items_ready.csv"
OUTPUT_FILE = BASE / "output" / "pdf_menu_items_integration.csv"

restaurants = {
    "Blue Star Diner": {
        "restaurant_id": "node/5828001785"
    },
    "Chix Eggshop": {
        "restaurant_id": "node/10049738704"
    }
}

sources = {
    "blue_star_diner.pdf": {
        "url": "https://www.bluestardiner.ca/s/BSD-BL-temporary.pdf",
        "date": "2026-11-05"
    },
    "node_5828001785_3.pdf": {
        "url": "https://www.bluestardiner.ca/s/BSD-Dinner-temporary.pdf",
        "date": "2026-11-05"
    },
    "node_10049738704_4.pdf": {
        "url": "https://www.chixeggshop.com/s/CHIX_Table-Menu_Final_Web.pdf",
        "date": "2026-11-06"
    }
}

keywords = {
    "vegan_keyword": r"\bvegan\b",
    "vegetarian_keyword": r"\bvegetarian\b|\bveggie\b",
    "halal_keyword": r"\bhalal\b",
    "gluten_free_keyword": r"\bgluten[\s-]*free\b|\bGF\b",
    "high_protein_keyword": (
        r"\bhigh[\s-]*protein\b|"
        r"\bprotein[\s-]*packed\b|"
        r"\bprotein bowl\b|"
        r"\bprotein boost\b|"
        r"\b\d+(?:\.\d+)?\s*(?:g|grams)\s+of\s+protein\b"
    )
}

fields = [
    "restaurant_id",
    "restaurant_name",
    "item_name",
    "price",
    "filename",
    "page_number",
    "source_url",
    "found_date",
    "menu_source",
    "vegan_keyword",
    "vegetarian_keyword",
    "halal_keyword",
    "gluten_free_keyword",
    "high_protein_keyword",
    "validation_status"
]

output_rows = []

with open(INPUT_FILE, encoding="utf-8-sig") as file:
    reader = csv.DictReader(file)

    for item in reader:
        name = item["restaurant_name"]
        filename = item["filename"]

        if name not in restaurants:
            continue

        if filename not in sources:
            continue

        row = {
            "restaurant_id": restaurants[name]["restaurant_id"],
            "restaurant_name": name,
            "item_name": item["item_name"],
            "price": item["price"],
            "filename": filename,
            "page_number": item["page_number"],
            "source_url": sources[filename]["url"],
            "found_date": sources[filename]["date"],
            "menu_source": "pdf",
            "validation_status": "provisional"
        }

        for field, pattern in keywords.items():
            row[field] = bool(
                re.search(pattern, item["item_name"], re.IGNORECASE)
            )

        output_rows.append(row)

with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(output_rows)

print("Integration candidates:", len(output_rows))
print("Source URLs populated:", sum(bool(r["source_url"]) for r in output_rows))
print("Dietary and protein keyword fields added.")
print("Saved:", OUTPUT_FILE)
