import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from observations import select_latest_accounts_select_from_accounts as select_from_accounts


class LatestAccountTests(unittest.TestCase):
    def test_uses_latest_filing_before_forecast_and_flags_same_day(self):
        rows = [
            {"siren": "123456789", "account_id": "old", "filing_date": "2023-06-01",
             "closing_date": "2022-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
            {"siren": "123456789", "account_id": "new-a", "filing_date": "2024-06-01",
             "closing_date": "2023-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
            {"siren": "123456789", "account_id": "new-b", "filing_date": "2024-06-01",
             "closing_date": "2023-12-31", "balance_type": "S", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
            {"siren": "123456789", "account_id": "future", "filing_date": "2025-01-01",
             "closing_date": "2024-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
        ]
        selected, stats = select_from_accounts(rows, iter(rows), "2024-12-31", "43")
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["account_id"], "new-b")
        self.assertEqual(selected[0]["same_filing_date_count"], 2)
        self.assertEqual(stats["excluded_account_rows"]["not_yet_filed"], 1)
        self.assertEqual(stats["sirens_with_same_filing_date"], 1)

    def test_excludes_company_that_left_sector_by_latest_deposit(self):
        rows = [
            {"siren": "123456789", "account_id": "old", "filing_date": "2023-06-01",
             "closing_date": "2022-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
            {"siren": "123456789", "account_id": "new", "filing_date": "2024-06-01",
             "closing_date": "2023-12-31", "balance_type": "C", "activity_code": "47.91B",
             "confidentiality": "Public", "document_status": "public_values"},
        ]
        selected, stats = select_from_accounts(rows, rows, "2024-12-31", "43")
        self.assertEqual(selected, [])
        self.assertEqual(stats["excluded_account_rows"]["outside_sector_at_forecast"], 1)

    def test_latest_public_deposit_without_values_does_not_fall_back(self):
        accounts = [
            {"siren": "123456789", "account_id": "old", "filing_date": "2023-06-01",
             "closing_date": "2022-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "public_values"},
            {"siren": "123456789", "account_id": "new", "filing_date": "2024-06-01",
             "closing_date": "2023-12-31", "balance_type": "C", "activity_code": "43.21A",
             "confidentiality": "Public", "document_status": "metadata_only_no_values"},
        ]
        features = [{"siren": "123456789", "account_id": "old", "filing_date": "2023-06-01",
                     "closing_date": "2022-12-31", "balance_type": "C"}]
        selected, stats = select_from_accounts(accounts, features, "2025-01-01", "43")
        self.assertEqual(selected, [])
        self.assertEqual(stats["excluded_account_rows"]["latest_public_account_without_values"], 1)


if __name__ == "__main__":
    unittest.main()
