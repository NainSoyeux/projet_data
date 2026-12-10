import json
import csv
import gzip
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from inpi import extract_sector_accounts_extract_to_files as extract_to_files


class SectorAccountExtractionTests(unittest.TestCase):
    def test_extracts_public_features_and_reports_truncated_member(self):
        entry = {
            "siren": "123456789", "id": "account-1", "dateCloture": "2023-12-31",
            "dateDepot": "2024-06-01", "typeBilan": "S", "confidentiality": "Public",
            "bilanSaisi": {"bilan": {
                "identite": {
                    "siren": "123456789", "codeTypeBilan": "S", "codeConfidentialite": "0",
                    "dureeExerciceN": "12", "codeDevise": "EUR",
                },
                "detail": {"pages": [{"liasses": [
                    {"code": "110", "m1": "100", "m3": "70"},
                    {"code": "142", "m3": "20"},
                ]}]},
            }},
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "stock.zip"
            with ZipFile(archive, "w") as zip_file:
                zip_file.writestr("stock_1.json", json.dumps([entry])[:-1] + ",")
            output = Path(directory) / "output"
            stats = extract_to_files(archive, {"123456789"}, output)
            with gzip.open(output / "financial_features_light.csv.gz", "rt") as file:
                features = list(csv.DictReader(file))
        self.assertEqual(stats["accounts"], 1)
        self.assertEqual(len(features), 1)
        self.assertEqual(features[0]["total_assets_net"], "70")
        self.assertEqual(stats["documents_scanned"], 1)
        self.assertEqual(stats["malformed_members"][0]["member"], "stock_1.json")

    def test_streaming_output_preserves_same_counts(self):
        entry = {
            "siren": "123456789", "id": "account-1", "dateCloture": "2023-12-31",
            "dateDepot": "2024-06-01", "typeBilan": "S", "confidentiality": "Public",
            "bilanSaisi": {"bilan": {
                "identite": {"siren": "123456789", "codeTypeBilan": "S", "codeConfidentialite": "0"},
                "detail": {"pages": [{"liasses": [{"code": "110", "m1": "100", "m3": "70"}]}]},
            }},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "stock.zip"
            with ZipFile(archive, "w") as zip_file:
                zip_file.writestr("stock_1.json", json.dumps([entry]))
            stats = extract_to_files(archive, {"123456789"}, root / "output")
            self.assertEqual(stats["accounts"], 1)
            self.assertEqual(stats["public_feature_rows"], 1)
            self.assertEqual(stats["duplicate_exercise_keys"], 0)
            self.assertTrue((root / "output" / "financial_features_light.csv.gz").exists())


if __name__ == "__main__":
    unittest.main()
