"""Polite HTTP client: realistic User-Agent, random delay, a few retries."""
import random
import time

import httpx

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-CH,it;q=0.9,en;q=0.5",
}
CHALLENGE_MARKERS = ("<title>Just a moment...</title>", "Enable JavaScript and cookies to continue")


class BlockedError(RuntimeError):
    """The site refuses automated clients. We report it and do not work around it."""


def check_blocked(status: int, body: str, url: str) -> None:
    if status in (401, 403) or any(m in body[:6000] for m in CHALLENGE_MARKERS):
        raise BlockedError(f"accesso automatico rifiutato (HTTP {status}) per {url}")


class Http:
    def __init__(self, delay=(2, 5)):
        self.delay = delay
        self._first = True
        self.client = httpx.Client(headers=HEADERS, follow_redirects=True, timeout=40)

    def pause(self, delay=None):
        if not self._first:
            time.sleep(random.uniform(*(delay or self.delay)))
        self._first = False

    def get(self, url: str, delay=None, timeout=None, attempts=3) -> httpx.Response:
        for attempt in range(attempts):
            self.pause(delay)
            try:
                r = self.client.get(url, timeout=timeout or 40)
            except httpx.TransportError:
                if attempt == attempts - 1:
                    raise
                continue
            check_blocked(r.status_code, r.text, url)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(10 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"impossibile scaricare {url}")

    def post_json(self, url: str, body: dict, delay=None, attempts=3):
        for attempt in range(attempts):
            self.pause(delay)
            try:
                r = self.client.post(url, json=body, headers={"Accept": "application/json"})
            except httpx.TransportError:
                if attempt == attempts - 1:
                    raise
                continue
            check_blocked(r.status_code, r.text, url)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(10 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"impossibile scaricare {url}")
