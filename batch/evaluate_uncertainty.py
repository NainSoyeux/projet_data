"""Intervalles exploratoires du rappel sur test, bootstrap groupé par SIREN."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODELS = ('cart', 'logistic', 'xgboost')
TARGET = 'first_opening_observed_n'


def expected_recall(y: np.ndarray, scores: np.ndarray, weights: np.ndarray) -> float:
    n = int(weights.sum())
    positives = float(np.dot(y, weights))
    if not positives:
        return float('nan')
    k = int(round(.1 * n))
    ranked = np.argsort(-scores, kind='stable')
    cutoff = scores[ranked[np.searchsorted(np.cumsum(weights[ranked]), k, side='left')]]
    above = scores > cutoff
    tied = scores == cutoff
    places = k - int(weights[above].sum())
    found = float(np.dot(y[above], weights[above]))
    found += places * float(np.dot(y[tied], weights[tied])) / float(weights[tied].sum())
    return found / positives


def main() -> None:
    rng = np.random.default_rng(42)
    results = {'method': '500 bootstrap replicates, resampling SIREN within each sector; top 10% of sampled rows; percentile 95% intervals. Exploratory, not a prospective validation.', 'sectors': {}}
    for sector in ('43', '47', '56'):
        frames = {}
        scores = {}
        for model in MODELS:
            bundle = joblib.load(ROOT / f'app/models/{sector}_{model}.joblib')
            scale = 'unscaled' if model == 'cart' else 'scaled'
            path = ROOT / f'data/multisector/model_ready/{sector}/{bundle["variant"]}_{scale}_test.csv'
            frame = pd.read_csv(path, dtype={'siren': str})
            frames[model] = frame
            x = frame[bundle['predictors']]
            if model == 'xgboost':
                x = x.to_numpy(dtype=np.float32)
            scores[model] = bundle['model'].predict_proba(x)[:, 1]
        keys = frames['cart'][['siren','target_year',TARGET]]
        assert all(keys.equals(frames[m][['siren','target_year',TARGET]]) for m in MODELS)
        y = keys[TARGET].to_numpy(dtype=np.float64)
        _, groups = np.unique(keys['siren'].to_numpy(), return_inverse=True)
        n_groups = groups.max()+1
        samples = {m: [] for m in MODELS}
        for _ in range(500):
            group_counts = rng.multinomial(n_groups, np.full(n_groups, 1/n_groups))
            weights = group_counts[groups]
            for m in MODELS:
                samples[m].append(expected_recall(y, scores[m], weights))
        sector_result = {}
        for m in MODELS:
            original = expected_recall(y, scores[m], np.ones(len(y), dtype=int))
            lo,hi = np.percentile(samples[m], [2.5,97.5])
            sector_result[m] = {'recall_pct': round(100*original,1), 'ci95_pct': [round(100*lo,1),round(100*hi,1)]}
        results['sectors'][sector]=sector_result
        print(sector, sector_result, flush=True)
    output=ROOT/'docs/resultats-rendu.json'
    existing=json.loads(output.read_text(encoding='utf-8'))
    existing['uncertainty']=results
    output.write_text(json.dumps(existing,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
