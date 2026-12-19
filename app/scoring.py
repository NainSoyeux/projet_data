"""Prépare un dossier avec les paramètres appris sur le jeu d'entraînement."""

from __future__ import annotations

from math import isfinite

import pandas as pd

RATIO_NAMES = ('equity_to_assets', 'operating_margin', 'return_on_assets')


def required_ratios(bundle: dict) -> tuple[str, ...]:
    years = (1, 2, 3) if bundle['variant'] == 'heavy' else (1,)
    return tuple(f'{name}_n{year}' for year in years for name in RATIO_NAMES)


def transform_ratios(ratios: dict[str, float], bundle: dict) -> pd.DataFrame:
    values = {name: ratios[name] for name in required_ratios(bundle)}
    for name, value in values.items():
        if not isfinite(value):
            raise ValueError(f'Valeur non finie : {name}')
    if bundle['variant'] == 'heavy':
        for name in RATIO_NAMES:
            values[f'{name}_change_n3_n1'] = values[f'{name}_n1'] - values[f'{name}_n3']
    row = {}
    for name, params in bundle['parameters'].items():
        value = values[name]
        row[f'{name}_missing'] = 0
        value = min(max(value, params['lower']), params['upper'])
        row[name] = (value - params['mean']) / params['std']
    return pd.DataFrame([row], columns=bundle['predictors'])
