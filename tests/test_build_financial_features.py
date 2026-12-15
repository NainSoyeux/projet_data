import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from inpi import build_financial_features_FEATURES as FEATURES, build_financial_features_build_features as build_features, build_financial_features_parse_amount as parse_amount


class FinancialFeaturesTests(unittest.TestCase):
    def test_zero_missing_and_invalid_amounts_remain_distinct(self):
        self.assertEqual(parse_amount(0), (0, "valid"))
        self.assertEqual(parse_amount("0"), (0, "valid"))
        self.assertEqual(parse_amount(""), (None, "missing"))
        self.assertEqual(parse_amount("12,5"), (None, "invalid"))

    def test_assets_use_net_column_and_missing_is_not_zero(self):
        account = {
            "siren": "123456789", "account_id": "a1", "closing_date": "2023-12-31",
            "filing_date": "2024-06-01", "balance_type": "C",
            "document_status": "public_values", "availability_status": "unverified",
            "quality_flags": "",
        }
        values = [
            {"siren": "123456789", "account_id": "a1", "code": "CO", "m1": "100", "m3": "65"},
            {"siren": "123456789", "account_id": "a1", "code": "DL", "m1": "0"},
            {"siren": "123456789", "account_id": "a1", "code": "EE", "m1": "bad"},
        ]
        result = build_features([account], values)[0]
        self.assertEqual(result["total_assets_net"], 65)
        self.assertEqual(result["equity"], 0)
        self.assertEqual(result["total_liabilities_and_equity"], "")
        self.assertEqual(result["invalid_feature_count"], 1)
        self.assertEqual(result["missing_feature_count"], len(FEATURES) - 3)
        self.assertIn("invalid_amount_EE_m1", result["quality_flags"])
        self.assertEqual(result["availability_status"], "unverified")

    def test_simplified_assets_use_m3_not_gross_m1(self):
        account = {
            "siren": "123456789", "account_id": "a2", "closing_date": "2023-12-31",
            "filing_date": "2024-06-01", "balance_type": "S",
            "document_status": "public_values", "availability_status": "unverified",
            "quality_flags": "",
        }
        result = build_features([account], [
            {"siren": "123456789", "account_id": "a2", "code": "110", "m1": "100", "m3": "70"},
        ])[0]
        self.assertEqual(result["total_assets_net"], 70)
        self.assertEqual(result["mapping_status"], "validated_on_pilot")


if __name__ == "__main__":
    unittest.main()
