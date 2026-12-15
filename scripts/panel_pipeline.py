#!/usr/bin/env python3
"""Construit un CSV entreprise–année pour les secteurs NAF 43, 47 et 56."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import bodacc
import inpi
import multisector
import panel
import sector
import sirene

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / 'data/multisector/study_panel.csv'


def combine_bodacc(sources: list[Path], output: Path) -> int:
    """Fusionne les millésimes déjà téléchargés, une seule entête."""
    if not sources:
        raise ValueError('Fournir au moins une source BODACC')
    total = 0
    with gzip.open(output, 'wt', encoding='utf-8', newline='') as target:
        writer = csv.DictWriter(target, fieldnames=bodacc.extract_bodacc_collective_FIELDS)
        writer.writeheader()
        for source in sources:
            with gzip.open(source, 'rt', encoding='utf-8', newline='') as stream:
                reader = csv.DictReader(stream)
                if tuple(reader.fieldnames or ()) != bodacc.extract_bodacc_collective_FIELDS:
                    raise ValueError(f'Schéma BODACC inattendu : {source}')
                for row in reader:
                    writer.writerow(row)
                    total += 1
    return total


def build(archive: Path, bodacc_sources: list[Path], sirene_source: Path,
          output: Path = DEFAULT_OUTPUT, first_year: int = 2020,
          last_year: int = 2025) -> dict:
    for path in (archive, sirene_source, *bodacc_sources):
        if not path.is_file():
            raise FileNotFoundError(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='panel_build_', dir=output.parent) as temp:
        work = Path(temp)
        index = work / 'inpi_sector_index.csv.gz'
        print('[INPI] Indexation des bilans saisis', flush=True)
        sector.index_inpi_sectors_index_archive(archive, index)
        sirens = {}
        for naf in multisector.SECTORS:
            cohort = work / f'cohort_{naf}.csv'
            sector.build_inpi_sector_cohort_build(index, naf, cohort)
            sirens[naf] = inpi.extract_sector_accounts_load_sirens(cohort)
        union_cohort = work / 'cohort_all.csv'
        with union_cohort.open('w', encoding='utf-8', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['siren'])
            writer.writerows((siren,) for siren in sorted(set().union(*sirens.values())))
        print('[INPI] Extraction des trois secteurs', flush=True)
        accounts, scan_info = multisector.scan_statements(archive, sirens, work)
        periods = work / 'sirene_periods.csv.gz'
        print('[Sirene] Historique des entreprises', flush=True)
        sirene_info = sirene.extract_sirene_sector_extract(
            union_cohort, periods, str(sirene_source))
        raw_bodacc = work / 'bodacc_all.csv.gz'
        print('[BODACC] Fusion et qualification des ouvertures', flush=True)
        bodacc_rows = combine_bodacc(bodacc_sources, raw_bodacc)
        events = work / 'opening_events.csv.gz'
        bodacc_info = bodacc.filter_to_file(union_cohort, raw_bodacc, events)
        print('[CSV] Construction du panneau entreprise–année', flush=True)
        counts = panel.build(accounts, periods, events, output, first_year, last_year)
    result = {
        'built_at_utc': datetime.now(timezone.utc).isoformat(),
        'archive': str(archive.resolve()),
        'bodacc_sources': [str(path.resolve()) for path in bodacc_sources],
        'bodacc_raw_rows': bodacc_rows,
        'sirene_source': str(sirene_source.resolve()),
        'first_year': first_year,
        'last_year': last_year,
        'label_rule': 'first_observed_opening_redressement_or_liquidation_judgment_in_N',
        'balance_years': 'N-3,N-2,N-1',
        'filing_cutoff': 'filing_date before January 1 of N+1',
        'sectors': list(multisector.SECTORS),
        'scan': scan_info,
        'sirene': sirene_info,
        'bodacc': bodacc_info,
        'counts': {f'{naf}_{year}': {'rows': values[0], 'positives': values[1],
                                    'complete_three_balances': values[2]}
                   for (naf, year), values in counts.items()},
    }
    output.with_suffix(output.suffix + '.json').write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return result
