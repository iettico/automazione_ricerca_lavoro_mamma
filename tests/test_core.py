import json
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

from core.extract import apply_job_posting, complete_from_text, read_workload
from core.filters import description_rejection, doubts, listing_rejection, location_state
from core.models import Job
from core.notifier import format_job
from core.storage import cross_key, place_words
from core.terms import match_terms
from scrapers.jobcourier import Scraper as JobCourier
from scrapers.jobroom import Scraper as JobRoom

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text(encoding="utf-8"))


def job(title="Lavapiatti", **kw):
    return Job(id="1", title=title, url="https://example.com/1", **{"location": "Lugano", **kw})


class Keywords(unittest.TestCase):
    def test_wanted_titles(self):
        for title in ["Cameriera/e ai piani", "Addetto/a alle pulizie", "ADDETTI/E ALLE PULIZIE", "Aiuto-cuoco",
                      "Casseroliere/a", "Collaboratrice domestica", "Impiegata/o economia domestica",
                      "Ausiliaria di servizio (ristorante)", "Zimmermädchen (w/m)"]:
            j = job(title)
            self.assertEqual(listing_rejection(j, CONFIG), "", title)
            self.assertTrue(j.matched, title)

    def test_unwanted_titles(self):
        for title in ["Apprendista cameriera", "Responsabile pulizie", "Stage in cucina", "Sous Chef"]:
            self.assertIn("parola esclusa", listing_rejection(job(title), CONFIG), title)

    def test_other_jobs_do_not_match(self):
        for title in ["Impiegato amministrativo", "Falegname", "Cuoco/a"]:
            j = job(title)
            listing_rejection(j, CONFIG)
            self.assertEqual(j.matched, [], title)

    def test_whole_words(self):
        self.assertEqual(match_terms("dispensario", ["mensa"]), [])


class Place(unittest.TestCase):
    def test_canton_wins(self):
        self.assertEqual(location_state(job(canton="GR"), CONFIG), "out")
        self.assertEqual(location_state(job(canton="TI", location="Chissà"), CONFIG), "ok")

    def test_names(self):
        self.assertEqual(location_state(job(location="Locarno"), CONFIG), "ok")
        self.assertEqual(location_state(job(location="Grono"), CONFIG), "out")
        self.assertEqual(location_state(job(location="Altrove"), CONFIG), "unknown")

    def test_canton_does_not_identify_a_place(self):
        self.assertFalse(place_words("Lugano, Ticino") & place_words("Locarno, Ticino"))


class Workload(unittest.TestCase):
    def test_reading(self):
        self.assertEqual(read_workload("Cameriera 50-60%"), (50, 60))
        self.assertEqual(read_workload("Cameriera 80% - 100%"), (80, 100))
        self.assertEqual(read_workload("Pulizie", "Grado di occupazione: 40%"), (40, 40))
        self.assertIsNone(read_workload("Pulizie", "sconto del 10% al personale"))

    def test_minimum(self):
        self.assertIn("percentuale", listing_rejection(job(workload=(30, 60)), CONFIG))
        self.assertEqual(listing_rejection(job(workload=(40, 100)), CONFIG), "")
        self.assertEqual(listing_rejection(job(), CONFIG), "")


class PartTimeAndDuplicates(unittest.TestCase):
    def test_part_time_without_percentage_goes_to_summary(self):
        for j in (job("Operaia - contratto a tempo parziale"), job(part_time=True)):
            j.matched = ["operaia"]
            self.assertIn("tempo parziale, percentuale non indicata", doubts(j, CONFIG))

    def test_part_time_from_page_data(self):
        j = job()
        apply_job_posting(j, {"employmentType": "PART_TIME"})
        self.assertTrue(j.part_time)

    def test_company_spelling(self):
        self.assertEqual(cross_key("Randstad Svizzera SA", "Pulizie"), cross_key("Randstad", "Pulizie"))
        self.assertEqual(cross_key("Ente Ospedaliero Cantonale (EOC)", "Cuoco"), cross_key("EOC", "Cuoco"))


class Language(unittest.TestCase):
    def test_required(self):
        j = job(description="Requisiti: ottima conoscenza del tedesco.")
        self.assertEqual(description_rejection(j, CONFIG), "richiede tedesco")
        self.assertEqual(description_rejection(job(languages={"en": "PROFICIENT"}), CONFIG), "richiede inglese")

    def test_optional_or_alternative(self):
        j = job(description="La conoscenza del tedesco è un vantaggio.")
        self.assertEqual(description_rejection(j, CONFIG), "")
        j = job(description="Richiesta conoscenza di italiano o tedesco.")
        j.matched = ["lavapiatti"]
        self.assertEqual(description_rejection(j, CONFIG), "")
        self.assertIn("tedesco citato", doubts(j, CONFIG))

    def test_spanish_and_italian_are_fine(self):
        j = job(languages={"it": "PROFICIENT", "es": "INTERMEDIATE"})
        self.assertEqual(description_rejection(j, CONFIG), "")


class Message(unittest.TestCase):
    def test_contract_and_salary(self):
        j = job(description="Contratto a tempo indeterminato tramite agenzia. Salario CHF 3'800 al mese")
        complete_from_text(j)
        self.assertEqual(j.contract, "Tempo indeterminato, Agenzia / temporaneo")
        self.assertEqual(j.salary, "CHF 3'800")
        text = format_job(j)
        self.assertIn("Contratto", text)
        self.assertNotIn("Remoto", text)


class Sources(unittest.TestCase):
    def test_jobroom(self):
        items = [{"jobAdvertisement": {"id": "a", "jobContent": {
            "jobDescriptions": [{"languageIsoCode": "it", "title": "Lavapiatti", "description": "x"}],
            "location": {"city": "Lugano", "cantonCode": "TI"},
            "employment": {"permanent": True, "workloadPercentageMin": "80", "workloadPercentageMax": "100"}}}}]
        j = JobRoom({"url": "https://www.job-room.ch/"}, None).parse_items(items)[0]
        self.assertEqual((j.canton, j.workload, j.contract), ("TI", (80, 100), "Tempo indeterminato"))

    def test_jobcourier_keeps_only_ticino(self):
        page = ('<a href="/offerta/1">Pulizie<span>Ditta, Svizzera, Ticino, Lugano</span></a>'
                '<a href="/offerta/2">Pulizie<span>Ditta, Svizzera, Berna, Berna</span></a>')
        jobs = JobCourier({"url": "https://www.jobcourier.ch/offerte"}, None).parse(BeautifulSoup(page, "lxml"))
        self.assertEqual([(j.id, j.location) for j in jobs], [("1", "Lugano")])


if __name__ == "__main__":
    unittest.main()
