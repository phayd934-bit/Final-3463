"""Step D3: test the OCR pipeline on SYNTHETIC menus whose correct answers we know.

Why: the real image menus are only reachable from a machine with internet, and hand-checking is slow.
This gives a repeatable sanity test of preprocessing + Tesseract + price parsing + flag keywords across
messy layouts (two columns, dark background, rotation, noise, low resolution, dot leaders).
It is NOT the accuracy figure for the report. The report number comes from d4 (real menus, hand-checked).

Run:  python d3_synthetic_test.py     -> data/synthetic/*.png, outputs/synthetic_ocr_test.csv
"""
import random

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from rapidfuzz import fuzz

from d_common import *
import d2_ocr_extract as d2

SYN = DATA / "synthetic"
SYN.mkdir(exist_ok=True)
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/truetype/liberation/", "C:/Windows/Fonts/"]
FONTS = ["DejaVuSans.ttf", "LiberationSerif-Regular.ttf", "arial.ttf", "georgia.ttf"]


def font(size, i=0):
    for d in FONT_DIRS:
        for f in FONTS[i:] + FONTS[:i]:
            try:
                return ImageFont.truetype(d + f, size)
            except OSError:
                continue
    return ImageFont.load_default()


DISHES = [("Butter Chicken", 18.5), ("Lamb Rogan Josh", 21.0), ("Paneer Tikka Masala", 17.5), ("Chicken Biryani", 16.0),
          ("Garlic Naan", 4.5), ("Vegetable Samosas", 7.0), ("Mango Lassi", 5.5), ("Beef Burger", 15.5),
          ("Caesar Salad", 12.0), ("Fish and Chips", 17.0), ("Margherita Pizza", 16.5), ("Pad Thai", 15.0),
          ("Pho Tai", 14.5), ("Teriyaki Bowl", 13.5), ("Falafel Wrap", 11.5), ("Club Sandwich", 14.0),
          ("Mushroom Risotto", 19.0), ("Tom Yum Soup", 9.5), ("Spring Rolls", 8.0), ("Ribeye Steak", 34.0)]


