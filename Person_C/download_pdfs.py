"""Download PDF-only restaurant menus from Person B's CSV."""

import csv
import requests
from pathlib import Path
import logging

DATA_FOLDER = Path(__file__).resolve().parent / "data"
CSV_FILE = DATA_FOLDER / "pdf_links.csv"

PDF_FOLDER = Path(__file__).resolve().parent / "pdfs"
PDF_FOLDER.mkdir(exist_ok=True)

logging.basicConfig(
    filename=Path(__file__).resolve().parent / "data_log.txt",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

with open(CSV_FILE, "r", encoding="utf-8-sig", newline="") as file:
    reader = csv.DictReader(file)
    pdf_links = list(reader)

print("Total PDF links:", len(pdf_links))

pdf_only_menus = []

for restaurant in pdf_links:
    if restaurant["type"] == "menu" and restaurant["page_type"] == "pdf_only":
        pdf_only_menus.append(restaurant)

print("PDF-only menu links:", len(pdf_only_menus))

for number, restaurant in enumerate(pdf_only_menus, start=1):
    pdf_url = restaurant["pdf_url"]
    restaurant_id = restaurant["restaurant_id"].replace("/", "_")
    filename = f"{restaurant_id}_{number}.pdf"

    print(filename, pdf_url)

    try:
        response = requests.get(pdf_url, timeout=30)
        response.raise_for_status()

        if response.content[:4] == b"%PDF":
            pdf_path = PDF_FOLDER / filename
            pdf_path.write_bytes(response.content)
            print("Downloaded:", filename)
            logging.info("Downloaded PDF: %s", filename)
        else:
            print("Skipped (not a valid PDF):", filename)
            logging.warning("Invalid PDF skipped: %s", filename)

    except requests.RequestException as error:
        print("Download failed:", filename, error)
        logging.error("PDF download failed: %s - %s", filename, error)
