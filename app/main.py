"""API et page web de démonstration du classement des entreprises."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, FiniteFloat

from app.scoring import required_ratios, transform_ratios

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS = ROOT / 'data/multisector/serving'
STATIC = Path(__file__).resolve().parent / 'static'
SECTORS = ('43', '47', '56')
MODELS = ('cart', 'logistic', 'xgboost')


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    sector: Literal['43', '47', '56']
    model: Literal['cart', 'logistic', 'xgboost']
    ratios: dict[str, FiniteFloat]


def create_app(model_dir: Path = DEFAULT_MODELS) -> FastAPI:
    app = FastAPI(title='Signaux financiers des entreprises', version='0.3.0')
    app.mount('/static', StaticFiles(directory=STATIC), name='static')

    @lru_cache(maxsize=9)
    def load_model(sector: str, model: str) -> dict:
        bundle = joblib.load(model_dir / f'{sector}_{model}.joblib')
        if (bundle.get('sector') != sector or bundle.get('model_type') != model or
                bundle.get('variant') not in ('light', 'heavy') or not bundle.get('reference_scores')):
            raise ValueError('Artefact ancien : régénérer les modèles avec make notebook.')
        return bundle

    @app.get('/')
    def home():
        return FileResponse(STATIC / 'index.html')

    @app.get('/health')
    def health():
        try:
            for sector in SECTORS:
                for model in MODELS:
                    load_model(sector, model)
        except (OSError, ValueError, ImportError) as error:
            raise HTTPException(status_code=503, detail='Modèles absents ou illisibles. Exécuter make reproduce.') from error
        return {'status': 'ok', 'sectors': SECTORS, 'models': MODELS}

    @app.get('/version')
    def version():
        models = {}
        for sector in SECTORS:
            models[sector] = {}
            for model in MODELS:
                try:
                    bundle = load_model(sector, model)
                    models[sector][model] = {'label': bundle['model_name'],
                        'variant': bundle['variant'], 'required_ratios': required_ratios(bundle)}
                except (OSError, ValueError, ImportError):
                    models[sector][model] = None
        return {'app_version': app.version, 'commit': os.environ.get('GITHUB_SHA', 'local')[:12],
                'models': models}

    @app.post('/predict')
    def predict(request: PredictionRequest):
        try:
            bundle = load_model(request.sector, request.model)
        except (OSError, ValueError, ImportError) as error:
            raise HTTPException(status_code=503, detail='Modèle absent. Exécuter make reproduce.') from error
        values = request.ratios
        required = set(required_ratios(bundle))
        if set(values) != required:
            raise HTTPException(status_code=422, detail={
                'missing': sorted(required - set(values)),
                'unexpected': sorted(set(values) - required)})
        try:
            row = transform_ratios(values, bundle)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        predictors = row.to_numpy(dtype=np.float32) if request.model == 'xgboost' else row
        score = float(bundle['model'].predict_proba(predictors)[0, 1])
        reference = np.asarray(bundle['reference_scores'], dtype=float)
        lower = np.searchsorted(reference, score, side='left')
        upper = np.searchsorted(reference, score, side='right')
        rank = round(100 * (lower + upper) / (2 * len(reference)), 1)
        return {'sector': request.sector, 'model_type': request.model,
                'model': bundle['model_name'],
                'variant': bundle['variant'], 'rank_100': rank,
                'calibrated_probability': False,
                'message': 'Rang relatif aux dossiers de validation du même secteur, ex æquo au milieu. Ce rang n’est pas une probabilité ni une décision de crédit.'}

    return app


app = create_app()
