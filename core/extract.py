"""Shared extraction: schema.org JobPosting (JSON-LD), salary, percentage, contract."""
import html
import json
import re

from bs4 import BeautifulSoup

from .models import Job

MAX_DESCRIPTION = 6000


def clean_text(value: str) -> str:
    if not value:
        return ""
    if "&lt;" in value:
        value = html.unescape(value)
    soup = BeautifulSoup(value, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def find_job_posting(page: str) -> dict | None:
    soup = BeautifulSoup(page, "lxml")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text(), strict=False)
        except ValueError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None


def format_salary(low, high, currency="", period="") -> str:
    numbers = []
    for n in (low, high):
        try:
            if float(n) > 0:
                numbers.append(f"{float(n):,.0f}".replace(",", "."))
        except (TypeError, ValueError):
            pass
    if not numbers:
        return ""
    text = " - ".join(dict.fromkeys(numbers))
    period = {"year": "anno", "month": "mese", "week": "settimana", "day": "giorno", "hour": "ora"}.get(
        str(period or "").lower(), "")
    return f"{text} {currency or ''}".strip() + (f" / {period}" if period else "")


def apply_job_posting(job: Job, data: dict) -> None:
    """Fills only what the listing did not already provide."""
    job.description = clean_text(data.get("description", ""))[:MAX_DESCRIPTION] or job.description
    org = data.get("hiringOrganization")
    if not job.company and isinstance(org, dict):
        job.company = clean_text(org.get("name", ""))

    if not job.location:
        locations = data.get("jobLocation") or []
        places = []
        for loc in locations if isinstance(locations, list) else [locations]:
            address = loc.get("address") if isinstance(loc, dict) else None
            if isinstance(address, str):
                places.append(address)
            elif isinstance(address, dict):
                parts = [address.get(k) for k in ("addressLocality", "addressRegion", "addressCountry")]
                parts = [p.get("name") if isinstance(p, dict) else p for p in parts]
                places.append(", ".join(dict.fromkeys(str(p) for p in parts if p)))
        job.location = " | ".join(dict.fromkeys(p for p in places if p))[:200]

    kinds = str(data.get("employmentType", "")).upper()
    if "PART_TIME" in kinds and "FULL_TIME" not in kinds:
        job.part_time = True

    salary = data.get("baseSalary")
    if not job.salary and isinstance(salary, dict):
        value = salary.get("value")
        if isinstance(value, dict):
            job.salary = format_salary(value.get("minValue", value.get("value")), value.get("maxValue"),
                                       salary.get("currency"), value.get("unitText"))
        else:
            job.salary = format_salary(value, None, salary.get("currency"))


SALARY_RE = re.compile(
    r"(?:CHF|Fr\.)\s?\d{1,3}(?:['’.\s]?\d{3})*(?:[.,]\d{1,2})?"
    r"(?:\s*(?:-|–|—|a)\s*(?:CHF|Fr\.)?\s?\d{1,3}(?:['’.\s]?\d{3})*(?:[.,]\d{1,2})?)?", re.I)
PERCENT_RE = re.compile(r"(?<![\d.,])(\d{1,3})\s*%?\s*(?:(?:-|–|—|/|a|al)\s*(\d{1,3})\s*)?%")
WORKLOAD_WORDS = (r"(?:grado d['’]occupazione|grado di occupazione|percentuale(?: lavorativa)?|pensum|"
                  r"occupazione al|impiego al|lavoro al|tempo parziale al)")


def read_workload(title: str, description: str = "") -> tuple[int, int] | None:
    """(min, max) percentage stated in the title, or next to wording about it in the text."""
    found = PERCENT_RE.search(title)
    if not found:
        near = re.search(WORKLOAD_WORDS + r"\W{0,15}(?:(?:del|al|di) )?", description, re.I)
        found = near and PERCENT_RE.match(description, near.end())
    if not found:
        return None
    values = [int(v) for v in found.groups() if v]
    return (min(values), max(values)) if 0 < max(values) <= 100 else None


def read_contract(job: Job) -> str:
    """Contract type as written in the ad. Only informative: nothing is rejected on it."""
    text = f"{job.title} {job.description}"
    kinds = []
    if re.search(r"(?:tempo|contratto|durata) indeterminat|\bunbefristet|posto fisso|Festanstellung", text, re.I):
        kinds.append("Tempo indeterminato")
    if re.search(r"\bstagional|\bstagione (?:estiva|invernale|\d{4})|saisonstelle", text, re.I):
        kinds.append("Stagionale")
    if re.search(r"tempo determinato|durata determinata|contratto determinato|\bbefristet", text, re.I):
        kinds.append("Tempo determinato")
    if re.search(r"tramite agenzia|lavoro temporaneo|contratto temporaneo|"
                 r"agenzia (?:di|per il) (?:collocamento|lavoro|impiego)", text, re.I):
        kinds.append("Agenzia / temporaneo")
    if job.contract:  # what the site declares wins over guesses about the duration
        declared = job.contract.split(", ")
        kinds = declared + [k for k in kinds if k in ("Stagionale", "Agenzia / temporaneo")]
    return ", ".join(dict.fromkeys(kinds))


def complete_from_text(job: Job) -> None:
    """Fills the remaining fields by reading the text of the ad."""
    if not job.salary:
        m = SALARY_RE.search(job.description)
        if m and re.search(r"salario|stipendio|paga|retribuzion|lordi|all['’]ora|orari|mensil|lohn",
                           job.description[max(0, m.start() - 100): m.end() + 60], re.I):
            job.salary = m.group(0).strip(" .")
    job.workload = job.workload or read_workload(job.title, job.description)
    job.contract = read_contract(job)
