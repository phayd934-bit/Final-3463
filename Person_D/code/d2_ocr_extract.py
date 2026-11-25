"""Step D2: download menu images, run OCR, and turn the text into the team's menu columns.

Pipeline per image:  download (cached) -> preprocess (OpenCV) -> Tesseract (2 page modes x 2 image
variants, keep the most confident) -> fix typical OCR price errors -> Person B's price parser and
keyword lists -> one row per restaurant, written to data/D_ocr_menus.csv with menu_source = "ocr".

Scanned PDFs listed by Person C are rasterised first (only if they have no text layer).

Run:  python d2_ocr_extract.py [--limit 20]
Test one scanned PDF: python d2_ocr_extract.py --restaurant-id ID --pdf-url URL --output-dir DIR
Needs: pip install opencv-python-headless pytesseract pdf2image pdfplumber  +  Tesseract on PATH.
PDF processing also needs Poppler on PATH.
"""
import argparse
import hashlib
import re
import time
from urllib.parse import urlparse

import cv2
import numpy as np
import pandas as pd
import pytesseract
import requests
from PIL import Image

from d_common import *

ext, kw = use_person_b_extractors()
MIN_PRICE, MAX_PRICE = 1.0, 150.0          # same limits as Person B's 09_clean.py
ADDON_RE = re.compile(r"^(?:add|extra|extras|substitute|sub|side of|upgrade|make it|top with)\b|\+\s*$", re.I)
MIN_CHARS, MIN_CONF = 80, 40               # below this the text is too poor to call a dietary flag
MAX_IMAGES_PER_RESTAURANT = 6


