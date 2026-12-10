"""Sirene : préparation du jeu sectoriel."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path



extract_sirene_sector_SOURCE_URL = 'https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-075430/stock-stockunitelegalehistorique-parquet.parquet'

extract_sirene_sector_SOURCE_SHA1 = '28975d8b2ac5b2dfba82d6d3a27a980a8005c73f'

extract_sirene_sector_FIELDS = ('siren', 'period_start', 'period_end', 'administrative_status', 'legal_category', 'activity_code', 'activity_nomenclature')

def extract_sirene_sector_sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda : file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def extract_sirene_sector_extract(sirens_file: Path, output: Path, source: str=extract_sirene_sector_SOURCE_URL) -> dict:
    try:
        import duckdb
    except ImportError as exc:
        raise SystemExit('DuckDB manquant : installer requirements.txt') from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + '.part')
    temporary.unlink(missing_ok=True)
    connection = duckdb.connect()
    connection.execute('SET threads=8')
    connection.execute('CREATE TEMP TABLE selected_sirens AS SELECT DISTINCT siren FROM read_csv_auto(?, all_varchar=true)', [str(sirens_file)])
    requested = connection.execute('SELECT COUNT(*) FROM selected_sirens').fetchone()[0]
    connection.execute("\n        COPY (\n            SELECT h.siren, h.dateDebut AS period_start, h.dateFin AS period_end,\n                   h.etatAdministratifUniteLegale AS administrative_status,\n                   h.categorieJuridiqueUniteLegale AS legal_category,\n                   h.activitePrincipaleUniteLegale AS activity_code,\n                   h.nomenclatureActivitePrincipaleUniteLegale AS activity_nomenclature\n            FROM read_parquet(?) AS h\n            JOIN selected_sirens AS s USING (siren)\n            ORDER BY h.siren, h.dateDebut, h.dateFin\n        ) TO ? (FORMAT CSV, HEADER, DELIMITER ',', COMPRESSION GZIP)\n    ", [str(temporary), source])
    connection.close()
    temporary.replace(output)
    periods = sirens_found = 0
    seen = set()
    with gzip.open(output, 'rt', encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            periods += 1
            seen.add(row['siren'])
    sirens_found = len(seen)
    result = {'extracted_at_utc': datetime.now(timezone.utc).isoformat(), 'source_url': source, 'source_sha1_published': extract_sirene_sector_SOURCE_SHA1 if source == extract_sirene_sector_SOURCE_URL else None, 'source_sha256_local': extract_sirene_sector_sha256_file(Path(source)) if Path(source).is_file() else None, 'sirens_file': str(sirens_file.resolve()), 'sirens_file_sha256': extract_sirene_sector_sha256_file(sirens_file), 'sirens_requested': requested, 'sirens_found': sirens_found, 'period_rows': periods, 'output_sha256': extract_sirene_sector_sha256_file(output)}
    output.with_suffix(output.suffix + '.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result