def draw_menu(dishes, layout, notes=(), seed=0):
    rnd = random.Random(seed)
    W, H = (1400, 1100) if layout != "low_res" else (700, 560)
    dark = layout == "dark_bg"
    img = Image.new("RGB", (W, H), (25, 25, 30) if dark else (252, 250, 244))
    dr = ImageDraw.Draw(img)
    fg = (240, 235, 220) if dark else (20, 20, 20)
    fs = 34 if layout != "low_res" else 17
    f, ft = font(fs, seed % 2), font(int(fs * 1.5), seed % 2)
    dr.text((W // 2 - 140 * (W / 1400), 30), "OUR MENU", font=ft, fill=fg)
    y0 = int(110 * W / 1400)
    step = int(fs * 1.9)
    cols = 2 if layout == "two_col" else 1
    per = int(np.ceil(len(dishes) / cols))
    for i, (name, price) in enumerate(dishes):
        c, r = divmod(i, per)
        x = int(60 * W / 1400) + c * (W // 2)
        y = y0 + r * step
        if layout == "bare":
            txt = f"{name}   {price:.2f}"
        elif layout == "leaders":
            txt = f"{name} " + "." * 8 + f" ${price:.2f}"
        else:
            txt = f"{name}   ${price:.2f}"
        dr.text((x, y), txt, font=f, fill=fg)
    y = y0 + per * step + 20
    for n in notes:
        dr.text((int(60 * W / 1400), y), n, font=font(int(fs * 0.75)), fill=fg)
        y += int(fs * 1.2)
    arr = np.array(img)
    if layout == "rotated":
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 3.5, 1.0)
        arr = cv2.warpAffine(arr, M, (W, H), borderValue=(252, 250, 244))
    if layout == "noisy":
        arr = cv2.GaussianBlur(arr, (5, 5), 0)
        arr = np.clip(arr.astype(int) + np.random.RandomState(seed).normal(0, 14, arr.shape), 0, 255).astype("uint8")
    if layout == "photo_bg":   # text over a gradient "photo"
        grad = np.tile(np.linspace(180, 235, W, dtype="uint8"), (H, 1))
        bg = np.stack([grad, grad - 20, grad - 40], axis=2)
        mask = (arr.sum(axis=2) < 300)[..., None]
        arr = np.where(mask, arr, bg).astype("uint8")
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


LAYOUTS = ["clean", "bare", "two_col", "dark_bg", "rotated", "noisy", "low_res", "leaders", "photo_bg"]
NOTE_SETS = [(), ("(V) vegan options available",), ("Gluten-free pasta available on request",), ("Halal chicken and beef",),
             ("High protein bowls - 35g protein",), ("(V) vegan  |  gluten-free  |  halal",)]


def match(found: pd.DataFrame, name, price):
    if found.empty:
        return False
    return any(fuzz.partial_ratio(name.lower(), n.lower()) >= 80 and abs(p - price) < 0.01
               for n, p in zip(found.item_name, found.price))


rows = []
for k, layout in enumerate(LAYOUTS):
    for rep in range(2):
        seed = k * 10 + rep
        rnd = random.Random(seed)
        dishes = rnd.sample(DISHES, 10)
        notes = NOTE_SETS[(k + rep) % len(NOTE_SETS)]
        truth = {"vegan": any("vegan" in n.lower() for n in notes), "halal": any("halal" in n.lower() for n in notes),
                 "gluten_free": any("gluten" in n.lower() for n in notes), "protein": any("protein" in n.lower() for n in notes)}
        bgr = draw_menu(dishes, layout, notes, seed)
        name = f"{layout}_{rep}"
        cv2.imwrite(str(SYN / f"{name}.png"), bgr)
        text, conf, how = d2.ocr_best(bgr)
        p = d2.parse_menu_text(text)
        found = d2.dish_table(p["items"])
        hit = sum(match(found, n, pr) for n, pr in dishes)
        true_med = float(np.median([pr for n, pr in dishes]))
        rows.append({"image": name, "layout": layout, "ocr_mean_conf": round(conf, 1), "settings": how,
                     "dishes_true": len(dishes), "dishes_found": len(found), "dishes_correct": hit,
                     "recall": hit / len(dishes), "precision": hit / len(found) if len(found) else 0.0,
                     "median_price_true": true_med,
                     "median_price_found": float(found.price.median()) if len(found) else np.nan,
                     "flags_correct": sum([p["flags"]["vegan"] == truth["vegan"], p["flags"]["halal"] == truth["halal"],
                                           p["flags"]["gluten_free"] == truth["gluten_free"], p["protein"] == truth["protein"]]),
                     "flags_total": 4})
res = pd.DataFrame(rows)
res["median_price_ok"] = (res.median_price_true - res.median_price_found).abs() <= 0.5
res.to_csv(OUTPUTS / "synthetic_ocr_test.csv", index=False)

print(res.groupby("layout").agg(recall=("recall", "mean"), precision=("precision", "mean"),
                                price_ok=("median_price_ok", "mean"), conf=("ocr_mean_conf", "mean")).round(2).to_string())
tot = res[["dishes_true", "dishes_found", "dishes_correct", "flags_correct", "flags_total"]].sum()
print(f"\nOVERALL ({len(res)} images): dish recall {tot.dishes_correct / tot.dishes_true:.0%}, "
      f"precision {tot.dishes_correct / max(tot.dishes_found, 1):.0%}, "
      f"flag accuracy {tot.flags_correct / tot.flags_total:.0%}, median price within $0.50 in {res.median_price_ok.mean():.0%}")
log_step("d3_synthetic_test", images=len(res), recall=round(tot.dishes_correct / tot.dishes_true, 3),
         flag_accuracy=round(tot.flags_correct / tot.flags_total, 3))