# ----------------------------------------------------------------------------- image + OCR
def preprocess_variants(bgr: np.ndarray):
    """Two cleaned-up versions of the image; the better OCR result wins."""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    scale = 1.0
    if w < 1600:
        scale = 1600 / w
    elif w > 3200:
        scale = 3200 / w
    if scale != 1.0:
        g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    if g.mean() < 110:                       # light text on a dark background -> invert
        g = 255 - g
    g = deskew(g)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(g)
    otsu = cv2.threshold(cv2.GaussianBlur(g, (3, 3), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return {"gray_clahe": clahe, "otsu": otsu}


def deskew(g: np.ndarray, max_angle: float = 12.0) -> np.ndarray:
    """Straighten slightly rotated photos/scans (only small angles, to avoid flipping the page)."""
    inv = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    pts = np.column_stack(np.where(inv > 0))
    if len(pts) < 500:
        return g
    angle = cv2.minAreaRect(pts[:, ::-1].astype(np.float32))[-1]
    angle = angle - 90 if angle > 45 else angle
    if abs(angle) < 0.4 or abs(angle) > max_angle:
        return g
    h, w = g.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(g, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def ocr_best(bgr: np.ndarray):
    """Return (text, mean_confidence, settings) of the best of 4 OCR runs."""
    best = ("", -1.0, "")
    for vname, img in preprocess_variants(bgr).items():
        for psm in (6, 4):                   # 6 = one block of text, 4 = columns of varying size
            cfg = f"--oem 3 --psm {psm} -c preserve_interword_spaces=1"
            data = pytesseract.image_to_data(img, config=cfg, output_type=pytesseract.Output.DICT)
            confs = [float(c) for c, t in zip(data["conf"], data["text"]) if str(t).strip() and float(c) >= 0]
            mean = float(np.mean(confs)) if confs else 0.0
            if mean > best[1] and len(confs) >= 5:
                best = (pytesseract.image_to_string(img, config=cfg), mean, f"{vname}/psm{psm}")
    return best


def fix_ocr_prices(text: str) -> str:
    """Repair the usual OCR price slips: '$ 12 . 95', 'S12.95', '12,95', '$l2'. Conservative on purpose."""
    t = text.replace("\u2019", "'")
    t = re.sub(r"(?<![A-Za-z0-9])[S§](\d{1,3}[.,]\d{2})(?!\d)", r"$\1", t)             # S12.95 -> $12.95
    t = re.sub(r"\$\s*(\d{1,3})\s*[.,]\s*(\d{2})(?!\d)", r"$\1.\2", t)                   # $ 12 . 95 -> $12.95
    t = re.sub(r"(?<![\d$])(\d{1,3}),(\d{2})\s*$", r"\1.\2", t, flags=re.M)              # 12,95 at line end
    t = re.sub(r"\$\s*([lI|])(\d)", r"$1\2", t)                                          # $l2 -> $12
    t = re.sub(r"\$\s+(\d)", r"$\1", t)
    return t


# ----------------------------------------------------------------------------- parse
def split_multi_price_lines(text: str) -> list[str]:
    """Two-column menus: Tesseract reads straight across, giving 'Dish A $12.00   Dish B $14.50'.
    Person B's parser takes one price per line, so cut such lines after each price."""
    out = []
    for line in text.splitlines():
        if len(kw.PRICE_RE.findall(line)) > 1:
            out += [seg.strip() for seg in re.findall(r".+?\$\s?\d{1,3}(?:\.\d{2})?(?![\d,])", line) if seg.strip()]
        else:
            out.append(line)
    return out


def parse_menu_text(text: str) -> dict:
    """Run Person B's exact parser + keyword lists on OCR text."""
    lines = ext.page_lines(f"<html><body>{'<br>'.join(split_multi_price_lines(fix_ocr_prices(text)))}</body></html>")
    items = ext.parse_items(lines, allow_bare=True)
    return {"items": items, "flags": ext.dietary_flags(text), "protein": ext.protein_flag(text)}


def dish_table(items: list[dict]) -> pd.DataFrame:
    """B's rule: dedupe, keep prices in [1,150], drop add-ons, one (lowest) price per dish."""
    if not items:
        return pd.DataFrame(columns=["item_name", "price"])
    d = pd.DataFrame(items)
    d["_k"] = d.item_name.str.lower()
    d = d.drop_duplicates(["_k", "variant", "price"])
    d = d[(d.price >= MIN_PRICE) & (d.price <= MAX_PRICE)]
    d = d[~d.item_name.str.contains(ADDON_RE)]
    return d.groupby("_k").agg(item_name=("item_name", "first"), price=("price", "min")).reset_index(drop=True)


PDF_ADDON_RE = re.compile(r"\b(?:sub(?:stitute)?\s*:|make it a meal\b|upgrade\b)", re.I)
PDF_PRICE_RE = re.compile(
    r"(?P<name>.+?)\s+(?:\$\s*)?(?P<price>\d{1,3}(?:\.\d{1,2})?)"
    r"(?:\s*/\s*\d{1,3}(?:\.\d{1,2})?)?(?=\s{4,}|\s*$)"
)
PDF_LEADER_RE = re.compile(r"(?:\s*[.·…]{2,}|\s+[.-][a-z]{15,}).*$")


def parse_pdf_candidates(text: str) -> dict:
    """Normalize printed price rows before using Person B's item parser."""
    priced_lines = []
    for line in fix_ocr_prices(text).splitlines():
        for match in PDF_PRICE_RE.finditer(line.strip()):
            raw_name = match["name"]
            name = PDF_LEADER_RE.sub("", raw_name).strip(" .-–—|*©¢»+")
            if PDF_ADDON_RE.search(raw_name) or ADDON_RE.search(name) or ext.is_label(name):
                continue
            # A price with no nearby name must not be reassigned to the preceding OCR line.
            if len(name) < 3 or len(name) > 60 or not name[0].isalpha():
                continue
            priced_lines.append(f"{name} ${float(match['price']):.2f}")
    parsed = parse_menu_text("\n".join(priced_lines))
    return {**parsed, "flags": ext.dietary_flags(text), "protein": ext.protein_flag(text)}


def restaurant_row(rid, texts, confs, urls, parsed=None):
    """Combine all images of one restaurant into one row with the team's schema columns."""
    full = "\n".join(texts)
    p = parse_menu_text(full) if parsed is None else parsed
    dishes = dish_table(p["items"])
    readable = len(full.strip()) >= MIN_CHARS and np.mean(confs) >= MIN_CONF
    row = {"restaurant_id": rid, "menu_source": "ocr",
           "n_menu_items": len(dishes) if len(dishes) else np.nan,
           "median_entree_price": round(float(dishes.price.median()), 2) if len(dishes) else np.nan,
           "vegan_option": p["flags"]["vegan"] if readable else np.nan,
           "halal_option": p["flags"]["halal"] if readable else np.nan,
           "gluten_free_option": p["flags"]["gluten_free"] if readable else np.nan,
           "high_protein_flag": p["protein"] if readable else np.nan,
           "date_acquired": TODAY, "n_images": len(texts),
           "ocr_mean_conf": round(float(np.mean(confs)), 1), "image_urls": ";".join(urls)}
    return row


# ----------------------------------------------------------------------------- download / pdf
def fetch_file(url: str, cache_dir: Path = RAW_IMAGES) -> Path | None:
    path = cache_dir / (hashlib.sha1(url.encode()).hexdigest()[:16] + (Path(urlparse(url).path).suffix.lower() or ".bin"))
    if path.exists():
        return path
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
    except requests.RequestException:
        return None
    finally:
        time.sleep(DELAY_SECONDS)
    path.write_bytes(r.content)
    return path


def load_images(path: Path, max_pdf_pages: int | None = MAX_IMAGES_PER_RESTAURANT):
    """Yield BGR arrays: one for an image file, one per page for an image-only PDF."""
    if path.suffix.lower() == ".pdf":
        import pdfplumber
        from pdf2image import convert_from_path
        with pdfplumber.open(path) as pdf:
            chars = sum(len(pg.extract_text() or "") for pg in pdf.pages)
            n = len(pdf.pages)
        if chars / max(n, 1) > 40:            # has a text layer: Person C's job, not OCR
            return
        last_page = n if max_pdf_pages is None else min(n, max_pdf_pages)
        for pil in convert_from_path(str(path), dpi=250, first_page=1, last_page=last_page):
            yield cv2.cvtColor(np.array(pil.convert("RGB")), cv2.COLOR_RGB2BGR)
    else:
        pil = Image.open(path).convert("RGB")
        if min(pil.size) < 300:               # thumbnails and icons are not menus
            return
        yield cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N restaurants")
    ap.add_argument("--restaurant-id", help="project ID for a targeted PDF run")
    ap.add_argument("--pdf-url", help="direct URL to the scanned menu PDF")
    ap.add_argument("--output-dir", type=Path, help="separate folder for a targeted PDF run")
    args = ap.parse_args()

    targeted = any((args.restaurant_id, args.pdf_url, args.output_dir))
    if targeted:
        if not all((args.restaurant_id, args.pdf_url, args.output_dir)) or args.limit is not None:
            ap.error("use --restaurant-id, --pdf-url and --output-dir together without --limit")
        pdf_url = urlparse(args.pdf_url)
        if pdf_url.scheme not in {"http", "https"} or not pdf_url.netloc or not pdf_url.path.lower().endswith(".pdf"):
            ap.error("--pdf-url must be an HTTP(S) URL to a PDF")
        output_dir = args.output_dir.resolve()
        menu_output = output_dir / D_OCR_MENUS.name
        text_output = output_dir / OCR_TEXT.name
        if menu_output.resolve() == D_OCR_MENUS.resolve() or text_output.resolve() == OCR_TEXT.resolve():
            ap.error("--output-dir must keep both outputs separate from the standard project CSVs")
        cache_dir = output_dir / "raw_images"
        cache_dir.mkdir(parents=True, exist_ok=True)
        links = pd.DataFrame([{"restaurant_id": args.restaurant_id, "image_url": args.pdf_url}])
        max_pdf_pages = None
    else:
        links = pd.read_csv(IMAGE_LINKS)
        menu_output, text_output = D_OCR_MENUS, OCR_TEXT
        cache_dir = RAW_IMAGES
        max_pdf_pages = MAX_IMAGES_PER_RESTAURANT

    ids = list(dict.fromkeys(links.restaurant_id))[: args.limit]
    text_rows, menu_rows = [], []
    for i, rid in enumerate(ids, 1):
        texts, confs, urls = [], [], []
        for L in links[links.restaurant_id == rid].head(MAX_IMAGES_PER_RESTAURANT).itertuples():
            f = fetch_file(L.image_url, cache_dir)
            if not f:
                if targeted:
                    ap.error("could not download the supplied PDF")
                continue
            for k, arr in enumerate(load_images(f, max_pdf_pages)):
                txt, conf, how = ocr_best(arr)
                if conf < 0:
                    continue
                texts.append(txt); confs.append(conf); urls.append(L.image_url)
                text_rows.append({"restaurant_id": rid, "image_url": L.image_url, "page": k,
                                  "ocr_mean_conf": round(conf, 1), "settings": how, "text": txt})
        if texts:
            parsed = parse_pdf_candidates("\n".join(texts)) if targeted else None
            menu_rows.append(restaurant_row(rid, texts, confs, urls, parsed))
        print(f"[{i}/{len(ids)}] {rid}: images OCRed={len(texts)}")

    cols = ["restaurant_id", "menu_source", "n_menu_items", "median_entree_price", "vegan_option", "halal_option",
            "gluten_free_option", "high_protein_flag", "date_acquired", "n_images", "ocr_mean_conf", "image_urls"]
    if targeted and not text_rows:
        ap.error("D2 found no OCR text. Check whether the PDF already has a text layer or is unreadable.")
    pd.DataFrame(menu_rows, columns=cols).to_csv(menu_output, index=False)
    pd.DataFrame(text_rows).to_csv(text_output, index=False)
    if targeted:
        dish_table(parsed["items"]).to_csv(output_dir / "ocr_price_candidates.csv", index=False)
    got = sum(1 for r in menu_rows if pd.notna(r["n_menu_items"]))
    print(f"\nrestaurants with OCR text: {len(menu_rows)} | with prices: {got} -> {menu_output}")
    if not targeted:
        log_step("d2_ocr_extract", restaurants=len(ids), with_text=len(menu_rows), with_prices=got,
                 tesseract=str(pytesseract.get_tesseract_version()))
