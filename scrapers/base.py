"""Base class: each site module implements parse(); override fetch() for APIs."""
from urllib.parse import urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from core.extract import apply_job_posting, find_job_posting
from core.http import Http
from core.models import Job


class BaseScraper:
    has_detail = True  # detail page worth reading for each candidate job

    def __init__(self, site: dict, http: Http):
        self.site, self.http = site, http
        self.url = site["url"]
        self.delay = site.get("delay_seconds")
        self.timeout = site.get("timeout")

    def get_page(self, url: str) -> str:
        return self.request(url).text

    def get_json(self, url: str):
        return self.request(url).json()

    def request(self, url: str):
        return self.http.get(url, self.delay, self.timeout, self.site.get("attempts", 3))

    def fetch(self) -> list[Job]:
        return self.parse(BeautifulSoup(self.get_page(self.url), "lxml"))

    def parse(self, soup: BeautifulSoup) -> list[Job]:
        raise NotImplementedError

    def enrich(self, job: Job) -> None:
        data = find_job_posting(self.get_page(job.url))
        if data:
            apply_job_posting(job, data)

    def link(self, href: str) -> str:
        """Absolute URL without tracking parameters."""
        parts = urlsplit(urljoin(self.url, href))
        return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))

    @staticmethod
    def text(node, selector: str) -> str:
        found = node.select_one(selector)
        return " ".join(found.get_text(" ").split()) if found else ""
