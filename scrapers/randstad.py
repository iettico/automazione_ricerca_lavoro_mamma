"""Randstad: the list of openings in Ticino."""
from bs4 import BeautifulSoup

from core.models import Job

from .base import BaseScraper

CONTRACTS = {"collocamento fisso": "Tempo indeterminato", "temporaneo": "Agenzia / temporaneo"}


class Scraper(BaseScraper):
    def fetch(self):
        jobs = {}
        for page in range(1, self.site.get("pages", 3) + 1):
            url = f"{self.url}page-{page}/" if page > 1 else self.url
            found = self.parse(BeautifulSoup(self.get_page(url), "lxml"))
            for job in found:
                jobs[job.id] = job
            if len(found) < 30:
                break
        return list(jobs.values())

    def parse(self, soup):
        jobs = []
        for title in soup.select('[data-locator-id="joblisting_jobcard_title"]'):
            link = title.find_parent("a", href=True)
            card = title.find_parent(lambda t: t.select_one('[data-locator-id="joblisting_jobcard_location"]'))
            if not (link and card):
                continue
            url = self.link(link["href"])
            kind = self.text(card, '[data-locator-id="joblisting_jobcard_jobtype"]')
            jobs.append(Job(id=url.rstrip("/").rsplit("_", 1)[1], url=url,
                            title=" ".join(title.get_text(" ").split()), company="Randstad",
                            location=self.text(card, '[data-locator-id="joblisting_jobcard_location"]').split(",")[0],
                            canton="TI", contract=CONTRACTS.get(kind.lower(), kind)))
        return jobs
