"""job-room.ch, the Swiss public employment service: JSON search used by its own website."""
from core.extract import MAX_DESCRIPTION, clean_text
from core.models import Job

from .base import BaseScraper

API = "https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search"
PAGE_SIZE = 100


class Scraper(BaseScraper):
    has_detail = False  # the search already returns the whole ad

    def fetch(self):
        body = {"permanent": None, "workloadPercentageMin": self.site.get("workload_min", 80),
                "workloadPercentageMax": 100, "onlineSince": self.site.get("online_days", 60),
                "displayRestricted": False, "professionCodes": [], "keywords": [], "communalCodes": [],
                "cantonCodes": ["TI"]}
        jobs = []
        for page in range(self.site.get("max_pages", 12)):
            items = self.http.post_json(f"{API}?page={page}&size={PAGE_SIZE}&sort=date_desc", body, self.delay)
            jobs += self.parse_items(items)
            if len(items) < PAGE_SIZE:
                break
        return jobs

    def parse_items(self, items: list[dict]) -> list[Job]:
        jobs = []
        for item in items:
            ad = item.get("jobAdvertisement") or {}
            content = ad.get("jobContent") or {}
            texts = content.get("jobDescriptions") or [{}]
            text = next((t for t in texts if t.get("languageIsoCode") == "it"), texts[0])
            place = content.get("location") or {}
            employment = content.get("employment") or {}
            if not ad.get("id"):
                continue
            jobs.append(Job(
                id=ad["id"], url=f"https://www.job-room.ch/job-search/{ad['id']}",
                title=clean_text(text.get("title", "")),
                company=(content.get("company") or {}).get("name") or "",
                location=place.get("city") or "", canton=place.get("cantonCode") or "",
                workload=_percent(employment.get("workloadPercentageMin"),
                                  employment.get("workloadPercentageMax")),
                contract={True: "Tempo indeterminato", False: "Tempo determinato"}.get(
                    employment.get("permanent"), ""),
                languages={s["languageIsoCode"]: s.get("spokenLevel") or ""
                           for s in content.get("languageSkills") or [] if s.get("languageIsoCode")},
                description=clean_text(text.get("description", ""))[:MAX_DESCRIPTION]))
        return jobs


def _percent(low, high):
    try:
        return int(low or high), int(high or low)
    except (TypeError, ValueError):
        return None
