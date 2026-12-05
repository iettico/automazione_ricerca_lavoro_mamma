"""jobs.ch: one search per word, results embedded in the page as JSON (window.__INIT__)."""
import json
import re
from urllib.parse import quote

from core.extract import apply_job_posting, find_job_posting
from core.models import Job

from .base import BaseScraper


# jobs.ch machine-translates each ad into the language of the page: ask for the original one
DETAIL = {"fr": "https://www.jobs.ch/fr/offres-emplois/detail/{}/",
          "en": "https://www.jobs.ch/en/vacancies/detail/{}/"}


class Scraper(BaseScraper):
    def enrich(self, job):
        page = self.get_page(job.url)
        original = re.search(r'"originalLanguage"\s*:\s*"(\w\w)"', page)
        if original and original.group(1) in DETAIL:  # Italian ads are filed under "fr"
            job.url = DETAIL[original.group(1)].format(job.id)
            page = self.get_page(job.url)
        data = find_job_posting(page)
        if data:
            apply_job_posting(job, data)

    def fetch(self):
        jobs = {}
        for term in self.site["terms"]:
            page = self.get_page(f"{self.url}?term={quote(term)}&location=Ticino")
            for job in self.parse_page(page):
                jobs[job.id] = job
        return list(jobs.values())

    def parse_page(self, page: str) -> list[Job]:
        start = page.find("__INIT__")
        if start < 0:
            raise RuntimeError("dati non trovati: la pagina è cambiata")
        raw = re.sub(r"(?<=[:\[,])undefined(?=[,\]}])", "null", page[page.find("{", start):])
        data = json.JSONDecoder().raw_decode(raw)[0]
        jobs = []
        for item in data["vacancy"]["results"]["main"]["results"]:
            places = item.get("locations") or [{}]
            place = next((p for p in places if p.get("cantonCode") == "TI"), places[0])
            grades = item.get("employmentGrades") or []
            jobs.append(Job(
                id=item["id"], title=item.get("title", ""),
                url=f"https://www.jobs.ch/de/stellenangebote/detail/{item['id']}/",
                company=(item.get("company") or {}).get("name") or "",
                location=place.get("city") or item.get("place") or "",
                canton=place.get("cantonCode") or "",
                workload=(min(grades), max(grades)) if grades else None))
        return jobs
