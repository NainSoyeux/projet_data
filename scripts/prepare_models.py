#!/usr/bin/env python3
"""Audit du panneau et préparation sectorielle sans fuite entre jeux."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / 'data/multisector/study_panel.csv'
OUT = ROOT / 'data/multisector/model_ready'
KEYS = ['sector', 'siren', 'target_year', 'split', 'first_opening_observed_n']
POSTS = {
    'assets': 's_110_m3', 'equity': 's_142_m3',
    'operating_products': 's_232_m1',
    'operating_result': 's_270_m1', 'net_result': 's_310_m1',
}
LIGHT = ['equity_to_assets_n1', 'operating_margin_n1', 'return_on_assets_n1']
SECTORS = ('43', '47', '56')
SPLITS = ('train', 'validation', 'test')


def safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Un dénominateur nul, négatif ou absent rend le ratio manquant."""
    return (numerator / denominator.where(denominator > 0)).replace(
        [np.inf, -np.inf], np.nan)


def audit_panel(path: Path) -> dict:
    header = pd.read_csv(path, nrows=0).columns.tolist()
    financial = [c for c in header if c.startswith('s_') and '_n_' in c]
    required = set(KEYS + [f'{p}_n_{lag}' for p in POSTS.values() for lag in (1, 2, 3)]
                   + [f'account_id_n_{lag}' for lag in (1, 2, 3)])
    if required - set(header):
        raise ValueError(f'Colonnes requises absentes : {sorted(required - set(header))}')
    counts = defaultdict(lambda: [0, 0])
    present, zero = Counter(), Counter()
    present_by_status = defaultdict(Counter)
    rows_by_status = Counter()
    coverage_by_sector_year = defaultdict(Counter)
    rows_by_sector_year = Counter()
    minima, maxima = {}, {}
    seen, siren_split = set(), {}
    failures = Counter()
    accounting = Counter()
    total = 0
    for block in pd.read_csv(path, chunksize=20_000, dtype={'sector': str, 'siren': str}):
        total += len(block)
        for label in (0, 1):
            subset = block.loc[block['first_opening_observed_n'].eq(label), financial]
            rows_by_status[label] += len(subset)
            present_by_status[label].update(subset.notna().sum().to_dict())
        for (sector, year), subset in block.groupby(['sector', 'target_year']):
            rows_by_sector_year[(sector, int(year))] += len(subset)
            coverage_by_sector_year[(sector, int(year))].update(
                subset[[f'{p}_n_1' for p in POSTS.values()]].notna().sum().to_dict())
        for lag in (1, 2, 3):
            assets = pd.to_numeric(block[f's_110_m3_n_{lag}'], errors='coerce')
            liabilities = pd.to_numeric(block[f's_180_m3_n_{lag}'], errors='coerce')
            comparable = assets.notna() & liabilities.notna()
            accounting[f'assets_passif_comparable_n{lag}'] += int(comparable.sum())
            accounting[f'assets_passif_gap_over_1pct_n{lag}'] += int(
                ((assets - liabilities).abs() > assets.abs().clip(lower=1) * .01)[comparable].sum())
        for row in block[KEYS + [f'account_id_n_{lag}' for lag in (1, 2, 3)]].itertuples(index=False, name=None):
            sector, siren, year, split, label, *accounts = row
            key = (sector, siren, year)
            if key in seen: failures['duplicate_key'] += 1
            seen.add(key)
            if label not in (0, 1): failures['invalid_target'] += 1
            if split not in SPLITS: failures['invalid_split'] += 1
            if siren in siren_split and siren_split[siren] != split:
                failures['siren_in_multiple_splits'] += 1
            siren_split[siren] = split
            if any(pd.isna(account) for account in accounts): failures['missing_balance'] += 1
            counts[(sector, int(year), split)][0] += 1
            counts[(sector, int(year), split)][1] += int(label == 1)
        for col in financial:
            values = pd.to_numeric(block[col], errors='coerce')
            present[col] += int(values.notna().sum())
            zero[col] += int(values.eq(0).sum())
            if values.notna().any():
                lo, hi = float(values.min()), float(values.max())
                minima[col] = min(lo, minima.get(col, lo))
                maxima[col] = max(hi, maxima.get(col, hi))
    columns = [{'field': col, 'present': present[col],
                'missing_rate': 1 - present[col] / total,
                'missing_rate_negative': (1 - present_by_status[0][col] / rows_by_status[0]
                                          if rows_by_status[0] else None),
                'missing_rate_positive': (1 - present_by_status[1][col] / rows_by_status[1]
                                          if rows_by_status[1] else None),
                'zero_rate_among_present': zero[col] / present[col] if present[col] else None,
                'min': minima.get(col), 'max': maxima.get(col),
                'constant_or_empty': present[col] == 0 or minima.get(col) == maxima.get(col)}
               for col in financial]
    frequencies = [{'sector': s, 'target_year': y, 'split': sp,
                    'observations': n, 'positives': k, 'positive_rate': k / n}
                   for (s, y, sp), (n, k) in sorted(counts.items())]
    return {'rows': total, 'unique_sirens': len(siren_split), 'financial_columns': len(financial),
            'failures': dict(failures), 'accounting_checks': dict(accounting),
            'frequencies': frequencies, 'columns': columns,
            'coverage_by_sector_year': [
                {'sector': s, 'target_year': y, 'rows': n,
                 'coverage': {col: coverage_by_sector_year[(s, y)][col] / n
                              for col in [f'{p}_n_1' for p in POSTS.values()]}}
                for (s, y), n in sorted(rows_by_sector_year.items())],
            'under_90_percent_coverage': sum(c['missing_rate'] > .1 for c in columns),
            'under_1_percent_coverage': sum(c['missing_rate'] > .99 for c in columns)}


