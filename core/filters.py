"""Keyword, place, percentage and language filters."""
import re

from .models import Job
from .terms import match_terms, normalize

LANGUAGE_NAMES = {"de": "tedesco", "fr": "francese", "en": "inglese"}  # languages NOT spoken
LANGUAGE_WORDS = {
    "tedesco": r"tedesc[oa]|svizzero[- ]tedesco|deutsch(?:kenntnisse)?|german",
    "francese": r"francese|franzosisch|francais",
    "inglese": r"inglese|englisch|english",
}
OPTIONAL_RE = re.compile(r"gradit|preferenzial|vantaggio|auspicabil|apprezzat|\bplus\b|atout|von vorteil|"
                         r"costituisce titolo|non (?:e )?(?:necessari|richiest|indispensabil)")
REQUIRED_RE = re.compile(r"richiest|obbligatori|indispensabil|necessari|essenzial|requisit|"
                         r"(?:ottim|buon|discret)[aei] (?:\w+ )?(?:conoscenz|padronanz)|conoscenz\w+ (?:ottim|buon)|"
                         r"padronanz|madrelingua|fluent|parlat[oa]|erforderlich")
PART_TIME_RE = re.compile(r"tempo parziale|part[- ]?time|teilzeit|temps partiel", re.I)
GERMAN_AD_RE = re.compile(r"\b(und|oder|wir|sie|mit|fur|der|die|das|ist|deine?|ihre?)\b")


def location_state(job: Job, config: dict) -> str:
    """"ok" in Ticino, "out" elsewhere, "unknown" when it cannot be told."""
    if job.canton:
        return "ok" if job.canton == "TI" else "out"
    if match_terms(job.location, config.get("outside_places", [])):
        return "out"
    return "ok" if match_terms(job.location, config["ticino_places"]) else "unknown"


def language_check(job: Job) -> tuple[str, str]:
    """(reason to reject, doubt)."""
    noted = []
    for code, level in job.languages.items():
        name = LANGUAGE_NAMES.get(code)
        if not name:
            continue
        if level in ("INTERMEDIATE", "PROFICIENT"):
            return f"richiede {name}", ""
        noted.append(f"{name} citato")

    text = normalize(f"{job.title}. {job.description}")
    for sentence in re.split(r"[.;•!?]| - ", text):
        if OPTIONAL_RE.search(sentence):
            continue
        for name, words in LANGUAGE_WORDS.items():
            if not re.search(rf"\b(?:{words})\b", sentence):
                continue
            # "italiano o tedesco": Italian may be enough, so only a doubt
            alternative = re.search(r"italian\w* (?:o|oppure) |(?: o| oppure) (?:l')?italian", sentence)
            if REQUIRED_RE.search(sentence) and not alternative:
                return f"richiede {name}", ""
            noted.append(f"{name} citato")

    german = len(GERMAN_AD_RE.findall(normalize(job.description)))
    if german >= 8 or re.search(r"\b[mw]\s?/\s?[wmf]\s?/\s?[dx]\b", job.title, re.I):
        noted.append("annuncio in tedesco")
    return "", ", ".join(dict.fromkeys(noted))


def common_rejection(job: Job, config: dict) -> str:
    if location_state(job, config) == "out":
        return f"fuori Ticino: {job.location}"
    minimum = config.get("min_workload")
    if minimum and job.workload and job.workload[1] < minimum:
        return f"percentuale {job.workload[1]}% (minimo {minimum}%)"
    return ""


def listing_rejection(job: Job, config: dict) -> str:
    """Sure rejections from the listing alone. Also fills job.matched from the title."""
    hits = match_terms(job.title, config["negative_keywords"])
    if hits:
        return f"parola esclusa '{hits[0]}'"
    job.matched = match_terms(job.title, config["positive_keywords"])
    return common_rejection(job, config)


def description_rejection(job: Job, config: dict) -> str:
    """Sure rejections after the whole ad was read."""
    hits = match_terms(job.description, config.get("description_negative_keywords", []))
    if hits:
        return f"la descrizione contiene '{hits[0]}'"
    return common_rejection(job, config) or language_check(job)[0]


def doubts(job: Job, config: dict) -> list[str]:
    """Reasons to send the job in the periodic summary instead of right away.

    Call only when something matched. If the title did not match, job.matched is filled
    from the description.
    """
    reasons = []
    if not job.matched:
        job.matched = match_terms(job.description, config.get("description_keywords", []))
        reasons.append("mansione solo nel testo")
    if location_state(job, config) == "unknown":
        reasons.append("luogo da verificare")
    if not job.workload and (job.part_time or PART_TIME_RE.search(job.title)):
        reasons.append("tempo parziale, percentuale non indicata")
    language = language_check(job)[1]
    if language:
        reasons.append(language)
    return reasons
