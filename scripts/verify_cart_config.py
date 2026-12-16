#!/usr/bin/env python3
"""Vérifie que les entrées du CART correspondent à la version figée."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    config = json.loads((ROOT / 'config/cart_v1.json').read_text())
    panel = ROOT / 'data/multisector/study_panel.csv'
    if sha256(panel) != config['panel_sha256']:
        raise ValueError(f'Panneau différent de la version CART figée : {panel}')
    for sector, selected in config['sectors'].items():
        folder = ROOT / 'data/multisector/model_ready' / sector
        params = json.loads((folder / 'light_unscaled_parameters.json').read_text())
        if params['predictors'] != selected['predictors']:
            raise ValueError(f'Prédicteurs différents pour {sector}')
        for split in ('train', 'validation'):
            path = folder / f'light_unscaled_{split}.csv'
            if sha256(path) != selected[f'{split}_sha256']:
                raise ValueError(f'Jeu {sector} {split} différent de la version figée')
    print('Entrées du CART v1 conformes à la configuration figée')


if __name__ == '__main__':
    main()
