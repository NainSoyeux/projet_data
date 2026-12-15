"""Inpi : préparation du jeu sectoriel."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from zipfile import ZipFile



fetch_accounts_ACCOUNT_FIELDS = ('siren', 'account_id', 'source_kind', 'closing_date', 'filing_date', 'previous_closing_date', 'exercise_duration_months', 'previous_exercise_duration_months', 'currency_code', 'activity_code', 'balance_type', 'confidentiality', 'deleted', 'document_status', 'post_code_count', 'nonempty_value_count', 'bodacc_deposit_first_publication', 'bodacc_deposit_count', 'bodacc_deposit_confidentiality_notice', 'duplicate_exercise_count', 'availability_status', 'quality_flags')

fetch_accounts_VALUE_FIELDS = ('siren', 'account_id', 'code', 'm1', 'm2', 'm3', 'm4')

def fetch_accounts_first_nonempty(*values):
    return next((value for value in values if value not in (None, '')), '')

def fetch_accounts_iso_day(value) -> str:
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        return ''

def fetch_accounts_extract_values(detail: dict) -> list[dict]:
    pages = ((detail.get('bilanSaisi') or {}).get('bilan') or {}).get('detail', {}).get('pages') or []
    values = []
    for page in pages:
        for item in page.get('liasses') or []:
            code = item.get('code')
            if code:
                values.append({'code': str(code), **{key: '' if item.get(key) is None else item[key] for key in ('m1', 'm2', 'm3', 'm4')}})
    return values

def fetch_accounts_matching_bodacc_deposits(announcements: list[dict], closing_date: str) -> list[dict]:
    return sorted((row for row in announcements if row.get('depot_date_cloture') == closing_date and row.get('publicationavis') == 'C'), key=lambda row: (row.get('dateparution') or '', row.get('id') or ''))

def fetch_accounts_normalize_document(siren: str, kind: str, attachment: dict, detail: dict | None, bodacc: list[dict] | None, *, detail_error: str='') -> tuple[dict, list[dict]]:
    detail = detail or {}
    identity = ((detail.get('bilanSaisi') or {}).get('bilan') or {}).get('identite') or {}
    account_id = str(fetch_accounts_first_nonempty(detail.get('id'), attachment.get('id'))).strip()
    closing = fetch_accounts_first_nonempty(detail.get('dateCloture'), attachment.get('dateCloture'), identity.get('dateClotureExercice'))
    filing = fetch_accounts_first_nonempty(detail.get('dateDepot'), attachment.get('dateDepot'), identity.get('dateDepot'))
    previous_closing = identity.get('dateClotureExerciceNMoins1') or ''
    duration = identity.get('dureeExerciceN') or ''
    previous_duration = identity.get('dureeExerciceNMoins1') or ''
    currency = identity.get('codeDevise') or ''
    activity = identity.get('codeActivite') or ''
    balance_type = fetch_accounts_first_nonempty(detail.get('typeBilan'), attachment.get('typeBilan'), identity.get('codeTypeBilan'))
    confidentiality = fetch_accounts_first_nonempty(detail.get('confidentiality'), attachment.get('confidentiality'))
    code_confidentialite = identity.get('codeConfidentialite')
    deleted = detail.get('deleted') is True or attachment.get('deleted') is True
    public = confidentiality == 'Public' and code_confidentialite in (None, '', '0', 0) and (not deleted)
    values = fetch_accounts_extract_values(detail) if kind == 'bilansSaisis' and public and (not detail_error) else []
    matches = fetch_accounts_matching_bodacc_deposits(bodacc, closing) if bodacc is not None and closing else []
    flags = []
    if not account_id:
        flags.append('missing_account_id')
    if not closing:
        flags.append('missing_closing_date')
    if not filing:
        flags.append('missing_filing_date')
    if closing and (not fetch_accounts_iso_day(closing)):
        flags.append('invalid_closing_date')
    if filing and (not fetch_accounts_iso_day(filing)):
        flags.append('invalid_filing_date')
    if previous_closing and (not fetch_accounts_iso_day(previous_closing)):
        flags.append('invalid_previous_closing_date')
    if duration and (not str(duration).isdigit() or int(duration) <= 0):
        flags.append('invalid_exercise_duration')
    if fetch_accounts_iso_day(closing) and fetch_accounts_iso_day(filing) and (fetch_accounts_iso_day(filing) < fetch_accounts_iso_day(closing)):
        flags.append('filing_before_closing')
    if bodacc is not None and (not matches):
        flags.append('no_matching_bodacc_c_deposit')
    if balance_type not in ('C', 'S', 'K', 'B', 'A'):
        flags.append('balance_type_review')
    for (field, outer, inner) in (('closing_date', attachment.get('dateCloture'), detail.get('dateCloture')), ('filing_date', attachment.get('dateDepot'), detail.get('dateDepot')), ('balance_type', attachment.get('typeBilan'), detail.get('typeBilan'))):
        if outer and inner and (outer != inner):
            flags.append(f'{field}_metadata_mismatch')
    if detail_error:
        flags.append('detail_fetch_failed')
    if confidentiality == 'Public' and code_confidentialite not in (None, '', '0', 0):
        flags.append('confidentiality_metadata_mismatch')
    if kind == 'bilansSaisis' and public and (not detail_error) and (not values):
        flags.append('no_post_values')
    for source_siren in (attachment.get('siren'), detail.get('siren'), identity.get('siren')):
        if source_siren and str(source_siren).replace(' ', '') != siren:
            flags.append('siren_mismatch')
            break
    duplicate_codes = [code for (code, count) in Counter((item['code'] for item in values)).items() if count > 1]
    if duplicate_codes:
        flags.append('duplicate_post_codes')
    status = 'metadata_only_deleted' if deleted else 'metadata_only_confidential' if not public else 'metadata_only_pdf' if kind == 'bilans' else 'detail_error' if detail_error else 'metadata_only_no_values' if not values else 'public_values'
    row = {'siren': siren, 'account_id': account_id, 'source_kind': kind, 'closing_date': closing, 'filing_date': filing, 'previous_closing_date': previous_closing, 'exercise_duration_months': duration, 'previous_exercise_duration_months': previous_duration, 'currency_code': currency, 'activity_code': activity, 'balance_type': balance_type, 'confidentiality': confidentiality, 'deleted': deleted, 'document_status': status, 'post_code_count': len(values), 'nonempty_value_count': sum((item[key] != '' for item in values for key in ('m1', 'm2', 'm3', 'm4'))), 'bodacc_deposit_first_publication': matches[0].get('dateparution') if matches else '', 'bodacc_deposit_count': len(matches), 'bodacc_deposit_confidentiality_notice': any((item.get('depot_confidentialite_signalee') for item in matches)), 'duplicate_exercise_count': 0, 'availability_status': 'unverified', 'quality_flags': '|'.join(flags)}
    return (row, [{'siren': siren, 'account_id': account_id, **item} for item in values])

build_financial_features_FEATURES = ('total_assets_net', 'equity', 'total_liabilities_and_equity', 'operating_products', 'operating_expenses', 'operating_result', 'net_result')

build_financial_features_COMPLETE = {'total_assets_net': ('CO', 'm3'), 'equity': ('DL', 'm1'), 'total_liabilities_and_equity': ('EE', 'm1'), 'operating_products': ('FR', 'm3'), 'operating_expenses': ('GF', 'm3'), 'operating_result': ('GG', 'm3'), 'net_result': ('HN', 'm1')}

build_financial_features_SIMPLIFIED = {'total_assets_net': ('110', 'm3'), 'equity': ('142', 'm3'), 'total_liabilities_and_equity': ('180', 'm3'), 'operating_products': ('232', 'm1'), 'operating_expenses': ('264', 'm1'), 'operating_result': ('270', 'm1'), 'net_result': ('310', 'm1')}

build_financial_features_MAPPINGS = {'C': build_financial_features_COMPLETE, 'S': build_financial_features_SIMPLIFIED, 'K': build_financial_features_COMPLETE}

build_financial_features_FIELDS = ('siren', 'account_id', 'closing_date', 'filing_date', 'balance_type', 'previous_closing_date', 'exercise_duration_months', 'currency_code', 'activity_code', 'archive_member', 'num_chrono', 'bodacc_deposit_first_publication', 'availability_status', 'mapping_status', *build_financial_features_FEATURES, 'missing_feature_count', 'invalid_feature_count', 'quality_flags')

def build_financial_features_parse_amount(value: str | int | None) -> tuple[int | None, str]:
    value = '' if value is None else str(value).strip()
    if not value:
        return (None, 'missing')
    if not re.fullmatch('[+-]?\\d+', value):
        return (None, 'invalid')
    return (int(value), 'valid')

def build_financial_features_build_features(accounts: list[dict], values: list[dict]) -> list[dict]:
    by_account = defaultdict(lambda : defaultdict(list))
    for row in values:
        by_account[row['siren'], row['account_id']][row['code']].append(row)
    output = []
    for account in accounts:
        if account['document_status'] != 'public_values':
            continue
        mapping = build_financial_features_MAPPINGS.get(account['balance_type'])
        flags = list(filter(None, account.get('quality_flags', '').split('|')))
        row = {field: '' for field in build_financial_features_FIELDS}
        row.update({field: account.get(field, '') for field in ('siren', 'account_id', 'closing_date', 'filing_date', 'balance_type', 'previous_closing_date', 'exercise_duration_months', 'currency_code', 'activity_code', 'archive_member', 'num_chrono', 'bodacc_deposit_first_publication', 'availability_status')})
        row['mapping_status'] = 'validated_on_pilot' if account['balance_type'] in ('C', 'S') else 'untested_K'
        missing = invalid = 0
        if mapping is None:
            flags.append('unsupported_balance_type')
            missing = len(build_financial_features_FEATURES)
        else:
            for (feature, (code, column)) in mapping.items():
                source_rows = by_account[account['siren'], account['account_id']][code]
                if len(source_rows) > 1:
                    flags.append(f'duplicate_code_{code}')
                    invalid += 1
                    continue
                (amount, status) = build_financial_features_parse_amount(source_rows[0][column] if source_rows else '')
                if status == 'valid':
                    row[feature] = amount
                elif status == 'missing':
                    missing += 1
                else:
                    invalid += 1
                    flags.append(f'invalid_amount_{code}_{column}')
        row['missing_feature_count'] = missing
        row['invalid_feature_count'] = invalid
        row['quality_flags'] = '|'.join(dict.fromkeys(flags))
        output.append(row)
    return output

def import_inpi_archive_iter_json_array(data: bytes):
    text = data.decode('utf-8')
    decoder = json.JSONDecoder()
    index = 0
    while index < len(text) and text[index].isspace():
        index += 1
    if index >= len(text) or text[index] != '[':
        raise ValueError('Tableau JSON attendu')
    index += 1
    while True:
        while index < len(text) and (text[index].isspace() or text[index] == ','):
            index += 1
        if index >= len(text):
            raise ValueError('Tableau JSON tronqué')
        if text[index] == ']':
            return
        (item, index) = decoder.raw_decode(text, index)
        if not isinstance(item, dict):
            raise ValueError('Objet JSON attendu')
        yield item

def import_inpi_archive_iter_json_array_salvage(data: bytes, member: str, issues: list[dict]):
    """Conserve les objets complets puis signale un tableau tronqué ou malformé."""
    try:
        yield from import_inpi_archive_iter_json_array(data)
    except ValueError as exc:
        issues.append({'member': member, 'error': str(exc)})

def import_inpi_archive_sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda : file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

extract_sector_accounts_ACCOUNT_OUTPUT_FIELDS = (*fetch_accounts_ACCOUNT_FIELDS, 'archive_member', 'num_chrono', 'code_confidentialite')

def extract_sector_accounts_load_sirens(path: Path) -> set[str]:
    with path.open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.reader(file))
    values = [row[0].strip() for row in rows if row and row[0].strip().lower() != 'siren']
    if not values or any((not re.fullmatch('\\d{9}', value) for value in values)):
        raise ValueError('La liste doit contenir des SIREN à 9 chiffres')
    return set(values)

def extract_sector_accounts_finalize_duplicates(source: Path, target: Path, fields: tuple[str, ...], counts: Counter, *, accounts: bool) -> None:
    with gzip.open(source, 'rt', encoding='utf-8', newline='') as input_file, gzip.open(target, 'wt', encoding='utf-8', newline='') as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fields)
        writer.writeheader()
        for row in csv.DictReader(input_file):
            key = (row['siren'], row['closing_date'], row['balance_type'])
            count = counts.get(key, 0) if row['closing_date'] else 0
            if accounts:
                row['duplicate_exercise_count'] = count
            if count > 1:
                row['quality_flags'] = '|'.join(filter(None, (row['quality_flags'], 'duplicate_exercise')))
            writer.writerow(row)
    source.unlink()

def extract_sector_accounts_extract_to_files(archive: Path, sirens: set[str], output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_accounts = output_dir / 'inpi_accounts.raw.csv.gz'
    raw_features = output_dir / 'financial_features_light.raw.csv.gz'
    counts = Counter()
    (balance_types, statuses) = (Counter(), Counter())
    matched_sirens = set()
    malformed_members = []
    scanned_documents = account_count = feature_count = 0
    with ZipFile(archive) as zip_file, gzip.open(raw_accounts, 'wt', encoding='utf-8', newline='') as account_file, gzip.open(raw_features, 'wt', encoding='utf-8', newline='') as feature_file:
        members = [name for name in zip_file.namelist() if name.endswith('.json')]
        account_writer = csv.DictWriter(account_file, fieldnames=extract_sector_accounts_ACCOUNT_OUTPUT_FIELDS)
        feature_writer = csv.DictWriter(feature_file, fieldnames=build_financial_features_FIELDS)
        account_writer.writeheader()
        feature_writer.writeheader()
        for member in members:
            for entry in import_inpi_archive_iter_json_array_salvage(zip_file.read(member), member, malformed_members):
                scanned_documents += 1
                siren = str(entry.get('siren') or '')
                if siren not in sirens:
                    continue
                (account, values) = fetch_accounts_normalize_document(siren, 'bilansSaisis', entry, entry, None)
                identity = ((entry.get('bilanSaisi') or {}).get('bilan') or {}).get('identite') or {}
                account['archive_member'] = member
                account['num_chrono'] = entry.get('numChrono') or ''
                account['code_confidentialite'] = identity.get('codeConfidentialite') or ''
                account_writer.writerow(account)
                account_count += 1
                matched_sirens.add(siren)
                balance_types[account['balance_type']] += 1
                statuses[account['document_status']] += 1
                if account['closing_date']:
                    counts[siren, account['closing_date'], account['balance_type']] += 1
                for feature in build_financial_features_build_features([account], [{'siren': siren, 'account_id': account['account_id'], **value} for value in values]):
                    feature_writer.writerow(feature)
                    feature_count += 1
    extract_sector_accounts_finalize_duplicates(raw_accounts, output_dir / 'inpi_accounts.csv.gz', extract_sector_accounts_ACCOUNT_OUTPUT_FIELDS, counts, accounts=True)
    extract_sector_accounts_finalize_duplicates(raw_features, output_dir / 'financial_features_light.csv.gz', build_financial_features_FIELDS, counts, accounts=False)
    return {'members_scanned': len(members), 'documents_scanned': scanned_documents, 'sirens_requested': len(sirens), 'sirens_with_accounts': len(matched_sirens), 'accounts': account_count, 'public_feature_rows': feature_count, 'duplicate_exercise_keys': sum((count > 1 for count in counts.values())), 'balance_types': dict(balance_types), 'document_statuses': dict(statuses), 'malformed_members': malformed_members}


def extract_with_manifest(archive: Path, sirens_file: Path, output_dir: Path) -> dict:
    stats = extract_sector_accounts_extract_to_files(
        archive, extract_sector_accounts_load_sirens(sirens_file), output_dir,
    )
    (output_dir / 'inpi_extraction_run.json').write_text(json.dumps({
        'extracted_at_utc': datetime.now(timezone.utc).isoformat(),
        'archive_path': str(archive.resolve()),
        'archive_sha256': import_inpi_archive_sha256_file(archive),
        'sirens_file': str(sirens_file.resolve()),
        'sirens_file_sha256': import_inpi_archive_sha256_file(sirens_file),
        **stats,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return stats
