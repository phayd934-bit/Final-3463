# Person C — PDF Menu Acquisition & Extraction

## Overview

This component acquires restaurant PDF menus using the URLs provided by Person B, extracts menu text and potential menu items, and prepares structured menu data for integration by Person D.

The workflow includes PDF downloading, text extraction, menu item identification, data cleaning, integration preparation, and final validation.

## Folder Structure

```text
Person_C/
├── data/
│   └── pdf_links.csv
├── pdfs/
├── output/
│   ├── pdf_extracted_text.csv
│   ├── pdf_menu_items.csv
│   ├── pdf_menu_items_clean.csv
│   ├── pdf_menu_items_ready.csv
│   ├── pdf_menu_items_integration.csv
│   └── pdf_menu_items_validated.csv
├── download_pdfs.py
├── extract_pdfs.py
├── extract_menu_items.py
├── clean_menu_items.py
├── prepare_integration.py
├── validate_menu_items.py
├── data_log.txt
└── README.md
```

## Scripts

| Script | Description |
|---|---|
| `download_pdfs.py` | Downloads accessible restaurant PDF menus from the supplied URLs. |
| `extract_pdfs.py` | Extracts text from downloaded PDFs using pdfplumber. |
| `extract_menu_items.py` | Identifies potential menu items and prices using regular expressions. |
| `clean_menu_items.py` | Removes duplicates, standardizes prices, and separates usable and uncertain records. |
| `prepare_integration.py` | Adds restaurant identifiers, source URLs, dates, and dietary and protein keyword fields. |
| `validate_menu_items.py` | Corrects extracted records, adds missing menu items, categorizes items, and checks data quality. |

## How to Run

Run the following commands from the main `Final-3463` project folder.

Install the required libraries:

```bash
python3 -m pip install requests pdfplumber
```

Run the scripts in order:

```bash
python3 Person_C/download_pdfs.py
python3 Person_C/extract_pdfs.py
python3 Person_C/extract_menu_items.py
python3 Person_C/clean_menu_items.py
python3 Person_C/prepare_integration.py
python3 Person_C/validate_menu_items.py
```

## Current Results

| Description | Count |
|---|---:|
| Downloaded PDF files | 16 |
| PDF pages processed | 103 |
| Original integration records | 87 |
| Final validated records | 95 |
| Missing required fields | 0 |
| Missing or invalid prices | 0 |
| Potential duplicate records | 0 |

These results reflect the current validation run and may change if additional menus or corrections are introduced.

## Output Files

| File | Description |
|---|---|
| `pdf_extracted_text.csv` | Text extracted from individual PDF pages. |
| `pdf_menu_items.csv` | Initially extracted menu item and price candidates. |
| `pdf_menu_items_clean.csv` | Cleaned menu item records. |
| `pdf_menu_items_ready.csv` | Candidates passing automated quality checks. |
| `pdf_menu_items_integration.csv` | Structured records prepared for integration. |
| `pdf_menu_items_validated.csv` | Final validated dataset for downstream integration. |

## Data Cleaning & Validation

The validation process includes:

1. Correcting menu item names using the original PDF menus and extracted text.
2. Removing invalid extraction records and descriptions incorrectly identified as menu items.
3. Adding missing menu items identified during PDF review.
4. Preserving separate prices for cup and bowl portions.
5. Categorizing menu items as main dishes, sides, or add-ons.
6. Checking required fields and identifying missing or invalid prices.
7. Checking for potential duplicate records.

Validation statuses distinguish between records checked against original PDFs, records checked against extracted text, and records that remain provisional.

Automated validation does not guarantee that every record has been manually verified.

## Logging

Logging is implemented in the PDF downloading, text extraction, and validation scripts.

All three scripts write messages to the shared `data_log.txt` file.

The log records:
- Successful PDF downloads and download errors.
- PDF text extraction results.
- Original and validated record counts.
- Missing required fields.
- Missing or invalid prices.
- Potential duplicate records.

Each log entry includes an automatically generated timestamp, logging level, and message.

## Limitations

- Some PDF menus may contain image-based text that requires OCR.
- Multi-column layouts can affect extraction accuracy.
- Menu descriptions and prices may occasionally be incorrectly matched.
- Automated keyword detection may not capture every dietary or protein-related claim.
- Some records remain provisional and require further manual verification.
- Menu information may change after the PDF collection date.

## Handoff to Person D

The final output for downstream integration is:

`output/pdf_menu_items_validated.csv`

This file contains the cleaned and validated PDF menu records, ready for integration into the group's combined dataset.