"""Whole-word matching that copes with Italian job titles."""
import re
import unicodedata

# "Cameriera/e", "Addetto/-a", "Addetti(e)": drop the second gender ending
GENDER_RE = re.compile(r"(?<=[a-z])(?:\s?/\s?-?(?:trice|a|e|i|o)|\(-?(?:trice|a|e|i|o)\))(?![a-z])")


def normalize(text: str) -> str:
    """Lower case, no accents, no double gender endings."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("’", "'")
    return " ".join(GENDER_RE.sub("", text).split())


def match_terms(text: str, terms: list[str]) -> list[str]:
    """Whole words only; "*" stands for any word ending: "camerier*" = cameriera, cameriere."""
    text = normalize(text)
    found = []
    for term in terms:
        pattern = re.escape(normalize(term)).replace(r"\*", r"[a-z]*").replace(r"\ ", r"[\s-]+")
        if re.search(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", text):
            found.append(term)
    return found
