import csv
import gzip
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from observations import build_unified_observations_build as build, build_unified_observations_bodacc_at as bodacc_at, build_unified_observations_sirene_at as sirene_at
from observations import select_latest_accounts_FIELDS as LATEST_FIELDS


class UnifiedObservationsTests(unittest.TestCase):
    def test_sirene_overlap_is_signaled_without_choosing_an_arbitrary_period(self):
        periods = [
            {"period_start": "2020-01-01", "period_end": "2024-12-31", "activity_code": "43.21A"},
            {"period_start": "2023-01-01", "period_end": "", "activity_code": "43.22B"},
        ]
        row = sirene_at(periods, "2024-01-01", "43.21A")
        self.assertEqual(row["sirene_join_status"], "overlapping_periods")
        self.assertEqual(row["sirene_activity_code"], "")

    def test_bodacc_opening_ignores_other_notices(self):
        events = [
            {"event_type": "opening_redressement", "judgment_date": "2024-06-01",
             "publication_date": "2024-06-08", "announcement_id": "a1"},
            {"event_type": "closure", "judgment_date": "2024-12-01",
             "publication_date": "2024-12-07", "announcement_id": "a2"},
            {"event_type": "opening_liquidation", "judgment_date": "2025-01-01",
             "publication_date": "2025-01-10", "announcement_id": "a3"},
        ]
        row = bodacc_at(events, "2024-01-01")
        self.assertEqual(row["bodacc_opening_12m_observed"], 1)
        self.assertEqual(row["bodacc_first_opening_announcement_id"], "a1")
        self.assertNotIn("bodacc_closure_12m_observed", row)

    def test_unified_table_keeps_one_row_when_sirene_periods_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            latest = root / "latest.csv.gz"
            periods = root / "periods.csv.gz"
            events = root / "events.csv.gz"
            output = root / "unified.csv.gz"
            with gzip.open(latest, "wt", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=LATEST_FIELDS)
                writer.writeheader()
                writer.writerow({"siren": "123456789", "forecast_date": "2024-01-01", "activity_code": "43.21A"})
            with gzip.open(periods, "wt", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=(
                    "siren", "period_start", "period_end", "administrative_status",
                    "legal_category", "activity_code", "activity_nomenclature",
                ))
                writer.writeheader()
                writer.writerows([
                    {"siren": "123456789", "period_start": "2020-01-01", "period_end": "2024-12-31"},
                    {"siren": "123456789", "period_start": "2023-01-01", "period_end": ""},
                ])
            with gzip.open(events, "wt", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=(
                    "siren", "event_type", "judgment_date", "publication_date", "announcement_id",
                ))
                writer.writeheader()
            result = build([latest], periods, events, output)
            with gzip.open(output, "rt") as file:
                rows = list(csv.DictReader(file))
        self.assertEqual(result["counts"]["observations"], 1)
        self.assertEqual(rows[0]["sirene_join_status"], "overlapping_periods")


if __name__ == "__main__":
    unittest.main()
