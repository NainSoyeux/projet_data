import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "scripts"))
import inpi as MODULE


class AccountsPipelineTests(unittest.TestCase):
    def setUp(self):
        self.bodacc = [{
            "publicationavis": "C", "depot_date_cloture": "2022-12-31",
            "dateparution": "2023-06-01", "depot_confidentialite_signalee": False,
        }]
        self.attachment = {
            "id": "account-1", "siren": "123456789", "dateCloture": "2022-12-31",
            "dateDepot": "2023-05-01", "typeBilan": "C", "confidentiality": "Public",
            "deleted": False,
        }
        self.detail = {
            **self.attachment,
            "bilanSaisi": {"bilan": {
                "identite": {"siren": "123456789", "dateClotureExercice": "2022-12-31"},
                "detail": {"pages": [{"liasses": [
                    {"code": "CO", "m1": "000000000001000", "m3": "000000000001000"},
                    {"code": "DL", "m1": "-00000000000100"},
                ]}]},
            }},
        }

    def test_public_account_retains_values_but_not_a_verified_availability_date(self):
        row, values = MODULE.fetch_accounts_normalize_document(
            "123456789", "bilansSaisis", self.attachment, self.detail, self.bodacc,
        )
        self.assertEqual(row["post_code_count"], 2)
        self.assertEqual(row["bodacc_deposit_first_publication"], "2023-06-01")
        self.assertEqual(row["availability_status"], "unverified")
        self.assertEqual(values[0]["m1"], "000000000001000")

    def test_confidential_account_never_exports_financial_values(self):
        attachment = {**self.attachment, "confidentiality": "Confidentiel"}
        detail = {**self.detail, "confidentiality": "Confidentiel"}
        row, values = MODULE.fetch_accounts_normalize_document(
            "123456789", "bilansSaisis", attachment, detail, self.bodacc,
        )
        self.assertEqual(row["document_status"], "metadata_only_confidential")
        self.assertEqual(values, [])

    def test_conflicting_closing_dates_are_flagged(self):
        detail = {**self.detail, "dateCloture": "2021-12-31"}
        row, _ = MODULE.fetch_accounts_normalize_document(
            "123456789", "bilansSaisis", self.attachment, detail, self.bodacc,
        )
        self.assertIn("closing_date_metadata_mismatch", row["quality_flags"])

    def test_numeric_zero_and_exercise_metadata_are_preserved(self):
        detail = {**self.detail, "bilanSaisi": {"bilan": {
            "identite": {
                "siren": "123456789", "dateClotureExercice": "2022-12-31",
                "dateClotureExerciceNMoins1": "2022-06-30",
                "dureeExerciceN": "6", "codeDevise": "EUR", "codeActivite": "43.21A",
            },
            "detail": {"pages": [{"liasses": [{"code": "CO", "m1": 0, "m3": 0}]}]},
        }}}
        row, values = MODULE.fetch_accounts_normalize_document(
            "123456789", "bilansSaisis", self.attachment, detail, self.bodacc,
        )
        self.assertEqual(values[0]["m3"], 0)
        self.assertEqual(row["nonempty_value_count"], 2)
        self.assertEqual(row["exercise_duration_months"], "6")
        self.assertEqual(row["currency_code"], "EUR")
        self.assertEqual(row["activity_code"], "43.21A")
        self.assertEqual(row["previous_closing_date"], "2022-06-30")

    def test_public_document_without_values_is_metadata_only(self):
        detail = {**self.detail, "bilanSaisi": {"bilan": {
            "identite": {"siren": "123456789"}, "detail": {"pages": []},
        }}}
        row, values = MODULE.fetch_accounts_normalize_document(
            "123456789", "bilansSaisis", self.attachment, detail, self.bodacc,
        )
        self.assertEqual(row["document_status"], "metadata_only_no_values")
        self.assertEqual(values, [])


if __name__ == "__main__":
    unittest.main()
