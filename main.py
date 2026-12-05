"""Job Watcher Ticino: check the job sites and notify new matching ads on Telegram."""
import argparse
import json
import sys
import time
from pathlib import Path

import scrapers
from core import ai_filter
from core.extract import complete_from_text
from core.filters import description_rejection, doubts, listing_rejection
from core.http import Http
from core.models import Job
from core.notifier import Telegram, format_digests, format_job
from core.rejects import RejectLog
from core.storage import Store, cross_key
from core.terms import match_terms

ROOT = Path(__file__).resolve().parent


def process_site(site, config, http, store, telegram, budget, seed_allowed, save, log):
    """Returns (jobs found, notifications sent)."""
    name = site["name"]
    scraper = scrapers.create(site, http)
    jobs = list({j.id: j for j in scraper.fetch() if j.id and j.title}.values())
    if not jobs and not site.get("allow_empty"):
        raise RuntimeError("0 annunci letti: la pagina è probabilmente cambiata")

    # First visit to a site: remember what is already there, notify nothing.
    notify_existing = config.get("notify_existing_on_first_run")
    if store.is_new_site(name) and seed_allowed and not notify_existing:
        store.sites[name] = {}  # remembered even when the board is empty today
        for job in jobs:
            store.add(name, job.id, cross_key(job.company, job.title), job.location)
        print(f"  prima lettura: {len(jobs)} annunci memorizzati, nessuna notifica")
        return len(jobs), 0

    new = [j for j in jobs if not store.seen(name, j.id)]
    store.sites.setdefault(name, {})
    candidates = []
    for job in new:
        job.source = name
        job.location = job.location or scraper.site.get("default_location", "")
        reason = listing_rejection(job, config)
        if not reason and store.seen_elsewhere(name, cross_key(job.company, job.title), job.location):
            reason = "già visto su un altro sito"
        if reason:
            log.add(job, reason)
            store.add(name, job.id)
        else:
            candidates.append(job)
    candidates.sort(key=lambda j: not j.matched)  # title matches use the limits first

    sent = fetched = queued = 0
    handled = set()  # the same ad is sometimes posted twice
    for job in candidates:
        key = cross_key(job.company, job.title)
        repost = (key, job.location.lower())
        if key and repost in handled:
            log.add(job, "ripubblicazione")
            store.add(name, job.id)
            continue
        # Over the limits: leave unseen, it will be handled at the next run.
        if (job.matched and sent >= budget) or (scraper.has_detail and fetched >= config["max_detail_fetches_per_site"]):
            continue
        if scraper.has_detail:
            fetched += 1
            try:
                scraper.enrich(job)
            except Exception as e:  # noqa: BLE001
                print(f"  dettaglio non disponibile per {job.url}: {type(e).__name__}")
                if not job.matched:
                    continue  # cannot judge it yet: retry later
        complete_from_text(job)
        key = cross_key(job.company, job.title)
        repost = (key, job.location.lower())
        if key and repost in handled:
            log.add(job, "ripubblicazione")
            store.add(name, job.id)
            continue

        reason = description_rejection(job, config)
        if not reason and store.seen_elsewhere(name, key, job.location):
            reason = "già visto su un altro sito"
        if not reason and not job.matched and not match_terms(job.description, config.get("description_keywords", [])):
            reason = "nessuna keyword"
        why = [] if reason else doubts(job, config)
        if not reason and config.get("use_ai_filter"):
            ok, ai_reason = ai_filter.check(job, config)
            reason = "" if ok else f"filtro AI: {ai_reason}"
        if reason:
            print(f"  scartato: {job.title} ({reason})")
            log.add(job, reason)
            store.add(name, job.id)
            continue
        if why:
            store.pending.append({"title": job.title, "company": job.company, "location": job.location,
                                  "url": job.url, "why": f"{', '.join(why)} ({', '.join(job.matched)}) - {name}"})
            queued += 1
        elif sent < budget and telegram.send(format_job(job)):
            sent += 1
        else:
            continue
        handled.add(repost)
        store.add(name, job.id, key, job.location)
        if save and not why:
            store.save()
    print(f"  {len(jobs)} letti, {len(new)} nuovi, {sent} notificati, {queued} da controllare")
    return len(jobs), sent


