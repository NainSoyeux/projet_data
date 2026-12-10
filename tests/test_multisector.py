import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import multisector


class FinancialStatementsTests(unittest.TestCase):
    def test_complete_accounts_follow_reference_mapping_and_keep_source_posts(self):
        fields, mapping = multisector.load_mapping()
        values = [
            {'code': 'CO', 'm1': '', 'm2': '', 'm3': '100', 'm4': ''},
            {'code': 'DL', 'm1': '40', 'm2': '', 'm3': '', 'm4': ''},
            {'code': 'FA', 'm1': '12', 'm2': '13', 'm3': '', 'm4': ''},
            {'code': 'AB', 'm1': '', 'm2': '', 'm3': '7', 'm4': ''},
        ]
        converted = multisector.normalized_s_posts(values, 'C', fields, mapping)
        self.assertEqual(converted['110.m3'], 100)
        self.assertEqual(converted['142.m3'], 40)
        self.assertEqual(converted['014.m3'], 7)
        self.assertEqual(converted['210.m1'], 12)
        self.assertEqual(converted['209.m1'], 13)
        self.assertIsNone(converted['088.m3'])
        self.assertEqual(multisector.normalized_s_posts(
            [{'code': 'CO', 'm3': '0'}], 'C', fields, mapping)['110.m3'], 0)
        self.assertIsNone(multisector.normalized_s_posts(
            [{'code': 'CO', 'm3': ''}], 'C', fields, mapping)['110.m3'])
        self.assertEqual(multisector.normalized_s_posts(values, 'K', fields, mapping)['110.m3'], None)

    def test_scan_keeps_all_available_years_and_all_original_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'accounts.zip'
            entries = []
            for year in (2020, 2021):
                entries.append({
                    'siren': '123456789', 'id': f'account-{year}',
                    'dateCloture': f'{year}-12-31', 'dateDepot': f'{year + 1}-06-01',
                    'typeBilan': 'C', 'confidentiality': 'Public',
                    'bilanSaisi': {'bilan': {
                        'identite': {'siren': '123456789', 'codeActivite': '47.11A',
                                     'dateClotureExercice': f'{year}-12-31',
                                     'codeTypeBilan': 'C', 'codeConfidentialite': '0',
                                     'codeDevise': 'EUR'},
                        'detail': {'pages': [{'liasses': [
                            {'code': 'CO', 'm3': '100'},
                            {'code': 'ZZ', 'm4': 'specific-source-post'},
                        ]}]},
                    }},
                })
            with ZipFile(archive, 'w') as file:
                file.writestr('stock.json', json.dumps(entries))
            paths, stats = multisector.scan_statements(
                archive, {'43': set(), '47': {'123456789'}, '56': set()}, root,
            )
            import csv
            import gzip
            with gzip.open(paths['47'], 'rt', newline='') as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 2)
            self.assertEqual([row['closing_date'] for row in rows],
                             ['2020-12-31', '2021-12-31'])
            self.assertEqual(rows[0]['s_110_m3'], '100')
            self.assertEqual(json.loads(rows[0]['source_posts_json'])[1]['m4'],
                             'specific-source-post')
            self.assertEqual(stats['counts']['47_statements'], 2)


if __name__ == '__main__':
    unittest.main()
