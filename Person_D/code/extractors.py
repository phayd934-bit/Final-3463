"""Pure functions for turning cached HTML into items, prices and flags."""
from bs4 import BeautifulSoup   # turns raw HTML into a tree you can search and strip
from keywords import *

def page_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "nav", "footer"]):
        t.decompose()
    # Remove the site's top banner <header>, but keep <header> tags inside the page content:
    # some menus (e.g. Saltlik) put each dish's name and price inside its own <header>.
    for h in soup.find_all("header"):
        if not h.find_parent(["main", "article", "section", "li"]):
            h.decompose()
    # Remove cookie/consent banners (Congress Coffee's listed ~40 ad vendors with counts)
    for t in soup.find_all(True):
        if t.decomposed or t.name in ("html", "body", "main"):
            continue
        attrs = " ".join([t.get("id") or ""] + list(t.get("class") or []))
        if attrs and COOKIE_RE.search(attrs):
            t.decompose()
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", soup.get_text("\n"))   # invisible zero-width characters
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]
    return [l for l in lines if l]


def _clean_name(s: str) -> str:
    s = re.sub(r"[\.\-–—:|·•/*\s]+$", "", s)
    return s.strip(" .-–—:|·•/*")


def is_label(s: str) -> bool:
    """True for size/portion/button text like '10inch Small', 'S M L', '2 ea', 'CAD', 'Order this item'."""
    t = re.sub(r"\d", " ", s)            # '10inch' -> ' inch'
    t = LABEL_WORDS_RE.sub(" ", t)
    return len(re.findall(r"[^\W\d_]", t)) < 3   # fewer than 3 letters left (any alphabet)


def _parse(lines: list[str], pattern) -> list[dict]:
    items = []
    for i, line in enumerate(lines):
        m = pattern.search(line)
        if not m:
            continue
        price = float(m.group(1))
        name = _clean_name(pattern.sub("", line))
        variant = ""
        if len(name) < 3 or is_label(name):
            # The text next to the price is a size or a button, or there is none:
            # walk back (up to 12 lines) to the nearest line that looks like a dish name,
            # skipping other prices, size labels and lowercase or long description lines.
            variant, name = name, ""
            for j in range(i - 1, max(-1, i - 13), -1):
                prev = lines[j]
                if pattern.search(prev) or PRICE_RE.search(prev):
                    continue
                if is_label(prev):
                    variant = variant or _clean_name(prev)
                    continue
                if prev[:1].islower() or len(prev) > 60:
                    continue
                name = _clean_name(prev)
                break
        if len(name) < 3 or len(name) > 120 or DROP_ITEM_RE.search(f"{name} {variant} {line}"):
            continue
        items.append({"item_name": name, "price": price, "variant": variant, "raw_line": line})
    return items


def parse_items(lines: list[str], allow_bare: bool = False) -> list[dict]:
    """A line with a price is an item. If the text beside the price is not a dish name,
    the name is the nearest suitable line above.
    allow_bare=True (menu pages only): if there are no $ prices, accept prices without a $,
    but only when at least 5 lines match AND the median is at least 5, so serving counts
    ('Serves 2'), quantities and other stray numbers don't count as a menu."""
    if any(PARKED_RE.search(l) for l in lines[:200]):
        return []                       # a parked domain for sale, not a restaurant site
    items = _parse(lines, PRICE_RE)
    if not items and allow_bare:
        bare = _parse(lines, BARE_PRICE_RE)
        prices = sorted(it["price"] for it in bare)
        if len(bare) >= 5 and prices[len(prices) // 2] >= 5:
            items = bare
    return items


def dietary_flags(text: str) -> dict:
    return {k: bool(p.search(text)) for k, p in DIETARY_PATTERNS.items()}

def protein_flag(text: str) -> bool:
    return bool(PROTEIN_CLAIM_RE.search(text) or PROTEIN_GRAM_RE.search(text))

def infer_cuisine(text: str):
    t = text.lower()
    # The line below can have a bug where it gives false vietnamese labels, such as matching
    # 'pho' with 'photo' which appears in a lot of restaurant pages
    scores = {c: sum(len(re.findall(rf"\b{re.escape(w)}s?\b", t)) for w in words)
              for c, words in CUISINE_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 2 else None
