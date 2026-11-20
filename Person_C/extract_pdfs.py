
"""Read the PDF links provided by Person B."""

import pdfplumber 
import requests
import csv
from pathlib import Path
import logging

logging.basicConfig(
    filename=Path(__file__).resolve().parent / "data_log.txt",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

DATA_FOLDER = Path(__file__).resolve().parent / "data"
CSV_FILE = DATA_FOLDER / "pdf_links.csv"

with open(CSV_FILE, "r", encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    pdf_links = list(reader)

print("Total PDF links:", len(pdf_links))

# display first five restaurants
for restaurant in pdf_links[:5]:
    print(restaurant["restaurant_id"], restaurant["name"], restaurant["type"])

# Count the PDF types
pdf_types = {}

for restaurant in pdf_links:
    pdf_type = restaurant["type"]

    if pdf_type in pdf_types:
        pdf_types[pdf_type] += 1
    else:
        pdf_types[pdf_type] = 1

print("\nPDF categories:")
for pdf_type, count in pdf_types.items():
    print(pdf_type, ":", count)

# select regular food menus
menu_links = []

for restaurant in pdf_links:
    if restaurant["type"] == "menu":
        menu_links.append(restaurant)

print("\nRegular menu links:", len(menu_links))

# find menus without an HTML menu
pdf_only_menus = []

for restaurant in menu_links:
    if restaurant["page_type"] == "pdf_only":
        pdf_only_menus.append(restaurant)

print("\nPDF-only menu links:", len(pdf_only_menus))

for restaurant in pdf_only_menus:
    print(restaurant["restaurant_id"], restaurant["name"])


PDF_FOLDER = Path(__file__).resolve().parent / "pdfs"
OUTPUT_FOLDER = Path(__file__).resolve().parent / "output"
OUTPUT_FILE = OUTPUT_FOLDER / "pdf_extracted_text.csv" 

extracted_rows = []
for PDF_FILE in PDF_FOLDER.glob("*.pdf"):
   
    with pdfplumber.open(PDF_FILE) as pdf:   
        print("\nPDF file:", PDF_FILE.name)
        print("Total pages:", len(pdf.pages))

        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            extracted_rows.append({
                "filename": PDF_FILE.name,
                "page_number": page_number,
                "text": text or ""
            })

            print("\nPage:", page_number)

            if text:
             print(text[:1500])
            else:
                print("No text found on this page.") 

OUTPUT_FOLDER.mkdir(exist_ok=True)

with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=["filename", "page_number", "text"]
    )
    writer.writeheader()
    writer.writerows(extracted_rows)

print("\nExtracted pages saved:", len(extracted_rows))
print("Output file:", OUTPUT_FILE)
logging.info("PDF extraction completed: %s pages saved", len(extracted_rows))


