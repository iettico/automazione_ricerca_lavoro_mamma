"""carriera.ch, the job portal of Italian-speaking Switzerland: HTML table, newest first."""
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from core.extract import read_workload
from core.models import Job

from .base import BaseScraper

NEXT = ("https://www.carriera.ch/cgi-bin/annunci_offerte_lavoro.cgi?job_page={}"
        "&job_category=ALL&sort_date=&sort_title=&sort_company=&sort_city=&city=")


def decode(content: bytes) -> str:
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


class Scraper(BaseScraper):
    def get_page(self, url):
        return decode(self.request(url).content)

    def fetch(self):
        jobs = {}
        for page in range(self.site.get("pages", 3)):
            url = NEXT.format(page) if page else self.url
            for job in self.parse(BeautifulSoup(self.get_page(url), "lxml")):
                jobs[job.id] = job
        return list(jobs.values())

    def parse(self, soup):
        oldest = (date.today() - timedelta(days=self.site.get("max_age_days", 60))).isoformat()
        jobs = []
        for link in soup.select("td a[href*='offerta.cgi?job_id=']"):
            cells = [" ".join(td.get_text(" ").split()) for td in link.find_parent("tr").find_all("td")]
            if len(cells) < 6 or cells[0] < oldest:
                continue
            # the title is more reliable: the column often says 100% for a part-time job
            percent = list(read_workload(cells[2]) or [int(n) for n in re.findall(r"\d+", cells[5])])
            jobs.append(Job(
                id=link["href"].split("job_id=")[1], url=link["href"], title=cells[2], company=cells[1],
                location=cells[3],
                workload=(min(percent), max(percent)) if percent and 0 < max(percent) <= 100 else None))
        return jobs
