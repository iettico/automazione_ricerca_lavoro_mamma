"""tuttojob.ch, the Ticino portal of tio.ch: one search per word."""
from urllib.parse import quote

from bs4 import BeautifulSoup

from core.models import Job

from .base import BaseScraper


class Scraper(BaseScraper):
    def fetch(self):
        jobs = {}
        for term in self.site["terms"]:
            soup = BeautifulSoup(self.get_page(f"{self.url}search/?searchText={quote(term)}"), "lxml")
            for job in self.parse(soup):
                jobs[job.id] = job
        return list(jobs.values())

    def parse(self, soup):
        jobs = []
        for card in soup.select("a.tj-search-result-card[href^='/job/']"):
            url = self.link(card["href"])
            marker = card.select_one(".tj-search-job-meta .fa-map-marker")
            jobs.append(Job(id=url.split("/job/")[1].split("/")[0], url=url,
                            title=self.text(card, ".tj-search-job-title"),
                            location=" ".join(marker.parent.get_text(" ").split()) if marker else ""))
        return jobs
