#!/usr/bin/env python3
"""Construit et inspecte le CSV entreprise–année N des secteurs 43, 47 et 56."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

import panel_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('build')
    build.add_argument('--archive', type=Path, required=True)
    build.add_argument('--bodacc-sources', type=Path, nargs='+', required=True)
    build.add_argument('--sirene-source', type=Path,
                       default=panel_pipeline.ROOT / 'data/sources/sirene_historique_20261201.parquet')
    build.add_argument('--output', type=Path, default=panel_pipeline.DEFAULT_OUTPUT)
    build.add_argument('--first-year', type=int, default=2020)
    build.add_argument('--last-year', type=int, default=2025)
    status = commands.add_parser('status')
    status.add_argument('--sector', choices=('43', '47', '56'))
    status.add_argument('--output', type=Path, default=panel_pipeline.DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.command == 'build':
        result = panel_pipeline.build(args.archive, args.bodacc_sources,
                                      args.sirene_source, args.output,
                                      args.first_year, args.last_year)
        for key, counts in result['counts'].items():
            print(f"{key}: {counts['rows']:,} lignes, {counts['positives']:,} positifs")
        return
    if not args.output.is_file():
        raise FileNotFoundError(args.output)
    with duckdb.connect() as db:
        rows = db.execute('''SELECT sector, target_year, COUNT(*) AS observations,
            SUM(first_opening_observed_n) AS positives,
            SUM(has_three_balances) AS trois_bilans
            FROM read_csv_auto(?, all_varchar=false)
            WHERE (? IS NULL OR sector = ?)
            GROUP BY sector, target_year ORDER BY sector, target_year''',
            [str(args.output), int(args.sector) if args.sector else None,
             int(args.sector) if args.sector else None]).fetchall()
    for naf, year, count, positives, complete in rows:
        print(f'{naf} {year}: {count:,} observations, {positives:,} positifs, '
              f'{complete:,} avec trois bilans')


if __name__ == '__main__':
    main()
