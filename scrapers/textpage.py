"""Base for sites without structured data: read the visible text of the ad page."""
from bs4 import BeautifulSoup

from core.extract import MAX_DESCRIPTION, apply_job_posting, find_job_posting

from .base import BaseScraper


class TextPageScraper(BaseScraper):
    content = "main, article, body"  # first match holds the ad

    def enrich(self, job):
        page = self.get_page(job.url)
        data = find_job_posting(page)
        if data:
            apply_job_posting(job, data)
            return
        soup = BeautifulSoup(page, "lxml")
        for tag in soup(["script", "style", "nav", "header", "footer", "form"]):
            tag.decompose()
        for selector in self.content.split(", "):
            node = soup.select_one(selector)
            if node:
                job.description = " ".join(node.get_text(" ").split())[:MAX_DESCRIPTION]
                return
