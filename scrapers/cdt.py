"""lavoro.cdt.ch, the job pages of Corriere del Ticino."""
from bs4 import BeautifulSoup

from core.models import Job

from .textpage import TextPageScraper


class Scraper(TextPageScraper):
    def fetch(self):
        jobs = {}
        for page in range(1, self.site.get("pages", 2) + 1):
            url = f"{self.url}?page={page}" if page > 1 else self.url
            for job in self.parse(BeautifulSoup(self.get_page(url), "lxml")):
                jobs[job.id] = job
        return list(jobs.values())

    def parse(self, soup):
        jobs = []
        for link in soup.select('.announce a[href*="/announces/"]'):
            url = self.link(link["href"])
            jobs.append(Job(id=url.split("/announces/")[1].split("/")[0], url=url,
                            title=self.text(link, ".title"),
                            location=self.text(link, ".region") or "Ticino"))
        return jobs
