"""Price regex and keyword lists. Send this file to Person Daheem so PDFs are flagged identically."""
import re

# $12, $12.50, $ 9.95. Rejects $1,200 and ignores "$" with no digits.
PRICE_RE = re.compile(r"\$\s?(\d{1,3}(?:\.\d{2})?)(?![\d,])")

DIETARY_PATTERNS = {
    "vegan":       re.compile(r"\bvegan\b", re.I),
    "vegetarian":  re.compile(r"\bvegetarian\b|\(v\)", re.I),
    "halal":       re.compile(r"\bhalal\b|\bhalaal\b", re.I),
    # "gluten intolerant friendly" is how some chains (e.g. Blanco Cantina) label gluten-free dishes
    # [\s-]* also catches "Gluten- Free" split across two lines; "glutenwise" is Boston Pizza's label
    "gluten_free": re.compile(r"gluten[\s-]*(?:free|friendly|wise)|gluten[\s-]?intolerant|\bGF\b|\(gf\)", re.I),
}

PROTEIN_CLAIM_RE = re.compile(
    r"high[\s-]?protein|protein[\s-]?packed|protein bowl|protein boost", re.I)

# "25g protein", "25 grams of protein", "protein: 25g"
PROTEIN_GRAM_RE = re.compile(
    r"\b\d{1,3}\s?(?:g|grams?)\b[^.\n]{0,30}\bprotein\b"
    r"|\bprotein\b[^.\n]{0,30}\b\d{1,3}\s?(?:g|grams?)\b", re.I)

# Used only when the OSM cuisine tag is missing. Needs >= 2 hits to assign.
CUISINE_KEYWORDS = {
    "italian":  ["pasta", "pizza", "risotto", "lasagna", "gnocchi", "tiramisu"],
    "mexican":  ["taco", "burrito", "quesadilla", "enchilada", "guacamole", "nachos"],
    "chinese":  ["dumpling", "chow mein", "lo mein", "fried rice", "kung pao", "dim sum"],
    "japanese": ["sushi", "ramen", "sashimi", "tempura", "udon", "teriyaki"],
    "indian":   ["curry", "tikka", "masala", "naan", "biryani", "samosa"],
    "thai":     ["pad thai", "green curry", "tom yum", "satay", "lemongrass"],
    "greek":    ["souvlaki", "gyro", "tzatziki", "feta", "moussaka"],
    "burger":   ["burger", "fries", "milkshake", "onion rings"],
    "vietnamese": ["pho", "banh mi", "vermicelli", "spring roll"],
    "middle_eastern": ["shawarma", "falafel", "hummus", "kebab", "tabbouleh"],
}

# Prices written without a $ ("Caesar Salad 18", a line that is just "20.5", "41 / 57").
# Used only on menu pages that have no $ prices, and only if 5+ lines match.
BARE_PRICE_RE = re.compile(
    r"(?<![\d.,+$/])\b(\d{1,3}(?:\.\d{1,2})?)(?:\s*/\s*\d{1,3}(?:\.\d{1,2})?)?\s*$")

# Words that are not dish names: ordering-platform buttons, currency, sizes, portions.
# A "name" made only of these (plus numbers and punctuation) is a label, not a dish.
LABEL_WORDS_RE = re.compile(
    r"\b(?:order this item(?: for takeout)?|add to (?:cart|order)|place your order|customi[sz]e|in[- ]store|"
    r"sale|price|new|sold out|add|"
    r"from|only|each|ea|for|per|cad|usd|starting at|serves?|vendors?|"
    r"x+[- ]?large|xl|large|lg|medium|med|small|sm|regular|reg|half|full|single|double|"
    r"inch(?:es)?|oz|ml|lb|lbs|g|pcs?|pieces?|rolls?|bottle|can|glass|cup|s|m|l|x)\b", re.I)

# Priced lines that are not menu items at all
DROP_ITEM_RE = re.compile(
    r"gift ?card|per month|/month|subscription|shipping|delivery fee|minimum order|\bsave \$|\bkm\b", re.I)

# Cookie / consent banners (their vendor lists and counts look like menus to the parser)
COOKIE_RE = re.compile(r"cookie|consent|onetrust|cybot|gdpr", re.I)

# Expired restaurant domains now parked and listed for sale (e.g. "Buy-it-now", "Asking $195")
PARKED_RE = re.compile(r"domain (?:is |may be )?for sale|buy-it-now|make an offer|this domain", re.I)
