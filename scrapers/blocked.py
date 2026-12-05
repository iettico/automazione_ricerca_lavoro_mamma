"""Sites that currently cannot be monitored (see "note" in config.json).

If one of them opens up again (or offers a feed/API), write a dedicated module,
register it in scrapers/__init__.py and change "parser" in config.json.
"""
from core.http import BlockedError

from .base import BaseScraper


class Scraper(BaseScraper):
    def fetch(self):
        raise BlockedError(self.site.get("note", "sito non monitorabile"))
