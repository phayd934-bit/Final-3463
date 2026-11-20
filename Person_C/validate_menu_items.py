
import csv
from pathlib import Path
import logging

logging.basicConfig(
    filename=Path(__file__).resolve().parent / "data_log.txt",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

BASE = Path(__file__).resolve().parent
INPUT_FILE = BASE / "output" / "pdf_menu_items_integration.csv"
OUTPUT_FILE = BASE / "output" / "pdf_menu_items_validated.csv"

# corrections confirmed from PDF menus
corrections = {
    "Cage-free basted eggs, crispy bacon, brown Kick Start Bowl": "Kick Start Bowl",
    "Fried chicken strips, buttermilk waffle, Chorizo Scrambler Bowl": "Chorizo Scrambler Bowl",
    "cheese curds, dill ranch Falafel Scrambler Bowl": "Falafel Scrambler Bowl",
    "CHIX secret sauce FRIED CHIX": "FRIED CHIX",
    "dill ranch SUNNY DAY'S SUNDAE": "SUNNY DAY'S SUNDAE",
    "Skillet fried falafel, hummus, sprouted Honey mustard": "Honey mustard",
    "prairie seeds, lemony labneh Hot sauce butter": "Hot sauce butter",
    "Bsd BReakfasT Bowl — +": "BSD Breakfast Bowl",
    "frencH onion gRilled cheese — SOUPS & SALAD": "French Onion Grilled Cheese",
    "The Bsd dirtY double": "The BSD Dirty Double",
    "The Bsd dirtY veGan": "The BSD Dirty Vegan",
    "Bsd vegGie burgeR": "BSD Veggie Burger",
    "albeRTa Bison CHili": "Alberta Bison Chili",
    "soup of tHe MoMenT": "Soup of the Moment",
    "or jalapeño cheese sauce": "Jalapeño Cheese Sauce",
    "grilled chicken breast +": "Grilled Chicken Breast",
    "smoked salMon & avoCado": "Smoked Salmon & Avocado",
    "Bacon & grilleD ToMato": "Bacon & Grilled Tomato",
    "Caesar salaD": "Caesar Salad"
}

remove_items = {
    "Melted cheese curds chocolate sauce",
    "Vanilla, Chocolate, Strawberry or Mocha",
    "Lemon Pepper + sub gluten-free bun Buffalo Hot",
    "tHe BsD DirtY VeGaN — Chipotle Honey Garlic",
    "jalapeño, pickled onion, sour cream, cilantro & chipotle crema",
    "DL mayo, parsley +",
    "aPerol sPritz",
    "Premium house"
}

#missing items confirmed from PDF menus
missing_items = {
    "Blue Star Diner": [
        ("Sautéed Kale & Mushroom", "20.00", "1"),
        ("All-In Omelette", "25.00", "1"),
        ("Spicy Buttermilk Fried Chicken Sandwich", "24.00", "2"),
        ("Alberta Lamb Naanwich", "24.00", "2")
    ],
    "Chix Eggshop": [
        ("Olympian Cobb", "15.50", "1"),
        ("Eggshop Poutine", "16.95", "1"),
        ("Ms. Piggy", "14.95", "1"),
        ("Little CHIX", "10.95", "1"),
        ("Side salad", "6.95", "1"),
        ("Coleslaw", "5.95", "1")
    ]
}

keyword_fields = [
    "vegan_keyword", "vegetarian_keyword", "halal_keyword",
    "gluten_free_keyword", "high_protein_keyword"
]

#load and correct extracted records
with open(INPUT_FILE, encoding="utf-8") as file:
    reader = csv.DictReader(file)
    fields = list(reader.fieldnames)
    rows = list(reader)

output_rows = []

for row in rows:
    original_name = row["item_name"]

    if original_name in remove_items:
        continue

    if original_name in corrections:
        row["item_name"] = corrections[original_name]
        row["validation_status"] = (
            "checked_against_pdf"
            if row["restaurant_name"] == "Blue Star Diner"
            else "checked_against_extracted_text"
        )
    elif row["restaurant_name"] == "Chix Eggshop":
        row["validation_status"] = "checked_against_extracted_text"

    name = row["item_name"].title()
    name = name.replace("Bsd", "BSD")
    name = name.replace("Dl ", "DL ")
    name = name.replace("Chix", "CHIX")
    name = name.replace("Day'S", "Day's")
    name = name.replace("Soup Of The Moment", "Soup of the Moment")
    row["item_name"] = name

    output_rows.append(row)

#add missing menu items using existing source metadata
for restaurant, items in missing_items.items():
    template = next(
        (
            row for row in output_rows
            if row["restaurant_name"] == restaurant
            and (
                restaurant != "Blue Star Diner"
                or row["filename"] == "blue_star_diner.pdf"
            )
        ),
        None
    )

    if template is None:
        continue

    for name, price, page in items:
        new_row = template.copy()
        new_row.update({
            "item_name": name,
            "price": price,
            "page_number": page,
            "validation_status": (
                "checked_against_pdf"
                if restaurant == "Blue Star Diner"
                else "checked_against_extracted_text"
            )
        })

        for field in keyword_fields:
            new_row[field] = False

        output_rows.append(new_row)

# Add missing dishes from the Blue Star dinner PDF
dinner_items = [
    ("Guacamole", "12.00", "1"),
    ("Steak Frites", "34.00", "2"),
    ("Caesar Salad", "17.00", "1"),
    ("Nachos", "21.00", "1")
]
dinner_template = next(
    row for row in output_rows
    if row["filename"] == "node_5828001785_3.pdf"
)

for name, price, page in dinner_items:
    new_row = dinner_template.copy()
    new_row["item_name"] = name
    new_row["price"] = price
    new_row["page_number"] = page
    new_row["validation_status"] = "checked_against_pdf"

    for field in keyword_fields:
        new_row[field] = False

    output_rows.append(new_row)

#categorize menu items
side_keywords = [
    "house cut fries", "house-cut fries", "truffle fries",
    "onion rings", "sauteed broccolini", "side salad",
    "coleslaw", "fried potato wedges", "french butter croissant","green salad"
]

addon_keywords = [
    "sauce", "grilled chicken breast", "burger patty",
    "fried egg", "hollandaise", "honey mustard", "hot sauce butter"
]

category_corrections = {
    "free range egg": "addon",
    "1/2 avocado": "addon",
    "toasted corn tortillas (3)": "addon",
    "fried chicken strips": "addon",
    "caesar salad": "side"
}

for row in output_rows:
    name = row["item_name"].strip().lower()
    category = "main"

    if any(keyword in name for keyword in side_keywords):
        category = "side"
    if any(keyword in name for keyword in addon_keywords):
        category = "addon"
    if name in category_corrections:
        category = category_corrections[name]

    if (
        row["restaurant_name"] == "Blue Star Diner"
        and name == "caesar salad"
        and float(row["price"]) in (16.00, 17.00)
    ):
        category = "main"

    row["menu_category"] = category

#preserve separate cup and bowl prices
portion_prices = {
    "soup of the moment": ("8.00", "13.00"),
    "alberta bison chili": ("12.00", "18.00")
}

additional_rows = []

for row in output_rows:
    if (
        row["restaurant_name"] == "Blue Star Diner"
        and row["filename"] == "blue_star_diner.pdf"
        and row["item_name"].lower() in portion_prices
    ):
        cup_price, bowl_price = portion_prices[row["item_name"].lower()]
        name = row["item_name"]

        row["item_name"] = f"{name} (Cup)"
        row["price"] = cup_price

        bowl_row = row.copy()
        bowl_row["item_name"] = f"{name} (Bowl)"
        bowl_row["price"] = bowl_price
        bowl_row["menu_category"] = "main"
        additional_rows.append(bowl_row)

output_rows.extend(additional_rows)

#validate the final records
required_fields = [
    "restaurant_id", "restaurant_name", "item_name",
    "filename", "page_number", "source_url"
]

missing_fields = [
    (row["item_name"], field)
    for row in output_rows
    for field in required_fields
    if not str(row.get(field, "")).strip()
]

invalid_prices = []
seen = set()
duplicates = []
category_counts = {}

for row in output_rows:
    try:
        if float(row["price"]) <= 0:
            invalid_prices.append(row)
    except (ValueError, TypeError):
        invalid_prices.append(row)

    key = (
        row["restaurant_id"], row["filename"],
        row["item_name"].strip().lower(), row["price"]
    )
    if key in seen:
        duplicates.append(row)
    seen.add(key)

    category = row["menu_category"]
    category_counts[category] = category_counts.get(category, 0) + 1

fields.append("menu_category")

with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(output_rows)

print("Menu categories:")
for category, count in category_counts.items():
    print(category, ":", count)

print("Missing required fields:", len(missing_fields))
print("Missing or invalid prices:", len(invalid_prices))
print("Potential duplicate records:", len(duplicates))
print("Original integration records:", len(rows))
print("Validated output records:", len(output_rows))
print("Saved:", OUTPUT_FILE)

logging.info("Original integration records: %s", len(rows))
logging.info("Validated output records: %s", len(output_rows))
logging.info("Missing required fields: %s", len(missing_fields))
logging.info("Missing or invalid prices: %s", len(invalid_prices))
logging.info("Potential duplicate records: %s", len(duplicates))
