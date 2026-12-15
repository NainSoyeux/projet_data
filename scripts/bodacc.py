"""Bodacc : préparation du jeu sectoriel."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen



build_events_MONTHS = {'janvier': 1, 'fevrier': 2, 'mars': 3, 'avril': 4, 'mai': 5, 'juin': 6, 'juillet': 7, 'aout': 8, 'septembre': 9, 'octobre': 10, 'novembre': 11, 'decembre': 12}

build_events_TARGET_TYPES = {'opening_redressement', 'opening_liquidation'}

build_events_FIELDS = ('siren', 'announcement_id', 'event_type', 'judgment_date', 'publication_date', 'judgment_family', 'judgment_nature', 'is_rectification', 'rectifies_announcement_id', 'original_publication_date', 'source_announcement_ids', 'is_first_observed_target', 'first_status', 'review_reason')

def build_events_normalized(value: str | None) -> str:
    text = unicodedata.normalize('NFKD', value or '')
    text = ''.join((char for char in text if not unicodedata.combining(char)))
    return re.sub('\\s+', ' ', text.replace('’', "'").lower()).strip()

def build_events_parse_judgment_date(value: str | None) -> str:
    if not value:
        return ''
    value = build_events_normalized(value)
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    match = re.fullmatch('(\\d{1,2})(?:er)?\\s+([a-z]+)\\s+(\\d{4})', value)
    if match and match.group(2) in build_events_MONTHS:
        try:
            return date(int(match.group(3)), build_events_MONTHS[match.group(2)], int(match.group(1))).isoformat()
        except ValueError:
            return ''
    match = re.fullmatch('(\\d{1,2})/(\\d{1,2})/(\\d{4})', value)
    if match:
        try:
            return date(int(match.group(3)), int(match.group(2)), int(match.group(1))).isoformat()
        except ValueError:
            return ''
    return ''

def build_events_classify(family: str | None, nature: str | None) -> str:
    (family, nature) = (build_events_normalized(family), build_events_normalized(nature))
    if family == "jugement d'ouverture":
        if 'redressement judiciaire' in nature:
            return 'opening_redressement'
        if 'liquidation judiciaire' in nature:
            return 'opening_liquidation'
        if 'sauvegarde' in nature:
            return 'opening_sauvegarde'
        return 'opening_other'
    if 'conversion' in nature:
        return 'conversion'
    if 'cloture' in family or 'cloture' in nature:
        return 'closure'
    if 'reprise' in nature:
        return 'reopening'
    if family == 'avis de depot' or nature.startswith('depot ') or nature.startswith('liste des creances'):
        return 'deposit'
    if 'fin a la procedure' in nature:
        return 'procedure_end'
    return 'other'

def build_events_previous_key(record: dict) -> tuple[str, str, str] | None:
    raw = record.get('parutionavisprecedent')
    if not raw:
        return None
    previous = json.loads(raw) if isinstance(raw, str) else raw
    publication = build_events_normalized(previous.get('nomPublication', ''))
    letter = publication.removeprefix('bodacc ').upper()
    parution = str(previous.get('numeroParution') or '')
    number = str(previous.get('numeroAnnonce') or '')
    if letter and parution and number:
        return (letter, parution, number)
    return None

def build_events_build_events(source: dict) -> list[dict]:
    output = []
    for (siren, company) in source['societes'].items():
        if not re.fullmatch('\\d{9}', siren):
            raise ValueError(f'SIREN invalide : {siren}')
        announcements = company['bodacc']['annonces']
        by_id = {}
        for record in announcements:
            identifier = record['id']
            if identifier in by_id and by_id[identifier] != record:
                raise ValueError(f'Annonce contradictoire : {identifier}')
            by_id[identifier] = record
        index = {(str(r.get('publicationavis') or ''), str(r.get('parution') or ''), str(r.get('numeroannonce') or '')): r for r in by_id.values()}
        superseded = set()
        for record in by_id.values():
            if 'rectificatif' not in build_events_normalized(record.get('typeavis_lib')):
                continue
            previous = index.get(build_events_previous_key(record))
            if previous and previous['id'] != record['id']:
                superseded.add(previous['id'])
        company_rows = []
        for record in by_id.values():
            if record['id'] in superseded or not record.get('jugement_nature'):
                continue
            if record.get('type_personne') not in ('pm', None):
                continue
            is_rectification = 'rectificatif' in build_events_normalized(record.get('typeavis_lib'))
            previous = index.get(build_events_previous_key(record)) if is_rectification else None
            judgment_date = build_events_parse_judgment_date(record.get('jugement_date_brute'))
            publication_date = record.get('dateparution') or ''
            event_type = build_events_classify(record.get('jugement_famille'), record.get('jugement_nature'))
            reasons = []
            if not judgment_date:
                reasons.append('judgment_date_unparsed')
            if judgment_date and publication_date and (judgment_date > publication_date):
                reasons.append('judgment_after_publication')
            if is_rectification and (not previous):
                reasons.append('rectification_unlinked')
            if event_type in ('opening_other', 'other'):
                reasons.append('classification_review')
            row = {'siren': siren, 'announcement_id': record['id'], 'event_type': event_type, 'judgment_date': judgment_date, 'publication_date': publication_date, 'judgment_family': record.get('jugement_famille') or '', 'judgment_nature': record.get('jugement_nature') or '', 'is_rectification': is_rectification, 'rectifies_announcement_id': previous['id'] if previous else '', 'original_publication_date': previous.get('dateparution') if previous else '', 'source_announcement_ids': '|'.join([previous['id'], record['id']]) if previous else record['id'], 'is_first_observed_target': False, 'first_status': '', 'review_reason': '|'.join(reasons)}
            company_rows.append(row)
        target_rows = [r for r in company_rows if r['event_type'] in build_events_TARGET_TYPES and r['judgment_date']]
        target_rows.sort(key=lambda r: (r['judgment_date'], r['publication_date'], r['announcement_id']))
        for (index_target, row) in enumerate(target_rows):
            row['is_first_observed_target'] = index_target == 0
            row['first_status'] = 'first_observed_history_unverified' if index_target == 0 else 'subsequent_observed'
        output.extend(company_rows)
    output.sort(key=lambda r: (r['siren'], r['judgment_date'], r['announcement_id']))
    return output

extract_bodacc_collective_BASE = 'https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/exports/csv'

extract_bodacc_collective_SOURCE_COLUMNS = 'id,publicationavis,parution,numeroannonce,dateparution,typeavis_lib,familleavis,registre,listepersonnes,jugement,parutionavisprecedent'

extract_bodacc_collective_FIELDS = ('siren', 'announcement_id', 'publication_date', 'judgment_date', 'event_type', 'judgment_family', 'judgment_nature', 'publicationavis', 'parution', 'numeroannonce', 'typeavis_lib', 'type_personne', 'parutionavisprecedent')

extract_bodacc_collective_SIREN_RE = re.compile('(?<!\\d)(\\d{9})(?!\\d)')

def extract_bodacc_collective_parse_row(row: dict) -> dict | None:
    match = extract_bodacc_collective_SIREN_RE.search(row.get('registre') or '')
    if not match:
        return None
    judgment = json.loads(row['jugement']) if row.get('jugement') else {}
    if not judgment:
        return None
    people = json.loads(row['listepersonnes']) if row.get('listepersonnes') else {}
    person = people.get('personne') or {}
    if isinstance(person, list):
        person = person[0] if person else {}
    return {'siren': match.group(1), 'announcement_id': row['id'], 'publication_date': row.get('dateparution') or '', 'judgment_date': build_events_parse_judgment_date(judgment.get('date')), 'event_type': build_events_classify(judgment.get('famille'), judgment.get('nature')), 'judgment_family': judgment.get('famille') or '', 'judgment_nature': judgment.get('nature') or '', 'publicationavis': row.get('publicationavis') or '', 'parution': row.get('parution') or '', 'numeroannonce': row.get('numeroannonce') or '', 'typeavis_lib': row.get('typeavis_lib') or '', 'type_personne': person.get('typePersonne') or '', 'parutionavisprecedent': row.get('parutionavisprecedent') or ''}

def extract_bodacc_collective_extract(start: date, end: date, output: Path) -> dict:
    # Certains avis historiques contiennent un champ JSON supérieur à 128 Kio.
    csv.field_size_limit(16 * 1024 * 1024)
    where = f"familleavis='collective' AND dateparution >= '{start}' AND dateparution < '{end}'"
    url = extract_bodacc_collective_BASE + '?' + urlencode({'where': where, 'select': extract_bodacc_collective_SOURCE_COLUMNS})
    output.parent.mkdir(parents=True, exist_ok=True)
    raw_count = kept = missing_siren = 0
    temporary = output.with_suffix(output.suffix + '.part')
    temporary.unlink(missing_ok=True)
    try:
        with urlopen(Request(url, headers={'User-Agent': 'projet-data-sector/1.0', 'Accept-Encoding': 'identity'}), timeout=180) as response:
            with gzip.open(temporary, 'wt', encoding='utf-8', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=extract_bodacc_collective_FIELDS)
                writer.writeheader()
                for source_row in csv.DictReader(io.TextIOWrapper(response, encoding='utf-8-sig', newline=''), delimiter=';'):
                    raw_count += 1
                    row = extract_bodacc_collective_parse_row(source_row)
                    if row is None:
                        missing_siren += 1
                        continue
                    if row['type_personne'] not in ('pm', ''):
                        continue
                    writer.writerow(row)
                    kept += 1
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    digest = hashlib.sha256()
    with output.open('rb') as file:
        for chunk in iter(lambda : file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    result = {'extracted_at_utc': datetime.now(timezone.utc).isoformat(), 'source_url': url, 'start': start.isoformat(), 'end_exclusive': end.isoformat(), 'raw_rows': raw_count, 'rows_kept': kept, 'rows_without_siren_or_judgment': missing_siren, 'output_sha256': digest.hexdigest()}
    output.with_suffix(output.suffix + '.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return result

def filter_sector_bodacc_build(sirens: set[str], input_path: Path) -> tuple[list[dict], int]:
    grouped = defaultdict(list)
    with gzip.open(input_path, 'rt', encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            if row['siren'] not in sirens:
                continue
            grouped[row['siren']].append({'id': row['announcement_id'], 'publicationavis': row['publicationavis'], 'parution': row['parution'], 'numeroannonce': row['numeroannonce'], 'dateparution': row['publication_date'], 'typeavis_lib': row['typeavis_lib'], 'type_personne': row['type_personne'], 'jugement_famille': row['judgment_family'], 'jugement_nature': row['judgment_nature'], 'jugement_date_brute': row['judgment_date'], 'parutionavisprecedent': row['parutionavisprecedent']})
    source = {'societes': {siren: {'bodacc': {'annonces': records}} for (siren, records) in grouped.items()}}
    # Keep other notices only long enough to resolve rectifications. The
    # materialized event table contains target openings exclusively.
    events = build_events_build_events(source)
    openings = [row for row in events if row['event_type'] in build_events_TARGET_TYPES]
    return (openings, len({row['siren'] for row in openings}))


def filter_to_file(sirens_file: Path, raw: Path, output: Path) -> dict:
    from inpi import extract_sector_accounts_load_sirens, import_inpi_archive_sha256_file
    sirens = extract_sector_accounts_load_sirens(sirens_file)
    rows, sirens_with_events = filter_sector_bodacc_build(sirens, raw)
    output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(output, 'wt', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=build_events_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    result = {
        'built_at_utc': datetime.now(timezone.utc).isoformat(),
        'sirens_requested': len(sirens), 'sirens_with_events': sirens_with_events,
        'events': len(rows), 'input': str(raw.resolve()),
        'input_sha256': import_inpi_archive_sha256_file(raw),
    }
    output.with_suffix(output.suffix + '.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8',
    )
    return result
