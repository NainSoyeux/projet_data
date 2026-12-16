#!/usr/bin/env python3
"""Audit des dates de dépôt du panneau sur train et validation uniquement."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]


def audit(panel: Path, bodacc_glob: str) -> dict:
    with duckdb.connect() as db:
        db.execute("""CREATE TEMP TABLE eligible AS
            SELECT sector, siren, target_year, split, first_opening_observed_n,
                   TRY_CAST(filing_date_n_1 AS DATE) AS filing_n1,
                   TRY_CAST(filing_date_n_2 AS DATE) AS filing_n2,
                   TRY_CAST(filing_date_n_3 AS DATE) AS filing_n3
            FROM read_csv_auto(?, all_varchar=true)
            WHERE split IN ('train', 'validation')""", [str(panel)])
        db.execute("""CREATE TEMP TABLE first_events AS
            SELECT siren, MIN(TRY_CAST(judgment_date AS DATE)) AS judgment_date
            FROM read_csv_auto(?, all_varchar=true, union_by_name=true)
            WHERE event_type IN ('opening_redressement', 'opening_liquidation')
              AND TRY_CAST(judgment_date AS DATE) IS NOT NULL
              AND TRY_CAST(publication_date AS DATE) IS NOT NULL
              AND TRY_CAST(judgment_date AS DATE) <= TRY_CAST(publication_date AS DATE)
            GROUP BY siren""", [bodacc_glob])
        rows = db.execute("""SELECT sector, split, COUNT(*) AS observations,
                   SUM(CAST(first_opening_observed_n AS INT)) AS positives,
                   SUM(CAST(filing_n1 >= make_date(CAST(target_year AS INT), 1, 1) AS INT))
                       AS n1_deposited_in_n,
                   SUM(CAST(first_opening_observed_n = '1'
                            AND filing_n1 >= judgment_date AS INT))
                       AS positives_n1_not_before_judgment,
                   SUM(CAST(first_opening_observed_n = '1'
                            AND judgment_date IS NULL AS INT))
                       AS positives_without_matched_event
            FROM eligible LEFT JOIN first_events USING (siren)
            GROUP BY sector, split ORDER BY sector, split""").fetchall()
    names = ('sector', 'split', 'observations', 'positives', 'n1_deposited_in_n',
             'positives_n1_not_before_judgment', 'positives_without_matched_event')
    detail = [dict(zip(names, row)) for row in rows]
    totals = {name: sum(row[name] for row in detail) for name in names[2:]}
    return {'scope': 'train_and_validation_only', 'detail': detail, 'totals': totals,
            'interpretation': ('Public filing dates measure public availability, not the '
                               'date a bank may have received a statement.')}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel', type=Path, default=ROOT / 'data/multisector/study_panel.csv')
    parser.add_argument('--bodacc-glob', default=str(ROOT / 'data/sources/bodacc_collective_*.csv.gz'))
    args = parser.parse_args()
    print(json.dumps(audit(args.panel, args.bodacc_glob), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
