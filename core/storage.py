"""Persistent deduplication in seen_jobs.json."""
import json
import re
import time
from datetime import date, timedelta
from pathlib import Path

KEEP_DAYS = 120
CROSS_SITE_DAYS = 30
REFRESH_DAYS = 7  # rewrite "last listed" dates rarely, to keep commits small


def cross_key(company: str, title: str) -> str:
    """Same company + title on two boards = same ad."""
    def norm(s):
        return re.sub(r"[^a-z0-9]+", "", s.lower())

    name = company.lower().replace("ente ospedaliero cantonale", "eoc")
    name = re.sub(r"\([^)]*\)", " ", name)
    name = re.split(r",\s*succursale", name)[0]
    name = re.sub(r"\b(sa|ag|sagl|gmbh|svizzera|switzerland|schweiz|suisse)\b", " ", name)
    return f"{norm(name)}|{norm(title)}" if norm(name) else ""


# words that do not identify a place well enough to tell two openings apart
GENERIC_PLACES = set("remote hybrid onsite office united states usa america canada kingdom england "
                     "spain switzerland india china japan australia ireland france germany poland "
                     "sweden finland mexico brazil ticino tessin svizzera schweiz suisse".split())


def place_words(location: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]{3,}", location.lower())) - GENERIC_PLACES


class Store:
    def __init__(self, path: Path):
        self.path = path
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.sites = data.get("sites", {})    # name -> {job_id: last day listed}
        self.keys = data.get("keys", {})      # company|title -> [site, day]
        self.health = data.get("health", {})  # name -> {"failures": n, "alerted": bool}
        self.last_run = data.get("last_run", {})  # only for sites with a minimum interval
        self.pending = data.get("pending", [])  # doubtful jobs waiting for the summary
        self.last_digest = data.get("last_digest", 0)
        self.today = date.today().isoformat()

    def is_new_site(self, site: str) -> bool:
        return site not in self.sites

    def seen(self, site: str, job_id: str) -> bool:
        ids = self.sites.get(site, {})
        if job_id in ids:
            if ids[job_id] < (date.today() - timedelta(days=REFRESH_DAYS)).isoformat():
                ids[job_id] = self.today
            return True
        return False

    def seen_elsewhere(self, site: str, key: str, location: str = "") -> bool:
        entry = self.keys.get(key)
        limit = (date.today() - timedelta(days=CROSS_SITE_DAYS)).isoformat()
        if not (key and entry and entry[0] != site and entry[1] >= limit):
            return False
        old, new = set(entry[2] if len(entry) > 2 else []), place_words(location)
        return not old or not new or bool(old & new)

    def too_soon(self, site: str, minutes: int) -> bool:
        return bool(minutes) and time.time() - self.last_run.get(site, 0) < minutes * 60

    def add(self, site: str, job_id: str, key: str = "", location: str = "") -> None:
        self.sites.setdefault(site, {})[job_id] = self.today
        if key:
            old = self.keys.get(key, [])
            places = set(old[2] if len(old) > 2 else []) | place_words(location)
            self.keys[key] = [site, self.today, sorted(places)]

    def save(self) -> None:
        limit = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
        data = {
            "sites": {s: {k: d for k, d in sorted(ids.items()) if d >= limit}
                      for s, ids in sorted(self.sites.items())},
            "keys": {k: v for k, v in sorted(self.keys.items()) if v[1] >= limit},
            "health": self.health,
            "last_run": self.last_run,
            "pending": self.pending,
            "last_digest": self.last_digest,
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        tmp.replace(self.path)
