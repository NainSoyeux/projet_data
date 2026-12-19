"""Copie les neuf modèles exportés par le notebook pour l'interface web."""

from __future__ import annotations

import shutil
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/multisector/serving'
DESTINATION = ROOT / 'app/models'
SECTORS = ('43', '47', '56')
MODELS = ('cart', 'logistic', 'xgboost')


def main() -> None:
    paths = [(sector, model, SOURCE / f'{sector}_{model}.joblib')
             for sector in SECTORS for model in MODELS]
    for sector, model, path in paths:
        if not path.is_file():
            raise FileNotFoundError(f'Modèle absent : {path}')
        bundle = joblib.load(path)
        if (bundle.get('sector') != sector or bundle.get('model_type') != model or
                bundle.get('variant') not in ('light', 'heavy') or not bundle.get('reference_scores')):
            raise ValueError(f'Modèle invalide : {path}')

    DESTINATION.mkdir(parents=True, exist_ok=True)
    for _, _, path in paths:
        shutil.copyfile(path, DESTINATION / path.name)
    print(f'{len(paths)} modèles copiés dans {DESTINATION.relative_to(ROOT)}/')


if __name__ == '__main__':
    main()
