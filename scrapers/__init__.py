"""Registry: the "parser" value in config.json is the module name."""
from importlib import import_module

PARSERS = ("blocked", "jobroom", "jobsch", "tuttojob", "carriera",
           "jobcourier", "concorsi", "cdt", "manpower", "randstad", "eoc")


def create(site: dict, http):
    name = site["parser"]
    if name not in PARSERS:
        raise ValueError(f"parser sconosciuto: {name}")
    return import_module(f"scrapers.{name}").Scraper(site, http)
