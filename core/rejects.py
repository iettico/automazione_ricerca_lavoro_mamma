"""scartati.csv: what was filtered out and why, to tune the keywords."""
import csv
from datetime import datetime, timezone
from pathlib import Path

from .models import Job

HEADER = ["data_utc", "sito", "titolo", "azienda", "luogo", "motivo", "link"]
MAX_ROWS = 3000


class RejectLog:
    def __init__(self, path: Path):
        self.path, self.rows = path, []

    def add(self, job: Job, reason: str) -> None:
        values = [datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), job.source, job.title,
                  job.company, job.location, reason, job.url]
        # text coming from the web must not be run as a formula by a spreadsheet
        self.rows.append(["'" + v if v.startswith(("=", "+", "-", "@")) else v for v in values])

    def save(self) -> None:
        if not self.rows:
            return
        old = []
        if self.path.exists():
            with self.path.open(encoding="utf-8", newline="") as f:
                old = list(csv.reader(f))[1:]
        with self.path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows((old + self.rows)[-MAX_ROWS:])
        self.rows = []
