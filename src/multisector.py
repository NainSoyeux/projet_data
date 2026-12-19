#!/usr/bin/env python3
"""Extrait les états financiers INPI et harmonise les postes C au format S."""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile


from inpi import fetch_accounts_normalize_document, import_inpi_archive_iter_json_array_salvage

SECTORS = ('43', '47', '56')
MAPPING_PATH = Path(__file__).with_name('financial_mapping.json')


def load_mapping() -> tuple[list[str], dict[str, list[str]]]:
    mapping = json.loads(MAPPING_PATH.read_text(encoding='utf-8'))
    fields = mapping['simplified_fields']
    c_to_s = mapping['c_to_s']
    if len(fields) != len(set(fields)) or {field.split('.')[0] for field in fields} != set(c_to_s):
        raise ValueError('Nomenclature C → S incohérente')
    return fields, c_to_s


def amount(value: object) -> int | None:
    """Conserve la différence entre un montant nul et un poste absent/invalide."""
    if value is None:
        return None
    token = str(value).strip()
    return int(token) if re.fullmatch(r'[+-]?\d+', token) else None


def normalized_s_posts(values: list[dict], balance_type: str,
                       fields: list[str], c_to_s: dict[str, list[str]]) -> dict[str, int | None]:
    flat = {f"{item['code']}.{column}": amount(item.get(column))
            for item in values for column in ('m1', 'm2', 'm3', 'm4')}
    if balance_type == 'C':
        return {field: sum(present) if (present := [flat[source] for source in
                c_to_s[field.split('.')[0]] if flat.get(source) is not None]) else None
                for field in fields}
    if balance_type == 'S':
        return {field: flat.get(field) for field in fields}
    return {field: None for field in fields}


def financial_fields() -> list[str]:
    return [f"s_{field.replace('.', '_').lower()}" for field in load_mapping()[0]]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda: file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def scan_statements(archive: Path, sector_sirens: dict[str, set[str]],
                    output_dir: Path) -> tuple[dict[str, Path], dict]:
    """Une seule lecture de l'archive pour les trois cohortes, sans limite d'année."""
    fields, c_to_s = load_mapping()
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {sector: output_dir / f'financial_statements_{sector}.csv.gz'
             for sector in SECTORS}
    columns = ('siren', 'account_id', 'closing_date', 'filing_date', 'activity_code',
               'balance_type', 'currency_code', 'archive_member', 'num_chrono',
               'source_posts_json', *financial_fields())
    handles = {sector: gzip.open(path, 'wt', encoding='utf-8', newline='')
               for sector, path in paths.items()}
    writers = {sector: csv.DictWriter(handle, fieldnames=columns)
               for sector, handle in handles.items()}
    for writer in writers.values():
        writer.writeheader()
    memberships: dict[str, list[str]] = {}
    for sector, sirens in sector_sirens.items():
        for siren in sirens:
            memberships.setdefault(siren, []).append(sector)
    counts = Counter()
    malformed: list[dict] = []
    try:
        with ZipFile(archive) as source:
            for member in source.namelist():
                if not member.endswith('.json'):
                    continue
                for entry in import_inpi_archive_iter_json_array_salvage(source.read(member), member, malformed):
                    siren = str(entry.get('siren') or '')
                    sectors = memberships.get(siren)
                    if not sectors:
                        continue
                    account, values = fetch_accounts_normalize_document(
                        siren, 'bilansSaisis', entry, entry, None,
                    )
                    if account['document_status'] != 'public_values':
                        counts['excluded_not_public_values'] += 1
                        continue
                    converted = normalized_s_posts(values, account['balance_type'], fields, c_to_s)
                    row = {
                        'siren': siren, 'account_id': account['account_id'],
                        'closing_date': account['closing_date'], 'filing_date': account['filing_date'],
                        'activity_code': account['activity_code'], 'balance_type': account['balance_type'],
                        'currency_code': account['currency_code'], 'archive_member': member,
                        'num_chrono': entry.get('numChrono') or '',
                        'source_posts_json': json.dumps(values, ensure_ascii=False, separators=(',', ':')),
                    }
                    row.update({f"s_{field.replace('.', '_').lower()}": converted[field]
                                for field in fields})
                    for sector in sectors:
                        writers[sector].writerow(row)
                        counts[f'{sector}_statements'] += 1
                        counts[f'{sector}_{account["balance_type"]}_statements'] += 1
    finally:
        for handle in handles.values():
            handle.close()
    return paths, {'counts': dict(counts), 'malformed_members': malformed}
