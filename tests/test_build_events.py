import csv
import gzip
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "scripts"))
import bodacc as MODULE


class EventPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = json.loads((ROOT / "data/pilot/source_probe.json").read_text(encoding="utf-8"))
        cls.rows = MODULE.build_events_build_events(source)

    def test_target_is_an_opening_not_a_conversion_or_deposit(self):
        first = [row for row in self.rows if row["is_first_observed_target"]]
        self.assertEqual({row["siren"] for row in first},
                         {"518986815", "809764327", "815188677", "902610567"})
        self.assertFalse(any(row["siren"] == "907794499" and row["is_first_observed_target"]
                             for row in self.rows))
        self.assertTrue(all(row["first_status"] == "first_observed_history_unverified"
                            for row in first))

    def test_rectification_supersedes_original_announcement(self):
        ids = {row["announcement_id"] for row in self.rows}
        self.assertNotIn("A200902211425", ids)
        corrected = next(row for row in self.rows if row["announcement_id"] == "A200902492046")
        self.assertEqual(corrected["rectifies_announcement_id"], "A200902211425")
        self.assertEqual(corrected["judgment_date"], "2009-05-09")
        self.assertEqual(corrected["original_publication_date"], "2009-11-17")

    def test_all_pilot_judgment_dates_are_parsed_and_anomaly_is_flagged(self):
        self.assertTrue(all(row["judgment_date"] for row in self.rows))
        self.assertEqual(MODULE.build_events_parse_judgment_date("32 janvier 2009"), "")
        anomaly = next(row for row in self.rows if row["announcement_id"] == "A201002151802")
        self.assertIn("judgment_after_publication", anomaly["review_reason"])

    def test_sector_export_keeps_only_target_opening_notices(self):
        notices = [
            ("123456789", "opening_redressement", "Jugement d'ouverture", "redressement judiciaire"),
            ("123456789", "deposit", "Avis de dépôt", "dépôt de l'état des créances"),
            ("987654321", "conversion", "Jugement de conversion", "conversion en liquidation judiciaire"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notices.csv.gz"
            with gzip.open(path, "wt", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=MODULE.extract_bodacc_collective_FIELDS)
                writer.writeheader()
                for index, (siren, kind, family, nature) in enumerate(notices):
                    writer.writerow({
                        "siren": siren, "announcement_id": f"notice-{index}",
                        "publication_date": "2024-06-08", "judgment_date": "2024-06-01",
                        "event_type": kind, "judgment_family": family,
                        "judgment_nature": nature, "type_personne": "pm",
                    })
            rows, companies = MODULE.filter_sector_bodacc_build({"123456789", "987654321"}, path)
        self.assertEqual(companies, 1)
        self.assertEqual([(row["siren"], row["event_type"]) for row in rows],
                         [("123456789", "opening_redressement")])


if __name__ == "__main__":
    unittest.main()
