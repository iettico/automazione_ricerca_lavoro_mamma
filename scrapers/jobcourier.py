"""jobcourier.ch: one long list of all countries, the Ticino ads are picked by their place."""
from core.models import Job

from .base import BaseScraper


class Scraper(BaseScraper):
    def parse(self, soup):
        jobs = []
        for link in soup.select('a[href^="/offerta/"]'):
            parts = list(link.stripped_strings)
            if len(parts) < 2 or ", Svizzera, Ticino" not in parts[-1]:
                continue
            company, place = parts[-1].split(", Svizzera, Ticino", 1)
            jobs.append(Job(id=link["href"].rsplit("/", 1)[1], url=self.link(link["href"]),
                            title=parts[0], company=company, canton="TI",
                            location=place.strip(" ,") or "Ticino"))
        return jobs
