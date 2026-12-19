"""Intervalles exploratoires du rappel sur test, bootstrap groupé par SIREN."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parents[1]
MODELS = ('cart', 'logistic', 'xgboost')
TARGET = 'first_opening_observed_n'
CHOSEN = {'43': 'logistic', '47': 'cart', '56': 'cart'}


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


def concrete_alerts(frame: pd.DataFrame, scores: np.ndarray) -> np.ndarray:
    ranked = frame[['siren', 'target_year']].copy()
    ranked['score'] = scores
    selected = ranked.sort_values(['score', 'siren', 'target_year'],
        ascending=[False, True, True], kind='stable').index[:round(len(frame) * .1)]
    flags = np.zeros(len(frame), dtype=bool)
    flags[selected] = True
    return flags


def conformal_split(frame: pd.DataFrame, scores: np.ndarray, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    sirens = frame['siren'].unique().to_numpy(dtype=str, copy=True)
    rng.shuffle(sirens)
    calibration = frame['siren'].isin(sirens[:round(.4 * len(sirens))]).to_numpy()
    evaluation = ~calibration
    assert set(frame.loc[calibration, 'siren']).isdisjoint(frame.loc[evaluation, 'siren'])
    y = frame[TARGET].to_numpy(dtype=int)
    quantiles = {}
    for label in (0, 1):
        selected = calibration & (y == label)
        nonconformity = scores[selected] if label == 0 else 1 - scores[selected]
        if len(nonconformity) < 20:
            raise ValueError(f'Calibration insuffisante pour la classe {label}')
        k = int(np.ceil((len(nonconformity) + 1) * .9))
        quantiles[label] = float(np.sort(nonconformity)[k-1]) if k <= len(nonconformity) else float('inf')
    includes_zero = scores[evaluation] <= quantiles[0]
    includes_one = 1 - scores[evaluation] <= quantiles[1]
    truth = y[evaluation]
    covered = np.where(truth == 0, includes_zero, includes_one)
    sizes = includes_zero.astype(int) + includes_one.astype(int)
    return {
        'calibration_rows': int(calibration.sum()),
        'calibration_positives': int(y[calibration].sum()),
        'evaluation_rows': int(evaluation.sum()),
        'evaluation_positives': int(truth.sum()),
        'coverage_pct': round(100 * covered.mean(), 1),
        'coverage_zero_pct': round(100 * covered[truth == 0].mean(), 1),
        'coverage_one_pct': round(100 * covered[truth == 1].mean(), 1),
        'singleton_pct': round(100 * (sizes == 1).mean(), 1),
        'ambiguous_pct': round(100 * (sizes == 2).mean(), 1),
        'empty_pct': round(100 * (sizes == 0).mean(), 1),
    }


def main() -> None:
    rng = np.random.default_rng(42)
    output=ROOT/'docs/resultats-rendu.json'
    existing=json.loads(output.read_text(encoding='utf-8'))
    results = {'method': '500 bootstrap replicates, resampling SIREN within each sector; top 10% of sampled rows; percentile 95% intervals. Exploratory, not a prospective validation.', 'sectors': {}}
    comparisons = []
    conformal = {}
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
            if abs(100 * original - existing[sector][m]['recall_pct']) > .11:
                raise ValueError(f'Rappel du modèle {sector}/{m} différent du notebook')
            lo,hi = np.percentile(samples[m], [2.5,97.5])
            sector_result[m] = {'recall_pct': round(100*original,1), 'ci95_pct': [round(100*lo,1),round(100*hi,1)]}
        results['sectors'][sector]=sector_result
        flags = {m: concrete_alerts(frames[m], scores[m]) for m in MODELS}
        for i, first in enumerate(MODELS):
            for second in MODELS[i+1:]:
                only_first = int(np.sum((y == 1) & flags[first] & ~flags[second]))
                only_second = int(np.sum((y == 1) & ~flags[first] & flags[second]))
                discordant = only_first + only_second
                p = binomtest(only_first, discordant, .5).pvalue if discordant else 1.0
                comparisons.append({'sector': sector, 'first': first, 'second': second,
                    'only_first': only_first, 'only_second': only_second,
                    'p_exact': round(p, 5), '_p_raw': p})
        chosen = CHOSEN[sector]
        conformal[sector] = {'model': chosen, **conformal_split(frames[chosen], scores[chosen], 42 + int(sector))}
        print(sector, sector_result, flush=True)
    ordered = sorted(range(len(comparisons)), key=lambda i: comparisons[i]['_p_raw'])
    adjusted = 0.0
    for rank, index in enumerate(ordered):
        adjusted = max(adjusted, min(1.0, (len(ordered) - rank) * comparisons[index]['_p_raw']))
        comparisons[index]['p_holm'] = round(adjusted, 5)
    for comparison in comparisons:
        del comparison['_p_raw']
    existing['uncertainty']=results
    existing['paired_tests']={'method': 'Exact McNemar on positive cases with concrete top-10% alert lists; nine comparisons Holm-adjusted. Exploratory after model selection.', 'comparisons': comparisons}
    existing['conformal']={'method': 'Class-conditional split conformal, alpha=0.1, nonconformity 1-p_true; 40% of test SIREN for calibration and 60% for evaluation. Exploratory because the test previously informed model discussion; no prospective coverage guarantee claimed.', 'sectors': conformal}
    output.write_text(json.dumps(existing,ensure_ascii=False,indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