def features(frame: pd.DataFrame) -> pd.DataFrame:
    result = pd.DataFrame(index=frame.index)
    for lag in (1, 2, 3):
        def post(name: str) -> pd.Series:
            return pd.to_numeric(frame[f'{POSTS[name]}_n_{lag}'], errors='coerce')
        assets, equity = post('assets'), post('equity')
        products, operating = post('operating_products'), post('operating_result')
        result[f'equity_to_assets_n{lag}'] = safe_ratio(equity, assets)
        result[f'operating_margin_n{lag}'] = safe_ratio(operating, products)
        result[f'return_on_assets_n{lag}'] = safe_ratio(post('net_result'), assets)
    for name in ('equity_to_assets', 'operating_margin', 'return_on_assets'):
        result[f'{name}_change_n3_n1'] = result[f'{name}_n1'] - result[f'{name}_n3']
    return result


def fit_transform(train: pd.DataFrame, others: dict[str, pd.DataFrame],
                  scale: bool) -> tuple[dict[str, pd.DataFrame], dict]:
    """Winsorisation, médiane et échelle apprises sur train uniquement."""
    params = {}
    for col in train:
        values = train[col].dropna()
        if values.empty:
            raise ValueError(f'Variable entièrement absente sur train : {col}')
        lower, upper = values.quantile([.01, .99])
        clipped = values.clip(lower, upper)
        median = float(clipped.median())
        mean = float(clipped.mean()) if scale else 0.0
        std = float(clipped.std(ddof=0)) if scale else 1.0
        params[col] = {'lower': float(lower), 'upper': float(upper),
                       'median': median, 'mean': mean, 'std': std or 1.0}
    transformed = {}
    for split, frame in others.items():
        out = pd.DataFrame(index=frame.index)
        for col, p in params.items():
            out[f'{col}_missing'] = frame[col].isna().astype('int8')
            values = frame[col].clip(p['lower'], p['upper']).fillna(p['median'])
            out[col] = (values - p['mean']) / p['std']
        transformed[split] = out
    return transformed, params


def prepare(path: Path, output: Path, audit: dict) -> dict:
    if any(audit['failures'].values()):
        raise ValueError(f"Audit structurel échoué : {audit['failures']}")
    cols = KEYS + [f'{p}_n_{lag}' for p in POSTS.values() for lag in (1, 2, 3)]
    frame = pd.read_csv(path, usecols=cols, dtype={'sector': str, 'siren': str})
    derived = features(frame)
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for sector in SECTORS:
        mask = frame['sector'].eq(sector)
        sector_dir = output / sector
        sector_dir.mkdir(exist_ok=True)
        report[sector] = {}
        for variant, selected in [('light', LIGHT), ('heavy', derived.columns.tolist())]:
            raw = {split: derived.loc[mask & frame['split'].eq(split), selected]
                   for split in SPLITS}
            if any(part.empty for part in raw.values()):
                raise ValueError(f'Jeu vide pour {sector} {variant}')
            for scaled in (False, True):
                transformed, params = fit_transform(raw['train'], raw, scale=scaled)
                kind = 'scaled' if scaled else 'unscaled'
                for split, values in transformed.items():
                    meta = frame.loc[values.index, KEYS].reset_index(drop=True)
                    ready = pd.concat([meta, values.reset_index(drop=True)], axis=1)
                    ready.to_csv(sector_dir / f'{variant}_{kind}_{split}.csv', index=False)
                (sector_dir / f'{variant}_{kind}_parameters.json').write_text(
                    json.dumps({'predictors': transformed['train'].columns.tolist(),
                                'train_only_parameters': params}, indent=2) + '\n')
            report[sector][variant] = {split: {'rows': len(part),
                'positives': int(frame.loc[part.index, 'first_opening_observed_n'].sum())}
                for split, part in raw.items()}
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=PANEL)
    parser.add_argument('--output', type=Path, default=OUT)
    args = parser.parse_args()
    audit = audit_panel(args.input)
    report = prepare(args.input, args.output, audit)
    (args.output / 'audit.json').write_text(json.dumps(audit, indent=2) + '\n')
    (args.output / 'preparation_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'rows': audit['rows'], 'failures': audit['failures'],
                      'under_90_percent_coverage': audit['under_90_percent_coverage'],
                      'under_1_percent_coverage': audit['under_1_percent_coverage'],
                      'prepared': report}, indent=2))


if __name__ == '__main__':
    main()
