"""concorsi.ti.ch: Atom feed of the public competitions of the Canton."""
from xml.etree import ElementTree

from core.extract import clean_text
from core.models import Job

from .textpage import TextPageScraper

ATOM = "{http://www.w3.org/2005/Atom}"


class Scraper(TextPageScraper):
    def fetch(self):
        return self.parse_feed(self.get_page(self.site["feed"]))

    def parse_feed(self, xml: str) -> list[Job]:
        jobs = []
        for entry in ElementTree.fromstring(xml.strip().encode()).iter(f"{ATOM}entry"):
            url = entry.findtext(f"{ATOM}id", "").strip()
            jobs.append(Job(id=url.split("yid=")[-1], url=url,
                            title=" ".join(entry.findtext(f"{ATOM}title", "").split()),
                            company="Amministrazione cantonale", canton="TI", location="Ticino",
                            description=clean_text(entry.findtext(f"{ATOM}summary", ""))))
        return jobs
