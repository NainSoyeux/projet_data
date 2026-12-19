import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.tree import DecisionTreeClassifier

from app.main import DEFAULT_MODELS, app, create_app
from app.scoring import RATIO_NAMES, transform_ratios


def sample_bundle(sector, model_type, variant):
    raw = [f'{name}_n{year}' for year in ((1, 2, 3) if variant == 'heavy' else (1,))
           for name in RATIO_NAMES]
    derived = [f'{name}_change_n3_n1' for name in RATIO_NAMES] if variant == 'heavy' else []
    params = {name: {'lower': -1.0, 'upper': 1.0, 'median': 0.0,
                     'mean': 0.0, 'std': 1.0} for name in raw + derived}
    predictors = [item for name in params for item in (f'{name}_missing', name)]
    train = pd.DataFrame(np.zeros((4, len(predictors))), columns=predictors)
    train['equity_to_assets_n1'] = [-0.5, 0.1, 0.5, 0.8]
    model = DecisionTreeClassifier(max_depth=1, random_state=42)
    model.fit(train.to_numpy() if model_type == 'xgboost' else train, [1, 1, 0, 0])
    return {'sector': sector, 'model_type': model_type, 'model_name': model_type,
            'variant': variant, 'model': model, 'predictors': predictors,
            'parameters': params, 'reference_scores': [0.0, 0.2, 0.2, 1.0]}


def ratios(heavy=False):
    values = {f'{name}_n1': value for name, value in
              zip(RATIO_NAMES, (0.25, 0.08, 0.03))}
    if heavy:
        for year in (2, 3):
            values.update({f'{name}_n{year}': value for name, value in
                           zip(RATIO_NAMES, (0.20, 0.06, 0.02))})
    return values


class AppTests(unittest.TestCase):
    def test_packaged_models_work_without_source_data(self):
        self.assertEqual(DEFAULT_MODELS.name, 'models')
        with TestClient(app) as client:
            self.assertEqual(client.get('/health').status_code, 200)
            versions = client.get('/version').json()['models']
            for sector, models in versions.items():
                for model, details in models.items():
                    with self.subTest(sector=sector, model=model):
                        self.assertIsNotNone(details)
                        payload = {'sector': sector, 'model': model,
                                   'ratios': {name: 0.1 for name in details['required_ratios']}}
                        response = client.post('/predict', json=payload)
                        self.assertEqual(response.status_code, 200)
                        self.assertTrue(0 <= response.json()['rank_100'] <= 100)

    def test_selected_model_uses_its_own_inputs_and_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            for sector in ('43', '47', '56'):
                for model_type in ('cart', 'logistic', 'xgboost'):
                    variant = 'heavy' if (sector, model_type) in (
                        ('43', 'logistic'), ('43', 'xgboost'), ('56', 'xgboost')) else 'light'
                    joblib.dump(sample_bundle(sector, model_type, variant),
                                Path(directory) / f'{sector}_{model_type}.joblib')
            with TestClient(create_app(Path(directory))) as client:
                self.assertEqual(client.get('/health').status_code, 200)
                versions = client.get('/version').json()
                self.assertEqual(versions['models']['43']['logistic']['variant'], 'heavy')
                self.assertEqual(len(versions['models']['43']['logistic']['required_ratios']), 9)
                self.assertEqual(len(versions['models']['47']['cart']['required_ratios']), 3)
                self.assertIn('value="xgboost"', client.get('/').text)

                response = client.post('/predict', json={'sector': '47', 'model': 'cart', 'ratios': ratios()})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['model_type'], 'cart')
                bundle = sample_bundle('47', 'cart', 'light')
                score = bundle['model'].predict_proba(transform_ratios(ratios(), bundle))[0, 1]
                reference = bundle['reference_scores']
                rank = 100 * (sum(v < score for v in reference) +
                              sum(v <= score for v in reference)) / (2 * len(reference))
                self.assertEqual(response.json()['rank_100'], round(rank, 1))

                heavy_bundle = sample_bundle('43', 'logistic', 'heavy')
                transformed = transform_ratios(ratios(True), heavy_bundle)
                self.assertAlmostEqual(transformed['equity_to_assets_change_n3_n1'].iloc[0], 0.05)
                heavy = client.post('/predict', json={'sector': '43', 'model': 'logistic',
                                                      'ratios': ratios(True)})
                self.assertEqual(heavy.status_code, 200)
                self.assertEqual(heavy.json()['variant'], 'heavy')
                self.assertEqual(client.post('/predict', json={'sector': '43', 'model': 'xgboost',
                                                               'ratios': ratios(True)}).status_code, 200)
                missing = client.post('/predict', json={'sector': '43', 'model': 'logistic',
                                                        'ratios': ratios()})
                self.assertEqual(missing.status_code, 422)
                self.assertIn('equity_to_assets_n2', missing.json()['detail']['missing'])
                self.assertEqual(client.post('/predict', json={'sector': '47', 'model': 'cart',
                    'ratios': ratios(True)}).status_code, 422)

    def test_absent_models_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            with TestClient(create_app(Path(directory))) as client:
                self.assertEqual(client.get('/health').status_code, 503)
                self.assertEqual(client.post('/predict', json={'sector': '47', 'model': 'cart',
                    'ratios': ratios()}).status_code, 503)
                self.assertEqual(client.post('/predict', json={'sector': '99', 'model': 'cart',
                    'ratios': ratios()}).status_code, 422)


if __name__ == '__main__':
    unittest.main()
