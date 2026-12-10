"""Jeu entreprise–année : bilans N−3 à N−1 et première ouverture en N."""

from __future__ import annotations

import csv
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import duckdb

from multisector import SECTORS, financial_fields


def build(accounts: dict[str, Path], sirene_periods: Path, opening_events: Path,
          output: Path, first_year: int, last_year: int) -> dict[tuple[str, int], tuple[int, int, int]]:
    """Écrit un CSV unique, avec les mêmes trois exercices pour chaque année N."""
    if first_year > last_year or first_year < 2020:
        raise ValueError('Intervalle d’années cible invalide')
    if set(accounts) != set(SECTORS):
        raise ValueError(f'Fournir les comptes des secteurs {SECTORS}')
    for path in (*accounts.values(), sirene_periods, opening_events):
        if not path.is_file():
            raise FileNotFoundError(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = financial_fields()
    year_columns = ('account_id', 'closing_date', 'filing_date', 'balance_type', *fields)
    financial_select = ', '.join(f'TRY_CAST("{field}" AS BIGINT) AS "{field}"' for field in fields)
    needed_columns = ('siren', 'account_id', 'closing_date', 'filing_date',
                      'balance_type', 'currency_code', *fields)
    source_columns = ', '.join(f'"{column}"' for column in needed_columns)
    panel_columns = ',\n'.join(
        f'a{lag}."{column}" AS "{column}_n_{lag}"'
        for lag in (1, 2, 3) for column in year_columns
    )
    source_sql = ' UNION ALL '.join(
        f"SELECT '{sector}' AS sector, {source_columns} FROM read_csv_auto(?, all_varchar=true)"
        for sector in SECTORS
    )
    with duckdb.connect() as db:
        db.execute(f'CREATE TEMP TABLE source_accounts AS {source_sql}',
                   [str(accounts[sector]) for sector in SECTORS])
        db.execute(f'''CREATE TEMP TABLE accounts AS SELECT
            sector, siren, account_id,
            TRY_CAST(closing_date AS DATE) AS closing_date,
            TRY_CAST(filing_date AS DATE) AS filing_date,
            balance_type, currency_code, {financial_select}
            FROM source_accounts''')
        db.execute('DROP TABLE source_accounts')
        db.execute('''CREATE TEMP TABLE periods AS SELECT
            siren, TRY_CAST(period_start AS DATE) AS period_start,
            TRY_CAST(period_end AS DATE) AS period_end,
            administrative_status, legal_category, activity_code
            FROM read_csv_auto(?, all_varchar=true)''', [str(sirene_periods)])
        db.execute('''CREATE TEMP TABLE first_events AS SELECT
            siren, MIN(TRY_CAST(judgment_date AS DATE)) AS first_judgment_date
            FROM read_csv_auto(?, all_varchar=true)
            WHERE event_type IN ('opening_redressement', 'opening_liquidation')
              AND TRY_CAST(judgment_date AS DATE) IS NOT NULL
              AND TRY_CAST(publication_date AS DATE) IS NOT NULL
              AND TRY_CAST(judgment_date AS DATE) <= TRY_CAST(publication_date AS DATE)
            GROUP BY siren''', [str(opening_events)])
        db.execute(f'''CREATE TEMP TABLE study_panel AS
            WITH valid_accounts AS (
                SELECT *, year(closing_date) AS exercise_year
                FROM accounts
                WHERE closing_date IS NOT NULL AND filing_date IS NOT NULL
                  AND closing_date <= filing_date
                  AND balance_type IN ('C', 'S') AND currency_code = 'EUR'
            ),
            candidates AS (
                SELECT DISTINCT sector, siren, year_value AS target_year
                FROM (SELECT DISTINCT sector, siren FROM valid_accounts)
                CROSS JOIN range({first_year}, {last_year + 1}) AS years(year_value)
            ),
            sirene_matches AS (
                SELECT c.*, p.administrative_status, p.legal_category,
                       count(*) OVER (PARTITION BY c.sector, c.siren, c.target_year) AS matching_periods
                FROM candidates c
                JOIN periods p ON p.siren = c.siren
                    AND p.period_start <= make_date(c.target_year, 1, 1)
                    AND (p.period_end IS NULL OR p.period_end >= make_date(c.target_year, 1, 1))
                    AND left(p.activity_code, 2) = c.sector
            ),
            eligible AS (
                SELECT s.sector, s.siren, s.target_year, f.first_judgment_date
                FROM sirene_matches s
                LEFT JOIN first_events f USING (siren)
                WHERE s.matching_periods = 1
                  AND s.administrative_status = 'A'
                  AND s.legal_category <> '1000'
                  AND (f.first_judgment_date IS NULL
                       OR f.first_judgment_date >= make_date(s.target_year, 1, 1))
            ),
            joined AS (
                SELECT e.*,
                       a1.account_id AS account_1,
                       a2.account_id AS account_2,
                       a3.account_id AS account_3,
                       {panel_columns}
                FROM eligible e
                LEFT JOIN LATERAL (
                    SELECT * FROM valid_accounts a WHERE a.sector=e.sector AND a.siren=e.siren
                      AND a.exercise_year=e.target_year-1
                      AND a.filing_date < make_date(e.target_year+1, 1, 1)
                    ORDER BY a.filing_date DESC, a.closing_date DESC, a.account_id DESC LIMIT 1
                ) a1 ON true
                LEFT JOIN LATERAL (
                    SELECT * FROM valid_accounts a WHERE a.sector=e.sector AND a.siren=e.siren
                      AND a.exercise_year=e.target_year-2
                      AND a.filing_date < make_date(e.target_year+1, 1, 1)
                    ORDER BY a.filing_date DESC, a.closing_date DESC, a.account_id DESC LIMIT 1
                ) a2 ON true
                LEFT JOIN LATERAL (
                    SELECT * FROM valid_accounts a WHERE a.sector=e.sector AND a.siren=e.siren
                      AND a.exercise_year=e.target_year-3
                      AND a.filing_date < make_date(e.target_year+1, 1, 1)
                    ORDER BY a.filing_date DESC, a.closing_date DESC, a.account_id DESC LIMIT 1
                ) a3 ON true
            )
            SELECT sector, siren, target_year,
                   CASE WHEN hash('panel_v1|' || siren) % 10000 < 7000 THEN 'train'
                        WHEN hash('panel_v1|' || siren) % 10000 < 8500 THEN 'validation'
                        ELSE 'test' END AS split,
                   CASE WHEN first_judgment_date >= make_date(target_year, 1, 1)
                             AND first_judgment_date < make_date(target_year+1, 1, 1)
                        THEN 1 ELSE 0 END AS first_opening_observed_n,
                   CAST(account_1 IS NOT NULL AS INTEGER)
                    + CAST(account_2 IS NOT NULL AS INTEGER)
                    + CAST(account_3 IS NOT NULL AS INTEGER) AS available_balances,
                   CAST(account_1 IS NOT NULL AND account_2 IS NOT NULL
                        AND account_3 IS NOT NULL AS INTEGER) AS has_three_balances,
                   * EXCLUDE (sector, siren, target_year, first_judgment_date,
                              account_1, account_2, account_3)
            FROM joined
            WHERE account_1 IS NOT NULL AND account_2 IS NOT NULL AND account_3 IS NOT NULL
        ''')
        duplicates = db.execute('''SELECT COUNT(*) -
            COUNT(DISTINCT (sector, siren, target_year)) FROM study_panel''').fetchone()[0]
        if duplicates:
            raise ValueError(f'{duplicates} observations entreprise–année dupliquées')
        incomplete = db.execute('''SELECT COUNT(*) FROM study_panel
            WHERE available_balances <> 3 OR has_three_balances <> 1
               OR account_id_n_1 IS NULL OR account_id_n_2 IS NULL
               OR account_id_n_3 IS NULL''').fetchone()[0]
        if incomplete:
            raise ValueError(f'{incomplete} observations sans trois bilans')
        results = db.execute('''SELECT sector, target_year, COUNT(*),
            SUM(first_opening_observed_n), SUM(has_three_balances)
            FROM study_panel GROUP BY sector, target_year
            ORDER BY sector, target_year''').fetchall()
        if not results:
            raise ValueError('Jeu entreprise–année vide')
        with NamedTemporaryFile('w', dir=output.parent, suffix='.csv',
                                prefix='study_panel_', delete=False) as file:
            temporary = Path(file.name)
        try:
            quoted = "'" + str(temporary).replace("'", "''") + "'"
            db.execute(f'''COPY (SELECT * FROM study_panel
                ORDER BY sector, target_year, siren) TO {quoted}
                (HEADER, DELIMITER ',')''')
            with temporary.open('r', encoding='utf-8', newline='') as file:
                reader = csv.reader(file)
                header = next(reader, [])
                count = sum(1 for _ in reader)
            if count != sum(row[2] for row in results) or len(header) < 240:
                raise ValueError('Export CSV incomplet')
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)
        return {(sector, year): (count, positives, complete)
                for sector, year, count, positives, complete in results}
