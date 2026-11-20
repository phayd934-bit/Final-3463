"""Extract restaurant menu items and prices from PDF text."""

import csv
import re
import pdfplumber
from pathlib import Path

OUTPUT_FOLDER = Path(__file__).resolve().parent / "output"
INPUT_FILE = OUTPUT_FOLDER / "pdf_extracted_text.csv"
DATA_FOLDER = Path(__file__).resolve().parent / "data"
LINKS_FILE = DATA_FOLDER / "pdf_links.csv"

with open(LINKS_FILE, "r", encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    restaurant_links = list(reader)

restaurant_lookup = {}

for restaurant in restaurant_links:
    restaurant_id = restaurant["restaurant_id"].replace("node/", "")
    restaurant_lookup[restaurant_id] = restaurant["name"]

with open(INPUT_FILE, "r", encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    pdf_pages = list(reader)

PDF_FOLDER = Path(__file__).resolve().parent / "pdfs"

def extract_columns(filename, page_number):
    """Extract text separately from the left and right halves of a PDF page."""
    pdf_path = PDF_FOLDER / filename

    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[int(page_number) - 1]
        middle = page.width / 2

        left = page.crop((0, 0, middle, page.height))
        right = page.crop((middle, 0, page.width, page.height))

        return left.extract_text() or "", right.extract_text() or ""
    
print("Total PDF pages:", len(pdf_pages))

for page in pdf_pages[:3]:
    print("\nPDF file:", page["filename"])
    print("Page number:", page["page_number"])
    print("Text preview:", page["text"][:200])

# Find menu lines containing prices
price_lines = []

for page in pdf_pages:
    lines = page["text"].splitlines()

    for index, line in enumerate(lines):
        if re.search(r"\$\s*\d+(?:\.\d{1,2})?|\b\d+\.\d{2}\b", line):
            price_lines.append({
                "filename": page["filename"],
                "page_number": page["page_number"],
                "line": line.strip(),
                "next_line": lines[index + 1].strip() if index + 1 < len(lines) else ""
            })

print("\nTotal lines containing prices:", len(price_lines))

for line in price_lines[:20]:
    print(line)

menu_items = []
drink_keywords = ["espresso", "latte", "coffee", "tea", "mimosa", "cocktail", "beer", "wine", "shake"]
description_starts = ["of ", "naturally ", "fresh ", "choice of ", "served with ", "topped with "]

for entry in price_lines:
    line = entry["line"]
    filename = entry["filename"]
    item_name = ""
    price = ""

    restaurant_id = filename.replace("node_", "").split("_")[0]
    restaurant_name = restaurant_lookup.get(restaurant_id, "Unknown")

    if filename == "blue_star_diner.pdf":
        restaurant_name = "Blue Star Diner"

    match = re.search(r"\$\s*(\d+(?:\.\d{1,2})?)|\b(\d+\.\d{2})\b", line)
    
    if match:
        item_name = line[:match.start()].strip(" -–|")
        price = match.group(1) or match.group(2)

        next_line = entry["next_line"]

    if (
        next_line
        and next_line.isascii()
        and not re.search(r"\d|\$|[.!?]", next_line)
        and len(next_line.split()) <= 3
        and not next_line.lower().startswith(tuple(description_starts))
    ):
        item_name = item_name + " " + next_line

    if (
        item_name and price
        and not any(word in item_name.lower() for word in drink_keywords)
        and not item_name.lower().startswith(tuple(description_starts))
        and not item_name.lower().startswith((
            "sub ",
            "+ ",
            "add ",
            "extra "
    ))
):
            menu_items.append({
    "filename": filename,
    "page_number": entry["page_number"],
    "restaurant_name": restaurant_name,
    "item_name": item_name,
    "price": price
})

print("\nExtracted menu items:", len(menu_items))

for item in menu_items[:20]:
    print(item["item_name"], "| $", item["price"])

OUTPUT_FILE = OUTPUT_FOLDER / "pdf_menu_items.csv"

with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["filename", "page_number", "restaurant_name", "item_name", "price"]
     )
    writer.writeheader()
    writer.writerows(menu_items)

print("\nMenu items saved to:", OUTPUT_FILE)



