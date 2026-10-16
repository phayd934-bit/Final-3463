"""Pure functions for turning cached HTML into items, prices and flags."""
from bs4 import BeautifulSoup   # turns raw HTML into a tree you can search and strip
from keywords import *

def page_lines(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    # Some sites put content inside <header> so if a site gives empty results,
    # check here first
    for t in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        t.decompose()
    lines = [re.sub(r"\s+", " ", l).strip() for l in soup.get_text("\n").split("\n")]
    return [l for l in lines if l]

def parse_items(lines: list[str]) -> list[dict]:
    """A line with a price is an item. If the line is only a price, the item name is the line above."""
    items = []
    for i, line in enumerate(lines):
        m = PRICE_RE.search(line)
        if not m:
            continue
        price = float(m.group(1))
        name = PRICE_RE.sub("", line)
        name = re.sub(r"[\.\-–—:|·•\s]+$", "", name).strip(" .-–—:|·•")
        if len(name) < 3 and i > 0:
            name = lines[i - 1]
        if len(name) < 3 or len(name) > 120:
            continue
        items.append({"item_name": name, "price": price, "raw_line": line})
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
