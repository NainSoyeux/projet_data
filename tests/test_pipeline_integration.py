import csv
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pipeline


class PipelineIntegrationTests(unittest.TestCase):
    def test_builds_and_compacts_database_from_local_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "stock.zip"
            entry = {
                "siren": "123456789", "id": "account-1",
                "dateCloture": "2022-12-31", "dateDepot": "2023-06-01",
                "typeBilan": "S", "confidentiality": "Public",
                "bilanSaisi": {"bilan": {
                    "identite": {
                        "siren": "123456789", "codeActivite": "43.21A",
                        "dateClotureExercice": "2022-12-31",
                        "codeTypeBilan": "S", "codeConfidentialite": "0",
                        "codeDevise": "EUR",
                    },
                    "detail": {"pages": [{"liasses": [
                        {"code": code, "m1": "100", "m3": "100"}
                        for code in ("110", "142", "180", "232", "264", "270", "310")
                    ]}]},
                }},
            }
            with ZipFile(archive, "w") as file:
                file.writestr("stock.json", json.dumps([entry]))

            def fake_bodacc(start, end, output):
                output.parent.mkdir(parents=True, exist_ok=True)
                with gzip.open(output, "wt", newline="") as file:
                    writer = csv.DictWriter(file, fieldnames=pipeline.bodacc.extract_bodacc_collective_FIELDS)
                    writer.writeheader()
                    writer.writerow({
                        "siren": "123456789", "announcement_id": "notice-1",
                        "publication_date": "2024-06-08", "judgment_date": "2024-06-01",
                        "event_type": "opening_redressement",
                        "judgment_family": "Jugement d'ouverture",
                        "judgment_nature": "redressement judiciaire",
                        "publicationavis": "A", "parution": "A",
                        "numeroannonce": "1", "typeavis_lib": "collective",
                        "type_personne": "pm", "parutionavisprecedent": "",
                    })
                    writer.writerow({
                        "siren": "123456789", "announcement_id": "notice-2",
                        "publication_date": "2024-07-08", "judgment_date": "2024-07-01",
                        "event_type": "deposit", "judgment_family": "Avis de dépôt",
                        "judgment_nature": "dépôt de l'état des créances",
                        "publicationavis": "A", "parution": "A",
                        "numeroannonce": "2", "typeavis_lib": "collective",
                        "type_personne": "pm", "parutionavisprecedent": "",
                    })
                output.with_suffix(output.suffix + ".json").write_text("{}")

            bodacc_source = root / "bodacc_fixed.csv.gz"
            fake_bodacc(None, None, bodacc_source)
            sirene_source = root / "sirene_fixed.parquet"
            import duckdb
            with duckdb.connect() as db:
                db.execute("""
                    COPY (SELECT '123456789' AS siren, '2020-01-01' AS dateDebut,
                        NULL::VARCHAR AS dateFin, 'A' AS etatAdministratifUniteLegale,
                        '5499' AS categorieJuridiqueUniteLegale,
                        '43.21A' AS activitePrincipaleUniteLegale,
                        'NAFRev2' AS nomenclatureActivitePrincipaleUniteLegale)
                    TO ? (FORMAT PARQUET)
                """, [str(sirene_source)])

            with patch.object(pipeline, "SELECTION", root / "sector_selection"), \
                    patch.object(pipeline, "DATA", root / "sector"), \
                    patch.object(pipeline, "DATABASE", root / "data/all.duckdb"):
                snapshots = []
                input_fingerprints = []
                for _ in range(2):
                    pipeline.build(archive, str(sirene_source), "selection", True, bodacc_source)
                    manifest = json.loads((root / "data/all.duckdb.json").read_text())
                    input_fingerprints.append(manifest["sectors"]["43"]["input_content_sha256"])
                    with duckdb.connect(str(root / "data/all.duckdb"), read_only=True) as db:
                        snapshots.append({
                            "observations": db.execute("SELECT * FROM observations ORDER BY siren, forecast_date").fetchall(),
                            "account_history": db.execute("SELECT * FROM account_history ORDER BY siren, forecast_date, account_id").fetchall(),
                            "opening_events": db.execute("SELECT * FROM opening_events ORDER BY announcement_id").fetchall(),
                        })
                self.assertEqual(snapshots[0], snapshots[1])
                self.assertEqual(input_fingerprints[0], input_fingerprints[1])

            with duckdb.connect(str(root / "data/all.duckdb"), read_only=True) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observations WHERE sector='43'").fetchone()[0], 1)
                self.assertEqual(db.execute("SELECT event_type, COUNT(*) FROM opening_events GROUP BY 1").fetchall(),
                                 [("opening_redressement", 1)])
                self.assertEqual(db.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE opening_12m_observed) FROM observations").fetchone(), (1, 1))
                self.assertEqual({row[0] for row in db.execute("SHOW TABLES").fetchall()},
                                 {"observations", "account_history", "opening_events", "financial_statements_43"})
            self.assertFalse((root / "sector/inpi_accounts.csv.gz").exists())
            self.assertFalse((root / "sector/sector_43.duckdb").exists())

            archive_47 = root / "stock_47.zip"
            entry_47 = json.loads(json.dumps(entry))
            entry_47["bilanSaisi"]["bilan"]["identite"]["codeActivite"] = "47.11A"
            with ZipFile(archive_47, "w") as file:
                file.writestr("stock.json", json.dumps([entry_47]))
            sirene_47 = root / "sirene_47.parquet"
            with duckdb.connect() as db:
                db.execute("""
                    COPY (SELECT '123456789' AS siren, '2020-01-01' AS dateDebut,
                        NULL::VARCHAR AS dateFin, 'A' AS etatAdministratifUniteLegale,
                        '5499' AS categorieJuridiqueUniteLegale,
                        '47.11A' AS activitePrincipaleUniteLegale,
                        'NAFRev2' AS nomenclatureActivitePrincipaleUniteLegale)
                    TO ? (FORMAT PARQUET)
                """, [str(sirene_47)])
            with patch.object(pipeline, "ROOT", root), \
                    patch.object(pipeline, "DATABASE", root / "data/all.duckdb"):
                pipeline.build(archive_47, str(sirene_47), "selection", True,
                               bodacc_source, "47")
            with duckdb.connect(str(root / "data/all.duckdb"), read_only=True) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observations WHERE sector='47'").fetchone()[0], 1)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observations").fetchone()[0], 2)
                self.assertIn("financial_statements_47", {row[0] for row in db.execute("SHOW TABLES").fetchall()})
            self.assertFalse((root / "data/sector_47/sector_47.duckdb").exists())

            with patch.object(pipeline, "SELECTION", root / "sector_selection"), \
                    patch.object(pipeline, "DATA", root / "sector"), \
                    patch.object(pipeline, "DATABASE", root / "data/all.duckdb"):
                pipeline.build(archive, str(sirene_source), "selection", True, bodacc_source)
            with duckdb.connect(str(root / "data/all.duckdb"), read_only=True) as db:
                self.assertEqual(db.execute("SELECT sector, COUNT(*) FROM observations GROUP BY sector ORDER BY sector").fetchall(),
                                 [("43", 1), ("47", 1)])
                self.assertEqual(db.execute("SELECT COUNT(*) FROM financial_statements_47").fetchone()[0], 1)
