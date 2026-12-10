"""Sector : préparation du jeu sectoriel."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

from inpi import import_inpi_archive_iter_json_array_salvage, import_inpi_archive_sha256_file
import bodacc

index_inpi_sectors_FIELDS = ('siren', 'activity_code', 'naf2', 'closing_date', 'filing_date', 'balance_type', 'confidentiality', 'code_confidentialite')

def index_inpi_sectors_index_archive(archive: Path, output: Path) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    malformed_members = []
    with ZipFile(archive) as zip_file, gzip.open(output, 'wt', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=index_inpi_sectors_FIELDS)
        writer.writeheader()
        for member in zip_file.namelist():
            if not member.endswith('.json'):
                continue
            for entry in import_inpi_archive_iter_json_array_salvage(zip_file.read(member), member, malformed_members):
                identity = ((entry.get('bilanSaisi') or {}).get('bilan') or {}).get('identite') or {}
                activity = str(identity.get('codeActivite') or '').strip()
                confidentiality = entry.get('confidentiality') or ''
                code_confidentialite = identity.get('codeConfidentialite') or ''
                row = {'siren': entry.get('siren') or identity.get('siren') or '', 'activity_code': activity, 'naf2': activity[:2] if activity[:2].isdigit() else '', 'closing_date': entry.get('dateCloture') or identity.get('dateClotureExercice') or '', 'filing_date': entry.get('dateDepot') or identity.get('dateDepot') or '', 'balance_type': entry.get('typeBilan') or identity.get('codeTypeBilan') or '', 'confidentiality': confidentiality, 'code_confidentialite': code_confidentialite}
                writer.writerow(row)
                counts['documents'] += 1
                if confidentiality == 'Public' and str(code_confidentialite) in ('', '0'):
                    counts['public_documents'] += 1
                if row['naf2']:
                    counts[f"naf2_{row['naf2']}"] += 1
    result = {'indexed_at_utc': datetime.now(timezone.utc).isoformat(), 'archive_path': str(archive.resolve()), 'archive_sha256': import_inpi_archive_sha256_file(archive), 'output': str(output.resolve()), 'counts': dict(counts), 'malformed_members': malformed_members}
    output.with_suffix(output.suffix + '.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return result

rank_sectors_FIELDS = ('naf2', 'companies_with_public_accounts', 'opening_companies_2024_2025', 'account_rows')

def rank_sectors_rank(index: Path, events: Path) -> list[dict]:
    try:
        import duckdb
    except ImportError as exc:
        raise SystemExit('DuckDB manquant : installer requirements.txt') from exc
    connection = duckdb.connect()
    connection.execute('SET threads=4')
    connection.execute("\n        CREATE TEMP TABLE account_sector AS\n        SELECT siren, naf2, COUNT(*) AS account_rows\n        FROM read_csv_auto(?, all_varchar=true)\n        WHERE confidentiality='Public' AND code_confidentialite IN ('', '0')\n          AND naf2 != '' AND closing_date >= '2018-01-01'\n          AND filing_date <= '2025-12-31'\n        GROUP BY siren, naf2\n    ", [str(index)])
    connection.execute("\n        CREATE TEMP TABLE procedure_companies AS\n        SELECT siren,\n          MAX(CASE WHEN event_type IN ('opening_redressement', 'opening_liquidation') THEN 1 ELSE 0 END) AS opening\n        FROM read_csv_auto(?, all_varchar=true)\n        GROUP BY siren\n    ", [str(events)])
    rows = connection.execute('\n        SELECT a.naf2, COUNT(*) AS companies_with_public_accounts,\n               SUM(COALESCE(p.opening, 0)) AS opening_companies_2024_2025,\n               SUM(a.account_rows) AS account_rows\n        FROM account_sector a LEFT JOIN procedure_companies p USING (siren)\n        GROUP BY a.naf2\n        ORDER BY opening_companies_2024_2025 DESC, companies_with_public_accounts DESC\n    ').fetchall()
    connection.close()
    return [dict(zip(rank_sectors_FIELDS, row)) for row in rows]

def build_inpi_sector_cohort_sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda : file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def build_inpi_sector_cohort_build(index: Path, naf2: str, output: Path) -> dict:
    try:
        import duckdb
    except ImportError as exc:
        raise SystemExit('DuckDB manquant : installer requirements.txt') from exc
    if len(naf2) != 2 or not naf2.isdigit():
        raise ValueError('La division NAF doit contenir deux chiffres')
    output.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect()
    connection.execute('CREATE TEMP TABLE sector AS SELECT DISTINCT siren FROM read_csv_auto(?, all_varchar=true) WHERE naf2=?', [str(index), naf2])
    count = connection.execute('SELECT COUNT(*) FROM sector').fetchone()[0]
    temporary = output.with_suffix(output.suffix + '.tmp')
    temporary.unlink(missing_ok=True)
    connection.execute("COPY (SELECT siren FROM sector ORDER BY siren) TO ? (HEADER, DELIMITER ',')", [str(temporary)])
    connection.close()
    temporary.replace(output)
    result = {'built_at_utc': datetime.now(timezone.utc).isoformat(), 'naf2': naf2, 'selection_rule': 'at_least_one_inpi_account_with_activity_code_prefix', 'index': str(index.resolve()), 'index_sha256': build_inpi_sector_cohort_sha256_file(index), 'sirens': count, 'output_sha256': build_inpi_sector_cohort_sha256_file(output)}
    output.with_suffix('.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return result


def prepare(archive: Path, selection: Path, bodacc_source: Path | None = None,
            naf2: str = '43') -> None:
    selection.mkdir(parents=True, exist_ok=True)
    index = selection / 'inpi_account_index.csv.gz'
    raw_bodacc = selection / 'bodacc_collective_2024_2025.csv.gz'
    index_inpi_sectors_index_archive(archive, index)
    if bodacc_source is None:
        bodacc.extract_bodacc_collective_extract(
            datetime(2024, 1, 1).date(), datetime(2026, 1, 1).date(), raw_bodacc,
        )
    else:
        source = bodacc_source.resolve()
        if not source.is_file() or source == raw_bodacc.resolve():
            raise ValueError('Fournir un extrait BODACC local distinct du fichier de travail')
        with gzip.open(source, 'rt', encoding='utf-8', newline='') as file:
            fields = set(csv.DictReader(file).fieldnames or ())
        if not set(bodacc.extract_bodacc_collective_FIELDS).issubset(fields):
            raise ValueError('Colonnes manquantes dans l’extrait BODACC local')
        shutil.copyfile(source, raw_bodacc)
        raw_bodacc.with_suffix(raw_bodacc.suffix + '.json').write_text(json.dumps({
            'source_path': str(source),
            'source_sha256': import_inpi_archive_sha256_file(source),
            'copied_at_utc': datetime.now(timezone.utc).isoformat(),
        }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    ranking = selection / 'sector_ranking.csv'
    rows = rank_sectors_rank(index, raw_bodacc)
    with ranking.open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=rank_sectors_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    ranking.with_suffix('.json').write_text(json.dumps({
        'ranked_at_utc': datetime.now(timezone.utc).isoformat(),
        'index': str(index.resolve()), 'events': str(raw_bodacc.resolve()),
        'sectors': len(rows),
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    build_inpi_sector_cohort_build(index, naf2, selection / f'inpi_naf{naf2}_sirens.csv')
