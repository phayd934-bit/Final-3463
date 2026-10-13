"""Price regex and keyword lists. Send this file to Person Daheem so PDFs are flagged identically."""
import re

# $12, $12.50, $ 9.95. Rejects $1,200 and ignores "$" with no digits.
PRICE_RE = re.compile(r"\$\s?(\d{1,3}(?:\.\d{2})?)(?![\d,])")

DIETARY_PATTERNS = {
    "vegan":       re.compile(r"\bvegan\b", re.I),
    "vegetarian":  re.compile(r"\bvegetarian\b|\(v\)", re.I),
    "halal":       re.compile(r"\bhalal\b|\bhalaal\b", re.I),
    "gluten_free": re.compile(r"gluten[\s-]?free|\bGF\b|\(gf\)", re.I),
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