def send_digest(config, store, telegram) -> None:
    """At most once an hour, and only if there is something."""
    if not store.pending or time.time() - store.last_digest < config.get("digest_interval_minutes", 55) * 60:
        return
    for text, count in format_digests(store.pending):
        if not telegram.send(text):
            break  # the rest stays queued
        del store.pending[:count]
        store.last_digest = int(time.time())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=ROOT / "config.json", type=Path)
    ap.add_argument("--state", type=Path, help="file di stato (default: seen_jobs.json)")
    ap.add_argument("--dry-run", action="store_true", help="stampa invece di inviare")
    ap.add_argument("--no-seed", action="store_true", help="solo con --dry-run: considera tutto nuovo")
    ap.add_argument("--only", help="esegue solo il sito con questo nome")
    ap.add_argument("--test-telegram", action="store_true", help="invia un messaggio di prova ed esce")
    args = ap.parse_args()
    if args.no_seed and not args.dry_run:
        ap.error("--no-seed richiede --dry-run")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    config = json.loads(args.config.read_text(encoding="utf-8"))
    telegram = Telegram(args.dry_run)
    if args.test_telegram:
        # same format as a real alert, with characters that need escaping
        sample = Job(id="test", title="PROVA - Cameriera/e ai piani (80-100%)",
                     url="https://example.com/job_(test)", company="Hotel_di*Prova [SA]",
                     source="Test Job Watcher", location="Lugano", workload=(80, 100),
                     contract="Tempo indeterminato", salary="CHF 3'800 al mese")
        return 0 if telegram.send(format_job(sample)) else 1

    store = Store(args.state or ROOT / "seen_jobs.json")
    save = not args.dry_run or args.state is not None  # a plain dry run changes nothing
    first_run = not store.sites
    log = RejectLog(store.path.with_name("scartati.csv"))
    http = Http(config["delay_seconds"])
    budget = config["max_notifications_per_run"]
    ok_sites, failed = {}, []

    for site in config["sites"]:
        name = site["name"]
        if not site.get("enabled", True) or (args.only and args.only != name):
            continue
        print(f"[{name}]", flush=True)
        interval = site.get("min_interval_minutes", 0)
        if store.too_soon(name, interval):
            print(f"  saltato: controllato meno di {interval} minuti fa")
            ok_sites.setdefault(name, 0)
            continue
        if interval:
            store.last_run[name] = int(time.time())  # failed attempts count too
        try:
            found, sent = process_site(site, config, http, store, telegram, budget, not args.no_seed, save, log)
            budget -= sent
            ok_sites[name] = found
            store.health.pop(name, None)
        except Exception as e:  # noqa: BLE001 - one broken site must not stop the others
            failed.append(name)
            print(f"  ERRORE: {type(e).__name__}: {e}")
            health = store.health.get(name, {"failures": 0, "alerted": False})
            limit = config["health_alert_after_failures"]
            health["failures"] = min(health["failures"] + 1, limit)
            if health["failures"] >= limit and not health["alerted"]:
                health["alerted"] = telegram.send(
                    f"⚠️ Job Watcher: {name} fallisce da {limit} controlli di fila.\n"
                    f"Ultimo errore: {type(e).__name__}", markdown=False)
            store.health[name] = health
        if save:
            store.save()
            log.save()

    send_digest(config, store, telegram)
    if save:
        store.save()

    if (first_run and ok_sites and not args.no_seed
            and not config.get("notify_existing_on_first_run")):
        summary = "\n".join(f"• {n}: {c} annunci" for n, c in ok_sites.items())
        errors = f"\nNon letti: {', '.join(failed)}" if failed else ""
        telegram.send(f"✅ Job Watcher attivo.\n{summary}{errors}\n"
                      "Da ora riceverai solo gli annunci nuovi.", markdown=False)

    # A red run on GitHub only when nothing at all could be read.
    return 1 if failed and not ok_sites else 0


if __name__ == "__main__":
    sys.exit(main())
