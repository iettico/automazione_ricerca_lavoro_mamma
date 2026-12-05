"""Telegram notifications (MarkdownV2)."""
import os
import re
import time

import httpx

from .models import Job


def esc(text: str) -> str:
    return re.sub(r"([_*\[\]()~`>#+\-=|{}.!\\])", r"\\\1", str(text))


def format_workload(workload) -> str:
    if not workload:
        return "non specificata"
    low, high = workload
    return f"{high}%" if low == high else f"{low}-{high}%"


def format_job(job: Job) -> str:
    url = job.url.replace("\\", "\\\\").replace(")", "\\)")
    return "\n".join([
        f"🧹 *{esc(job.title[:200])}*",
        f"🏢 {esc(job.company or 'Azienda non indicata')}",
        "",
        f"📍 *Luogo:* {esc(job.location[:200] or 'non specificato')}",
        f"📄 *Contratto:* {esc(job.contract or 'non specificato')}",
        f"⏱ *Percentuale:* {esc(format_workload(job.workload))}",
        f"💰 *Stipendio:* {esc(job.salary[:200] or 'non indicato')}",
        f"🌐 *Sito:* {esc(job.source)}",
        "",
        f"[➡️ Apri l'annuncio]({url})",
    ])


def format_digests(items: list[dict], size=10) -> list[tuple[str, int]]:
    """Messages for the hourly summary, each with the number of jobs it holds."""
    messages = []
    for start in range(0, len(items), size):
        chunk = items[start:start + size]
        rows = [f"⚠️ *{esc(f'Da controllare: {len(items)} annunci')}*"]
        for item in chunk:
            url = item["url"].replace("\\", "\\\\").replace(")", "\\)")
            rows.append(f"\n• [{esc(item['title'][:100])}]({url})\n"
                        f"{esc(item['company'][:60] or 'Azienda non indicata')} · "
                        f"{esc(item['location'][:60] or 'luogo non specificato')}\n"
                        f"_{esc(item['why'][:120])}_")
        messages.append(("\n".join(rows), len(chunk)))
    return messages


class Telegram:
    def __init__(self, dry_run=False):
        self.dry_run = dry_run
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        if not dry_run and not (self.token and self.chat_id):
            raise SystemExit("Mancano TELEGRAM_BOT_TOKEN e/o TELEGRAM_CHAT_ID (oppure usa --dry-run).")

    def send(self, text: str, markdown=True) -> bool:
        if self.dry_run:
            print("-" * 60 + "\n" + text)
            return True
        payload = {"chat_id": self.chat_id, "text": text}
        if markdown:
            payload["parse_mode"] = "MarkdownV2"
        for _ in range(4):
            try:
                r = httpx.post(f"https://api.telegram.org/bot{self.token}/sendMessage", json=payload, timeout=30)
                body = r.json()
            except (httpx.HTTPError, ValueError) as e:
                # never print the exception message: it can contain the URL with the token
                print(f"  Telegram non raggiungibile ({type(e).__name__})")
                time.sleep(5)
                continue
            if body.get("ok"):
                time.sleep(1.1)
                return True
            if r.status_code == 429:
                time.sleep(body.get("parameters", {}).get("retry_after", 5) + 1)
            elif r.status_code == 400 and "parse_mode" in payload:
                payload.pop("parse_mode")  # fall back to plain text
            else:
                print(f"  Telegram ha rifiutato il messaggio: {r.status_code} {body.get('description')}")
                return False
        return False
