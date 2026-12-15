import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from prepare_models import POSTS, audit_panel, features, fit_transform, safe_ratio


class PreparationTests(unittest.TestCase):
    def test_missing_is_not_zero_and_denominator_must_be_positive(self):
        value = safe_ratio(pd.Series([0., 2., np.nan, 3.]),
                           pd.Series([2., 0., 2., -1.]))
        self.assertEqual(value.iloc[0], 0)
        self.assertTrue(value.iloc[1:].isna().all())

    def test_financial_formulas(self):
        row = {}
        for lag in (1, 2, 3):
            row.update({f's_110_m3_n_{lag}': 100, f's_142_m3_n_{lag}': 40 - lag,
                        f's_232_m1_n_{lag}': 50, f's_264_m1_n_{lag}': 45,
                        f's_270_m1_n_{lag}': 5, f's_310_m1_n_{lag}': 3})
        result = features(pd.DataFrame([row])).iloc[0]
        self.assertAlmostEqual(result['equity_to_assets_n1'], .39)
        self.assertNotIn('liabilities_to_assets_n1', result.index)
        self.assertAlmostEqual(result['operating_margin_n1'], .1)
        self.assertAlmostEqual(result['equity_to_assets_change_n3_n1'], .02)

    def test_validation_does_not_change_train_parameters(self):
        train = pd.DataFrame({'ratio': [0., 2., np.nan]})
        validation = pd.DataFrame({'ratio': [1000., np.nan]})
        transformed, params = fit_transform(train, {'train': train, 'validation': validation}, True)
        self.assertLess(params['ratio']['upper'], 1000)
        self.assertEqual(transformed['validation']['ratio_missing'].tolist(), [0, 1])
        self.assertAlmostEqual(transformed['validation']['ratio'].iloc[1], 0, places=2)

    def test_audit_rejects_siren_in_two_splits(self):
        rows = []
        for year, split in [(2023, 'train'), (2024, 'test')]:
            row = {'sector': '43', 'siren': '123456789', 'target_year': year,
                   'split': split, 'first_opening_observed_n': 0}
            for lag in (1, 2, 3):
                row[f'account_id_n_{lag}'] = f'{year}-{lag}'
                row.update({f'{post}_n_{lag}': 1 for post in POSTS.values()})
                row[f's_180_m3_n_{lag}'] = 1
            rows.append(row)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'panel.csv'
            pd.DataFrame(rows).to_csv(path, index=False)
            self.assertEqual(audit_panel(path)['failures']['siren_in_multiple_splits'], 1)


if __name__ == '__main__':
    unittest.main()
