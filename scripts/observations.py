"""Observations : préparation du jeu sectoriel."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

from inpi import build_financial_features_FIELDS

select_latest_accounts_FIELDS = ('forecast_date', 'selection_basis', 'same_filing_date_count', *build_financial_features_FIELDS)

def select_latest_accounts_valid_day(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False

def select_latest_accounts_select_from_accounts(accounts: Iterable[dict], features: Iterable[dict], forecast_date: str, naf2: str | None=None) -> tuple[list[dict], dict]:
    if not select_latest_accounts_valid_day(forecast_date):
        raise ValueError('Date de prévision invalide')
    grouped = {}
    excluded = Counter()
    for row in accounts:
        if row['confidentiality'] != 'Public' or row['document_status'] == 'metadata_only_confidential':
            continue
        (filing, closing) = (row['filing_date'], row['closing_date'])
        if not select_latest_accounts_valid_day(filing) or not select_latest_accounts_valid_day(closing):
            excluded['invalid_date'] += 1
            continue
        if filing > forecast_date or closing > forecast_date:
            excluded['not_yet_filed'] += 1
            continue
        if row['balance_type'] not in ('C', 'S'):
            excluded['unsupported_balance_type'] += 1
            continue
        key = (filing, closing, row['account_id'])
        current = grouped.get(row['siren'])
        if current is None or filing > current[0][0]:
            grouped[row['siren']] = (key, row, 1)
        elif filing == current[0][0]:
            grouped[row['siren']] = (key, row, current[2] + 1) if key > current[0] else (current[0], current[1], current[2] + 1)
    chosen = {}
    for (siren, (_, account, ties)) in grouped.items():
        if naf2 and (not account.get('activity_code', '').startswith(naf2)):
            excluded['outside_sector_at_forecast'] += 1
        elif account['document_status'] != 'public_values':
            excluded['latest_public_account_without_values'] += 1
        else:
            chosen[siren, account['account_id']] = ties
    output = []
    for row in features:
        key = (row['siren'], row['account_id'])
        ties = chosen.pop(key, None)
        if ties is not None:
            output.append({'forecast_date': forecast_date, 'selection_basis': 'latest_public_filing_date_on_or_before_forecast', 'same_filing_date_count': ties, **row})
    if chosen:
        raise ValueError(f'{len(chosen)} derniers comptes publics sans ligne financière correspondante')
    output.sort(key=lambda row: row['siren'])
    return (output, {'selected_sirens': len(output), 'excluded_account_rows': dict(excluded), 'sirens_with_same_filing_date': sum((row['same_filing_date_count'] > 1 for row in output))})


def select_latest_to_file(data_dir: Path, day: str, naf2: str = '43') -> Path:
    output = data_dir / f'latest_accounts_{day}.csv.gz'
    with gzip.open(data_dir / 'inpi_accounts.csv.gz', 'rt', encoding='utf-8', newline='') as accounts, \
            gzip.open(data_dir / 'financial_features_light.csv.gz', 'rt', encoding='utf-8', newline='') as features:
        selected, stats = select_latest_accounts_select_from_accounts(
            csv.DictReader(accounts), csv.DictReader(features), day, naf2,
        )
    with gzip.open(output, 'wt', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=select_latest_accounts_FIELDS)
        writer.writeheader()
        writer.writerows(selected)
    output.with_suffix(output.suffix + '.json').write_text(json.dumps({
        'built_at_utc': datetime.now(timezone.utc).isoformat(),
        'forecast_date': day, 'naf2': naf2, **stats,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return output

def build_preliminary_dataset_split_for_siren(siren: str) -> str:
    value = int(hashlib.sha256(f'naf43_preliminary_v1|{siren}'.encode('ascii')).hexdigest()[:8], 16) / 2 ** 32
    return 'train' if value < 0.7 else 'validation' if value < 0.85 else 'test'

build_unified_observations_TARGET_TYPES = {'opening_redressement', 'opening_liquidation'}

build_unified_observations_SIRENE_FIELDS = ('sirene_join_status', 'sirene_period_start', 'sirene_period_end', 'sirene_administrative_status', 'sirene_legal_category', 'sirene_activity_code', 'sirene_activity_nomenclature', 'sirene_sector_agreement')

build_unified_observations_BODACC_FIELDS = ('bodacc_prior_opening_observed', 'bodacc_opening_12m_observed', 'bodacc_first_opening_judgment_date', 'bodacc_first_opening_publication_date', 'bodacc_first_opening_announcement_id', 'bodacc_first_opening_type', 'bodacc_history_status', 'bodacc_followup_status')

build_unified_observations_FIELDS = (*select_latest_accounts_FIELDS, *build_unified_observations_SIRENE_FIELDS, *build_unified_observations_BODACC_FIELDS, 'split')

def build_unified_observations_load_periods(path: Path) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            grouped[row['siren']].append(row)
    return grouped

def build_unified_observations_load_events(path: Path) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    with gzip.open(path, 'rt', encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            if row['event_type'] in build_unified_observations_TARGET_TYPES and row['judgment_date']:
                grouped[row['siren']].append(row)
    return grouped

def build_unified_observations_sirene_at(periods: list[dict], forecast_date: str, account_activity: str) -> dict:
    result = {field: '' for field in build_unified_observations_SIRENE_FIELDS}
    matches = [row for row in periods if row['period_start'] and row['period_start'] <= forecast_date and (not row['period_end'] or forecast_date <= row['period_end'])]
    if not periods:
        result['sirene_join_status'] = 'siren_not_found'
    elif not matches:
        result['sirene_join_status'] = 'no_period_at_forecast_date'
    elif len(matches) > 1:
        result['sirene_join_status'] = 'overlapping_periods'
    else:
        period = matches[0]
        result.update({'sirene_join_status': 'matched', 'sirene_period_start': period['period_start'], 'sirene_period_end': period['period_end'], 'sirene_administrative_status': period['administrative_status'], 'sirene_legal_category': period['legal_category'], 'sirene_activity_code': period['activity_code'], 'sirene_activity_nomenclature': period['activity_nomenclature'], 'sirene_sector_agreement': 'same_naf2' if period['activity_code'][:2] == account_activity[:2] and account_activity[:2].isdigit() else 'different_or_missing_naf2'})
    return result

def build_unified_observations_bodacc_at(events: list[dict], forecast_date: str) -> dict:
    start = date.fromisoformat(forecast_date)
    try:
        end = start.replace(year=start.year + 1)
    except ValueError:
        end = start.replace(year=start.year + 1, day=28)
    end_text = end.isoformat()
    prior = any((row['event_type'] in build_unified_observations_TARGET_TYPES and row['judgment_date'] <= forecast_date for row in events))
    openings = sorted((row for row in events if row['event_type'] in build_unified_observations_TARGET_TYPES and forecast_date < row['judgment_date'] < end_text), key=lambda row: (row['judgment_date'], row['publication_date'], row['announcement_id']))
    first = openings[0] if openings else {}
    return {'bodacc_prior_opening_observed': int(prior), 'bodacc_opening_12m_observed': int(bool(openings)), 'bodacc_first_opening_judgment_date': first.get('judgment_date', ''), 'bodacc_first_opening_publication_date': first.get('publication_date', ''), 'bodacc_first_opening_announcement_id': first.get('announcement_id', ''), 'bodacc_first_opening_type': first.get('event_type', ''), 'bodacc_history_status': 'before_2024_not_checked', 'bodacc_followup_status': 'publication_through_2025_with_lag_buffer' if end_text <= '2025-01-01' else 'requires_2026_publications'}

def build_unified_observations_build(latest_files: list[Path], periods_file: Path, events_file: Path, output: Path) -> dict:
    periods = build_unified_observations_load_periods(periods_file)
    events = build_unified_observations_load_events(events_file)
    output.parent.mkdir(parents=True, exist_ok=True)
    keys = set()
    counts = Counter()
    with gzip.open(output, 'wt', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=build_unified_observations_FIELDS)
        writer.writeheader()
        for latest in latest_files:
            with gzip.open(latest, 'rt', encoding='utf-8', newline='') as input_file:
                for account in csv.DictReader(input_file):
                    key = (account['siren'], account['forecast_date'])
                    if key in keys:
                        raise ValueError(f'Observation dupliquée : {key}')
                    keys.add(key)
                    context = build_unified_observations_sirene_at(periods.get(account['siren'], []), account['forecast_date'], account['activity_code'])
                    outcome = build_unified_observations_bodacc_at(events.get(account['siren'], []), account['forecast_date'])
                    writer.writerow({**account, **context, **outcome, 'split': build_preliminary_dataset_split_for_siren(account['siren'])})
                    counts['observations'] += 1
                    counts[f"forecast_{account['forecast_date']}"] += 1
                    counts[f"sirene_{context['sirene_join_status']}"] += 1
                    counts[f"bodacc_opening_{outcome['bodacc_opening_12m_observed']}"] += 1
                    if context['sirene_join_status'] == 'matched':
                        counts[f"sector_{context['sirene_sector_agreement']}"] += 1
    result = {'built_at_utc': datetime.now(timezone.utc).isoformat(), 'grain': 'siren_forecast_date', 'latest_files': [str(path.resolve()) for path in latest_files], 'sirene_periods': str(periods_file.resolve()), 'bodacc_events': str(events_file.resolve()), 'counts': dict(counts)}
    output.with_suffix(output.suffix + '.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result
