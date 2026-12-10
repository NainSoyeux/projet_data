"""Construit les tables sectorielles dans une seule base DuckDB."""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import multisector

TABLES = ('observations', 'account_history', 'opening_events')
INPUTS = {
    'observations': 'observations_unified_2024_2025.csv.gz',
    'accounts': 'financial_features_light.csv.gz',
    'events': 'events_2024_2025.csv.gz',
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    opener = gzip.open if path.suffix == '.gz' else Path.open
    with opener(path, 'rb') as file:
        for chunk in iter(lambda: file.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def materialize_sector_database_build(data_dir: Path, output: Path,
                                      selection_dir: Path, sector: str,
                                      archive: Path) -> dict:
    """Remplace atomiquement les lignes et la table financière d'un secteur."""
    if sector not in multisector.SECTORS:
        raise ValueError(f'Secteur non pris en charge : {sector}')
    if not archive.is_file():
        raise FileNotFoundError(archive)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='financial_', dir=output.parent) as temp_dir:
        with duckdb.connect(str(output)) as db:
            db.execute('BEGIN TRANSACTION')
            try:
                for name, filename in INPUTS.items():
                    db.execute(f'CREATE TEMP TABLE source_{name} AS SELECT * FROM read_csv_auto(?, all_varchar=true)',
                               [str(data_dir / filename)])
                db.execute("""
                    CREATE TEMP TABLE stage_observations AS SELECT
                        siren, CAST(forecast_date AS DATE) forecast_date, split, account_id,
                        CAST(closing_date AS DATE) closing_date,
                        CAST(filing_date AS DATE) filing_date,
                        sirene_activity_code activity_code,
                        sirene_legal_category legal_category,
                        CAST(total_assets_net AS BIGINT) total_assets_net,
                        CAST(equity AS BIGINT) equity,
                        CAST(total_liabilities_and_equity AS BIGINT) total_liabilities_and_equity,
                        CAST(operating_products AS BIGINT) operating_products,
                        CAST(operating_expenses AS BIGINT) operating_expenses,
                        CAST(operating_result AS BIGINT) operating_result,
                        CAST(net_result AS BIGINT) net_result,
                        CAST(bodacc_opening_12m_observed AS BOOLEAN) opening_12m_observed,
                        TRY_CAST(bodacc_first_opening_judgment_date AS DATE) first_opening_judgment_date,
                        TRY_CAST(bodacc_first_opening_publication_date AS DATE) first_opening_publication_date,
                        NULLIF(bodacc_first_opening_announcement_id, '') first_opening_announcement_id,
                        bodacc_followup_status followup_status
                    FROM source_observations
                    WHERE same_filing_date_count='1'
                      AND missing_feature_count='0' AND invalid_feature_count='0'
                      AND currency_code='EUR' AND bodacc_prior_opening_observed='0'
                      AND sirene_join_status='matched' AND sirene_sector_agreement='same_naf2'
                      AND sirene_administrative_status='A' AND sirene_legal_category <> '1000'
                      AND TRY_CAST(closing_date AS DATE) IS NOT NULL
                      AND TRY_CAST(filing_date AS DATE) IS NOT NULL
                      AND closing_date <= filing_date AND filing_date <= forecast_date
                """)
                db.execute("""
                    CREATE TEMP TABLE stage_account_history AS SELECT
                        f.siren, o.forecast_date, f.account_id,
                        CAST(f.closing_date AS DATE) closing_date,
                        CAST(f.filing_date AS DATE) filing_date, f.balance_type,
                        CAST(f.total_assets_net AS BIGINT) total_assets_net,
                        CAST(f.equity AS BIGINT) equity,
                        CAST(f.total_liabilities_and_equity AS BIGINT) total_liabilities_and_equity,
                        CAST(f.operating_products AS BIGINT) operating_products,
                        CAST(f.operating_expenses AS BIGINT) operating_expenses,
                        CAST(f.operating_result AS BIGINT) operating_result,
                        CAST(f.net_result AS BIGINT) net_result
                    FROM source_accounts f
                    JOIN stage_observations o ON o.siren=f.siren
                    WHERE f.balance_type IN ('C','S') AND f.currency_code='EUR'
                      AND f.missing_feature_count='0' AND f.invalid_feature_count='0'
                      AND TRY_CAST(f.closing_date AS DATE) IS NOT NULL
                      AND TRY_CAST(f.filing_date AS DATE) IS NOT NULL
                      AND f.closing_date <= f.filing_date
                      AND TRY_CAST(f.filing_date AS DATE) <= o.forecast_date
                """)
                db.execute("""
                    CREATE TEMP TABLE stage_opening_events AS SELECT
                        e.siren, e.announcement_id, e.event_type,
                        CAST(e.judgment_date AS DATE) judgment_date,
                        CAST(e.publication_date AS DATE) publication_date
                    FROM source_events e
                    WHERE e.event_type IN ('opening_redressement','opening_liquidation')
                      AND TRY_CAST(e.judgment_date AS DATE) IS NOT NULL
                      AND TRY_CAST(e.publication_date AS DATE) IS NOT NULL
                      AND EXISTS (SELECT 1 FROM stage_observations o WHERE o.siren=e.siren)
                """)
                counts = {name: db.execute(f'SELECT COUNT(*) FROM stage_{name}').fetchone()[0]
                          for name in TABLES}
                if not counts['observations'] or not counts['account_history']:
                    raise ValueError('Base nettoyée vide ou sans historique financier')
                for name, key in (
                    ('observations', '(siren, forecast_date)'),
                    ('account_history', '(siren, forecast_date, account_id)'),
                    ('opening_events', 'announcement_id'),
                ):
                    unique = db.execute(f'SELECT COUNT(DISTINCT {key}) FROM stage_{name}').fetchone()[0]
                    if unique != counts[name]:
                        raise ValueError(f'Clé dupliquée dans {name}')
                missing = db.execute("""SELECT COUNT(*) FROM stage_observations o WHERE NOT EXISTS
                    (SELECT 1 FROM stage_account_history a WHERE a.siren=o.siren
                     AND a.forecast_date=o.forecast_date AND a.account_id=o.account_id)""").fetchone()[0]
                if missing:
                    raise ValueError(f'{missing} observations sans compte historique')

                for name in TABLES:
                    db.execute(f"CREATE TABLE IF NOT EXISTS {name} AS SELECT '{sector}' AS sector, * FROM stage_{name} WHERE false")
                    db.execute(f'DELETE FROM {name} WHERE sector = ?', [sector])
                    db.execute(f"INSERT INTO {name} SELECT '{sector}' AS sector, * FROM stage_{name}")

                sirens = {row[0] for row in db.execute('SELECT DISTINCT siren FROM stage_observations').fetchall()}
                paths, scan = multisector.scan_statements(
                    archive, {sector: sirens}, Path(temp_dir),
                )
                fields_sql = ',\n'.join(
                    f'TRY_CAST("{field}" AS BIGINT) AS "{field}"'
                    for field in multisector.financial_fields()
                )
                table = f'financial_statements_{sector}'
                db.execute(f'DROP TABLE IF EXISTS {table}')
                db.execute(f'''CREATE TABLE {table} AS SELECT
                    siren, account_id, TRY_CAST(closing_date AS DATE) AS closing_date,
                    TRY_CAST(filing_date AS DATE) AS filing_date, activity_code,
                    balance_type, currency_code, archive_member, num_chrono,
                    TRY_CAST(source_posts_json AS JSON) AS source_posts,
                    {fields_sql}
                    FROM read_csv_auto(?, all_varchar=true)
                    ORDER BY siren, closing_date, filing_date, account_id''', [str(paths[sector])])
                statements = db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                absent = db.execute(f'''SELECT COUNT(*) FROM observations o
                    WHERE o.sector=? AND NOT EXISTS (
                        SELECT 1 FROM {table} f
                        WHERE f.siren=o.siren AND f.account_id=o.account_id)''', [sector]).fetchone()[0]
                if absent:
                    raise ValueError(f'{absent} observations {sector} sans état financier source')
                db.execute('COMMIT')
            except Exception:
                db.execute('ROLLBACK')
                raise

    inpi_run = read_manifest(data_dir / 'inpi_extraction_run.json')
    bodacc_run = read_manifest(selection_dir / 'bodacc_collective_2024_2025.csv.gz.json')
    sirene_run = read_manifest(data_dir / 'sirene_periods.csv.gz.json')
    labels = []
    with duckdb.connect(str(output), read_only=True) as db:
        labels = db.execute("""SELECT CAST(forecast_date AS VARCHAR), COUNT(*),
            COUNT(*) FILTER (WHERE opening_12m_observed)
            FROM observations WHERE sector=? GROUP BY 1 ORDER BY 1""", [sector]).fetchall()
    manifest_path = output.with_suffix(output.suffix + '.json')
    result = read_manifest(manifest_path)
    result.pop('source_databases', None)
    result.pop('source_database_sha256', None)
    result.setdefault('sectors', {})[sector] = {
        'built_at_utc': datetime.now(timezone.utc).isoformat(),
        'tables': {**counts, f'financial_statements_{sector}': statements},
        'labels_by_forecast_date': labels,
        'input_content_sha256': {name: sha256_file(data_dir / filename)
                                 for name, filename in INPUTS.items()},
        'source_fingerprints': {
            'inpi_archive_sha256': inpi_run.get('archive_sha256'),
            'bodacc_extract_sha256': bodacc_run.get('source_sha256') or bodacc_run.get('output_sha256'),
            'sirene_source_sha256_local': sirene_run.get('source_sha256_local'),
            'sirene_source_sha1_published': sirene_run.get('source_sha1_published'),
            'sirene_extract_sha256': sirene_run.get('output_sha256'),
        },
    }
    result['database'] = str(output.resolve())
    result['mapping_sha256'] = multisector.sha256_file(multisector.MAPPING_PATH)
    result['archive_sha256'] = multisector.sha256_file(archive)
    with duckdb.connect(str(output), read_only=True) as db:
        result['tables'] = {name: db.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                            for name in TABLES + tuple(f'financial_statements_{s}' for s in multisector.SECTORS)
                            if name in {row[0] for row in db.execute('SHOW TABLES').fetchall()}}
    manifest_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result


def materialize_sector_database_compact(data_dir: Path, database: Path,
                                        selection_dir: Path, sector: str) -> tuple[int, int]:
    with duckdb.connect(str(database), read_only=True) as db:
        if not db.execute('SELECT COUNT(*) FROM observations WHERE sector=?', [sector]).fetchone()[0]:
            raise ValueError('Base nettoyée vide : conservation des extraits')
    files = list(data_dir.glob('*.csv.gz')) + list(data_dir.glob('*.csv.gz.json'))
    files += [data_dir / 'inpi_extraction_run.json']
    files += list(selection_dir.glob('*.csv*')) + list(selection_dir.glob('*.json'))
    removed = bytes_freed = 0
    for path in dict.fromkeys(files):
        if not path.exists():
            continue
        bytes_freed += path.stat().st_size
        path.unlink()
        removed += 1
    if selection_dir.exists() and not any(selection_dir.iterdir()):
        selection_dir.rmdir()
    return removed, bytes_freed


def status(path: Path, sector: str | None = None) -> dict[str, int]:
    if not path.is_file():
        raise FileNotFoundError(path)
    with duckdb.connect(str(path), read_only=True) as db:
        tables = {row[0] for row in db.execute('SHOW TABLES').fetchall()}
        if sector is None:
            return {name: db.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                    for name in sorted(tables)}
        return {
            **{name: db.execute(f'SELECT COUNT(*) FROM {name} WHERE sector=?', [sector]).fetchone()[0]
               for name in TABLES if name in tables},
            **{f'financial_statements_{sector}': db.execute(
                f'SELECT COUNT(*) FROM financial_statements_{sector}').fetchone()[0]
               if f'financial_statements_{sector}' in tables else 0},
        }
