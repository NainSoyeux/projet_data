import csv
import gzip
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import duckdb
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import multisector
import panel
import panel_pipeline
import bodacc


def write_gzip(path, fields, rows):
    with gzip.open(path, 'wt', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class PanelTests(unittest.TestCase):
    def test_rolling_years_and_first_opening(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fields = ['siren', 'account_id', 'closing_date', 'filing_date',
                      'balance_type', 'currency_code', *multisector.financial_fields()]
            accounts = {}
            for sector in multisector.SECTORS:
                path = root / f'{sector}.csv.gz'
                rows = []
                if sector == '43':
                    for year in range(2020, 2025):
                        rows.append(dict(siren='123456789', account_id=f'{year}',
                                         closing_date=f'{year}-12-31',
                                         filing_date=f'{year+1}-06-01',
                                         balance_type='S', currency_code='EUR'))
                    rows.append(dict(siren='123456789', account_id='2022-revised',
                                     closing_date='2022-12-31', filing_date='2024-02-01',
                                     balance_type='S', currency_code='EUR'))
                    rows.append(dict(siren='987654321', account_id='b2024',
                                     closing_date='2024-12-31', filing_date='2025-08-01',
                                     balance_type='S', currency_code='EUR'))
                write_gzip(path, fields, rows)
                accounts[sector] = path
            periods = root / 'periods.csv.gz'
            write_gzip(periods, ['siren', 'period_start', 'period_end',
                                 'administrative_status', 'legal_category', 'activity_code'], [
                dict(siren=siren, period_start='2019-01-01', period_end='',
                     administrative_status='A', legal_category='5499', activity_code='43.21A')
                for siren in ('123456789', '987654321')])
            events = root / 'events.csv.gz'
            write_gzip(events, ['siren', 'event_type', 'judgment_date', 'publication_date'], [
                dict(siren='123456789', event_type='opening_redressement',
                     judgment_date='2024-03-10', publication_date='2024-04-01')])
            output = root / 'panel.csv'
            result = panel.build(accounts, periods, events, output, 2023, 2025)
            self.assertEqual(result[('43', 2024)], (1, 1, 1))
            with output.open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            a = {int(row['target_year']): row for row in rows if row['siren'] == '123456789'}
            self.assertEqual(sorted(a), [2023, 2024])
            self.assertEqual(a[2023]['first_opening_observed_n'], '0')
            self.assertEqual(a[2024]['first_opening_observed_n'], '1')
            self.assertEqual(a[2024]['account_id_n_1'], '2023')
            # Protocole rétrospectif : le bilan N-1 déposé en N reste admis,
            # même lorsque le dépôt suit le jugement BODACC en N.
            self.assertEqual(a[2024]['filing_date_n_1'], '2024-06-01')
            self.assertEqual(a[2024]['account_id_n_2'], '2022-revised')
            self.assertEqual(a[2024]['account_id_n_3'], '2021')
            self.assertEqual(a[2023]['account_id_n_1'], '2022')
            self.assertEqual(a[2023]['split'], a[2024]['split'])
            b = [row for row in rows if row['siren'] == '987654321']
            self.assertEqual(b, [])
            self.assertTrue(all(row['available_balances'] == '3' for row in rows))
            self.assertTrue(all(row['has_three_balances'] == '1' for row in rows))
            self.assertTrue(all(row[f'account_id_n_{lag}'] for row in rows
                                for lag in (1, 2, 3)))

    def test_pipeline_builds_one_csv_from_three_sectors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'accounts.zip'
            entries = []
            for sector, siren in [('43', '123456789'), ('47', '987654321'), ('56', '111222333')]:
                for year in (2020, 2021, 2022):
                    entries.append({
                        'siren': siren, 'id': f'{siren}-{year}',
                        'dateCloture': f'{year}-12-31', 'dateDepot': f'{year+1}-06-01',
                        'typeBilan': 'S', 'confidentiality': 'Public',
                        'bilanSaisi': {'bilan': {
                            'identite': {'siren': siren, 'codeActivite': f'{sector}.11A',
                                         'dateClotureExercice': f'{year}-12-31',
                                         'codeTypeBilan': 'S', 'codeConfidentialite': '0',
                                         'codeDevise': 'EUR'},
                            'detail': {'pages': [{'liasses': [{'code': '110', 'm3': '100'}]}]},
                        }},
                    })
            with ZipFile(archive, 'w') as stream:
                stream.writestr('accounts.json', json.dumps(entries))
            raw = root / 'bodacc.csv.gz'
            write_gzip(raw, bodacc.extract_bodacc_collective_FIELDS, [
                dict(siren='123456789', announcement_id='n1', publication_date='2023-04-01',
                     judgment_date='2023-03-10', judgment_family="Jugement d'ouverture",
                     judgment_nature='redressement judiciaire', type_personne='pm')])
            sirene = root / 'sirene.parquet'
            with duckdb.connect() as db:
                db.execute('''COPY (SELECT siren, '2019-01-01' AS dateDebut,
                    NULL::VARCHAR AS dateFin, 'A' AS etatAdministratifUniteLegale,
                    '5499' AS categorieJuridiqueUniteLegale,
                    sector || '.11A' AS activitePrincipaleUniteLegale,
                    'NAFRev2' AS nomenclatureActivitePrincipaleUniteLegale
                    FROM (VALUES ('43','123456789'), ('47','987654321'),
                                 ('56','111222333')) AS v(sector,siren))
                    TO ? (FORMAT PARQUET)''', [str(sirene)])
            output = root / 'study_panel.csv'
            result = panel_pipeline.build(archive, [raw], sirene, output, 2023, 2023)
            self.assertEqual(result['counts']['43_2023']['positives'], 1)
            with output.open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual({row['sector'] for row in rows}, {'43', '47', '56'})
            self.assertTrue(all(row['s_110_m3_n_1'] == '100' for row in rows))
            self.assertTrue(all(row['s_142_m3_n_1'] == '' for row in rows))
            self.assertFalse(list(root.glob('panel_build_*')))


if __name__ == '__main__':
    unittest.main()
