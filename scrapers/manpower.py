"""Manpower: the pages listing the openings of one city."""
from bs4 import BeautifulSoup

from core.models import Job

from .base import BaseScraper

CONTRACTS = {"temporaneo": "Agenzia / temporaneo", "fisso": "Tempo indeterminato"}


class Scraper(BaseScraper):
    def fetch(self):
        jobs = {}
        for city in self.site["cities"]:
            for job in self.parse(BeautifulSoup(self.get_page(self.url + city), "lxml")):
                jobs[job.id] = job
        return list(jobs.values())

    def parse(self, soup):
        jobs = []
        for card in soup.select(".card-body"):
            link = card.select_one(".job-position a[href]")
            if not link:
                continue
            url = self.link(link["href"])
            kind = self.text(card, ".job-details .type")
            jobs.append(Job(id=url.rstrip("/").rsplit("/", 1)[1], url=url,
                            title=" ".join(link.get_text(" ").split()), company="Manpower",
                            location=self.text(card, ".job-details .location"),
                            contract=CONTRACTS.get(kind.lower(), kind)))
        return jobs
