"""EOC (Ticino public hospitals): the list on its Umantis recruiting site."""
import re

from core.models import Job

from .textpage import TextPageScraper


class Scraper(TextPageScraper):
    def parse(self, soup):
        jobs = []
        for link in soup.select('a.HSTableLinkSubTitle[href*="/Vacancies/"]'):
            cell = link.find_parent("div", class_="tableaslist_cell")
            text = " ".join(cell.get_text(" ").split())
            place = cell.select_one("span.tableaslist_text")
            jobs.append(Job(
                id=re.search(r"/Vacancies/(\d+)", link["href"]).group(1), url=self.link(link["href"]),
                title=" ".join(link.get_text(" ").split()), company="EOC",
                location=" ".join(place.get_text(" ").split()) if place else "Ticino", canton="TI",
                contract="Tempo indeterminato" if "a tempo indeterminato" in text else ""))
        return jobs
