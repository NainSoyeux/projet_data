#!/usr/bin/env python3
"""Construit les secteurs NAF 43, 47 et 56 dans une base DuckDB unique."""

from __future__ import annotations

import argparse
from pathlib import Path

import bodacc
import database
import inpi
import observations
import sector
import sirene

ROOT = Path(__file__).resolve().parent.parent
SELECTION = ROOT / 'data/sector_selection'
DATA = ROOT / 'data/sector_43'
DATABASE = ROOT / 'data/multisector/multisector.duckdb'
STAGES = ('selection', 'inpi', 'bodacc', 'sirene', 'observations', 'database')


def build(archive: Path, sirene_source: str | None, start_at: str, compact: bool,
          bodacc_source: Path | None = None, naf2: str = '43') -> None:
    if not archive.is_file():
        raise FileNotFoundError(archive)
    if naf2 not in ('43', '47', '56'):
        raise ValueError(f'Secteur non pris en charge : {naf2}')
    data_dir = DATA if naf2 == '43' else ROOT / f'data/sector_{naf2}'
    selection_dir = SELECTION if naf2 == '43' else ROOT / f'data/sector_selection_{naf2}'
    cohort = selection_dir / f'inpi_naf{naf2}_sirens.csv'
    database_path = DATABASE
    data_dir.mkdir(parents=True, exist_ok=True)
    steps = {
        'selection': lambda: sector.prepare(archive, selection_dir, bodacc_source, naf2),
        'inpi': lambda: inpi.extract_with_manifest(
            archive, cohort, data_dir,
        ),
        'bodacc': lambda: bodacc.filter_to_file(
            cohort,
            selection_dir / 'bodacc_collective_2024_2025.csv.gz',
            data_dir / 'events_2024_2025.csv.gz',
        ),
        'sirene': lambda: sirene.extract_sirene_sector_extract(
            cohort, data_dir / 'sirene_periods.csv.gz',
            sirene_source or sirene.extract_sirene_sector_SOURCE_URL,
        ),
        'observations': lambda: observations.build_unified_observations_build(
            [observations.select_latest_to_file(data_dir, f'{year}-01-01', naf2) for year in (2024, 2025)],
            data_dir / 'sirene_periods.csv.gz', data_dir / 'events_2024_2025.csv.gz',
            data_dir / 'observations_unified_2024_2025.csv.gz',
        ),
        'database': lambda: database.materialize_sector_database_build(
            data_dir, database_path, selection_dir, naf2, archive),
    }
    for stage in STAGES[STAGES.index(start_at):]:
        print(f'[{stage}]', flush=True)
        steps[stage]()
    if compact:
        removed, size = database.materialize_sector_database_compact(data_dir, database_path, selection_dir, naf2)
        print(f'Supprimé {removed} extraits régénérables ({size / 1024**2:.1f} Mio)')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    rebuild = commands.add_parser('build')
    rebuild.add_argument('--archive', type=Path, required=True)
    rebuild.add_argument('--sector', choices=('43', '47', '56'), default='43')
    rebuild.add_argument('--sirene-source')
    rebuild.add_argument('--bodacc-source', type=Path,
                         help='Extrait BODACC CSV gzip figé, au format produit par la phase de sélection')
    rebuild.add_argument('--start-at', choices=STAGES, default='selection')
    rebuild.add_argument('--keep-intermediate', action='store_true')
    status_parser = commands.add_parser('status')
    status_parser.add_argument('--sector', choices=('43', '47', '56'), default='43')
    args = parser.parse_args()
    if args.command == 'status':
        for name, count in database.status(DATABASE, args.sector).items():
            print(f'{name}: {count:,}')
        return
    archive = args.archive.resolve()
    source = args.sirene_source
    if source and Path(source).exists():
        source = str(Path(source).resolve())
    build(archive, source, args.start_at, not args.keep_intermediate,
          args.bodacc_source.resolve() if args.bodacc_source else None, args.sector)


if __name__ == '__main__':
    main()
