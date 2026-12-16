"""Régression logistique sectorielle sur le panneau entreprise-année.

Entrée : fichiers ``light_scaled`` et ``heavy_scaled`` de prepare_models.py.
Le découpage est fixé par SIREN en amont ; validation pour le choix du modèle,
test uniquement pour l'évaluation finale. Le budget d'alertes est de 10 %
dans chaque jeu, avec la convention d'ex æquo du notebook CART.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / 'data/multisector/model_ready'
DEFAULT_OUTPUT = ROOT / 'data/multisector/logistic_regression'
DEFAULT_NOTES = ROOT / 'src/logistic_regression_results.txt'
KEYS = ['sector', 'siren', 'target_year', 'split', 'first_opening_observed_n']
SECTORS = ('43', '47', '56')
VARIANTS = ('light', 'heavy')
SPLITS = ('train', 'validation', 'test')
C_VALUES = (0.01, 0.1, 1.0, 10.0)
CLASS_WEIGHTS = (None, 'balanced')
ALERT_FRACTION = 0.10


@dataclass(frozen=True)
class Evaluation:
    rows: int
    procedures: int
    prevalence: float
    alerts: int
    procedures_among_alerts: float
    concrete_procedures_among_alerts: int
    boundary_ties: int
    alert_rate: float
    precision: float
    recall: float
    lift: float
    average_precision: float | None = None


def load_split(directory: Path, sector: str, variant: str, split: str,
               expected_features: list[str] | None = None) -> tuple[pd.DataFrame, list[str]]:
    path = directory / sector / f'{variant}_scaled_{split}.csv'
    frame = pd.read_csv(path, dtype={'sector': str, 'siren': str})
    if frame.empty or frame.columns.duplicated().any():
        raise ValueError(f'Fichier vide ou colonnes dupliquées : {path}')
    if set(KEYS) - set(frame.columns):
        raise ValueError(f'Colonnes obligatoires absentes : {path}')
    features = [col for col in frame if col not in KEYS]
    if not features or (expected_features is not None and features != expected_features):
        raise ValueError(f'Variables incohérentes : {path}')
    if not frame['sector'].eq(sector).all() or not frame['split'].eq(split).all():
        raise ValueError(f'Secteur ou split incohérent : {path}')
    if not frame['siren'].str.fullmatch(r'\d{1,9}').all():
        raise ValueError(f'SIREN invalide : {path}')
    if not frame['target_year'].between(2020, 2025).all():
        raise ValueError(f'Année cible hors périmètre : {path}')
    if not frame['first_opening_observed_n'].isin((0, 1)).all():
        raise ValueError(f'Cible non binaire : {path}')
    if frame.duplicated(['sector', 'siren', 'target_year']).any():
        raise ValueError(f'Doublon entreprise-année : {path}')
    if not all(pd.api.types.is_numeric_dtype(frame[col]) for col in features):
        raise ValueError(f'Variable non numérique : {path}')
    if not np.isfinite(frame[features].to_numpy(dtype=float)).all():
        raise ValueError(f'Variable manquante ou infinie : {path}')
    if frame['first_opening_observed_n'].nunique() != 2:
        raise ValueError(f'Une seule classe dans {path}')
    return frame, features


def load_sector(directory: Path, sector: str, variant: str) -> tuple[dict[str, pd.DataFrame], list[str]]:
    params_path = directory / sector / f'{variant}_scaled_parameters.json'
    params = json.loads(params_path.read_text())
    expected = params['predictors']
    data = {split: load_split(directory, sector, variant, split, expected)[0]
            for split in SPLITS}
    siren_sets = {split: set(data[split]['siren']) for split in SPLITS}
    if any(siren_sets[a] & siren_sets[b] for a, b in
           (('train', 'validation'), ('train', 'test'), ('validation', 'test'))):
        raise ValueError(f'Fuite de SIREN entre jeux : {sector} {variant}')
    return data, expected


def evaluate(scores: np.ndarray, frame: pd.DataFrame,
             fraction: float = ALERT_FRACTION, *, include_ap: bool = True
             ) -> tuple[Evaluation, np.ndarray]:
    """Classe exactement 10 % des lignes, comme evaluer_alertes du notebook.

    À la frontière, la sélection utilise SIREN puis année. Pour la mesure et
    le choix du modèle, les procédures attendues sont réparties uniformément
    entre ex æquo ; ce critère ne dépend donc pas de l'ordre des SIREN.
    """
    if not 0 < fraction < 1:
        raise ValueError('La fraction d’alerte doit être entre 0 et 1')
    scores = np.asarray(scores, dtype=float)
    if len(scores) != len(frame) or not np.isfinite(scores).all():
        raise ValueError('Scores invalides')
    y = frame['first_opening_observed_n'].to_numpy(dtype=int)
    n = len(y)
    count = round(n * fraction)
    if count < 1:
        raise ValueError('Jeu trop petit pour le budget d’alertes')
    ranking = pd.DataFrame({'score': scores, 'siren': frame['siren'].to_numpy(),
                            'target_year': frame['target_year'].to_numpy(),
                            'label': y, 'position': np.arange(n)})
    ranking = ranking.sort_values(['score', 'siren', 'target_year'],
                                  ascending=[False, True, True], kind='stable')
    chosen = ranking.iloc[:count]
    flagged = np.zeros(n, dtype=bool)
    flagged[chosen['position'].to_numpy()] = True
    boundary = chosen['score'].iloc[-1]
    above = ranking.loc[ranking['score'] > boundary]
    tied = ranking.loc[ranking['score'] == boundary]
    expected_found = float(above['label'].sum() +
                           (count - len(above)) * tied['label'].mean())
    positives = int(y.sum())
    prevalence = positives / n
    precision = expected_found / count
    recall = expected_found / positives if positives else 0.0
    metrics = Evaluation(n, positives, prevalence, count, expected_found,
                         int(y[flagged].sum()), len(tied), count / n,
                         precision, recall,
                         precision / prevalence if prevalence else 0.0,
                         float(average_precision_score(y, scores)) if include_ap else None)
    return metrics, flagged


def tune(data: dict[str, pd.DataFrame], features: list[str]) -> tuple[LogisticRegression, dict, Evaluation]:
    x_train = data['train'][features].to_numpy(dtype=float)
    y_train = data['train']['first_opening_observed_n'].to_numpy(dtype=int)
    x_val = data['validation'][features].to_numpy(dtype=float)
    candidates = []
    best = None
    for weight in CLASS_WEIGHTS:
        for c in C_VALUES:
            model = LogisticRegression(C=c, class_weight=weight, max_iter=1000,
                                       solver='lbfgs', random_state=42)
            model.fit(x_train, y_train)
            prob = model.predict_proba(x_val)[:, 1]
            metrics, _ = evaluate(prob, data['validation'])
            candidate = {'C': c, 'class_weight': weight, 'validation': asdict(metrics),
                         'iterations': int(model.n_iter_[0])}
            candidates.append(candidate)
            # Même critère principal que le CART : rappel attendu à 10 %.
            score = (metrics.recall, metrics.average_precision, -c, weight is None)
            if best is None or score > best[0]:
                best = (score, model, candidate, metrics)
    assert best is not None
    return best[1], {'selected': best[2], 'candidates': candidates}, best[3]


def coefficients(model: LogisticRegression, features: list[str]) -> list[dict]:
    result = []
    for name, coefficient in zip(features, model.coef_[0]):
        result.append({'feature': name, 'coefficient': float(coefficient),
                       'odds_ratio_per_model_unit': float(np.exp(coefficient))})
    return sorted(result, key=lambda row: abs(row['coefficient']), reverse=True)


def run(input_dir: Path, output_dir: Path, notes_path: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for sector in SECTORS:
        print(f'Secteur {sector}', flush=True)
        variants = {}
        for variant in VARIANTS:
            data, features = load_sector(input_dir, sector, variant)
            model, tuning, val_metrics = tune(data, features)
            prob_test = model.predict_proba(data['test'][features].to_numpy(dtype=float))[:, 1]
            test_metrics, test_alerts = evaluate(prob_test, data['test'])
            annual = {}
            for year, part in data['test'].groupby('target_year'):
                indices = data['test'].index.get_indexer(part.index)
                annual_scores = prob_test[indices]
                annual_alerts = test_alerts[indices]
                found = int(part.loc[annual_alerts, 'first_opening_observed_n'].sum())
                positives = int(part['first_opening_observed_n'].sum())
                count = int(annual_alerts.sum())
                annual[str(year)] = {
                    'rows': len(part), 'procedures': positives, 'alerts': count,
                    'procedures_among_alerts': found,
                    'recall': found / positives if positives else 0.0,
                    'lift': (found / count) / (positives / len(part))
                    if count and positives else 0.0,
                    'average_precision': float(average_precision_score(
                        part['first_opening_observed_n'], annual_scores))
                    if positives else None,
                }
            record = {'sector': sector, 'variant': variant, 'features': features,
                      'tuning': tuning,
                      'validation': asdict(val_metrics), 'test': asdict(test_metrics),
                      'test_by_year': annual, 'coefficients': coefficients(model, features)}
            variants[variant] = record
            joblib.dump({'model': model, 'features': features,
                         'alert_fraction': ALERT_FRACTION,
                         'tie_break': ['score_desc', 'siren_asc', 'target_year_asc'],
                         'sector': sector, 'variant': variant},
                        output_dir / f'{sector}_{variant}.joblib')
            print(f'  {variant}: AP validation={val_metrics.average_precision:.4f}, '
                  f'lift test={test_metrics.lift:.2f}, rappel test={test_metrics.recall:.3f}',
                  flush=True)
        # Sélection du modèle secteur sur validation seulement.
        selected = max(VARIANTS, key=lambda variant: (
            variants[variant]['validation']['recall'],
            variants[variant]['validation']['average_precision']))
        results[sector] = {'selected_variant': selected, 'variants': variants}
    payload = {'method': 'Découpage fixe par SIREN, modèles par secteur, sélection sur rappel attendu à 10 % en validation ; évaluation à budget fixe sur test',
               'alert_fraction': ALERT_FRACTION, 'results': results}
    (output_dir / 'report.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False) + '\n')
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    notes_path.write_text(render_notes(payload), encoding='utf-8')
    return payload


def render_notes(payload: dict) -> str:
    lines = [
        'RÉGRESSION LOGISTIQUE — COMMENTAIRES POUR LE NOTEBOOK',
        '',
        'Méthode : une régression logistique régularisée par secteur (NAF 43, 47, 56).',
        'Cible : première ouverture observée de redressement ou liquidation en année N.',
        'Les ratios proviennent des bilans N−1 à N−3. Version légère : trois ratios N−1 ;',
        'version historique : ratios N−1 à N−3 et évolutions N−3 vers N−1.',
        'Les jeux train/validation/test sont figés par SIREN en amont. L’imputation,',
        'la winsorisation et l’échelle ont été apprises sur train dans prepare_models.py.',
        'C et le poids des classes sont choisis selon le rappel attendu à budget fixe',
        'de 10 % sur validation, puis la précision moyenne (aire PR) en départage.',
        'Dans chaque jeu, le classement signale exactement 10 % des lignes (arrondi).',
        'Les ex æquo à la frontière contribuent aux procédures attendues de manière',
        'uniforme ; la liste concrète est départagée par SIREN puis année, comme le CART.',
        'Les coefficients sont des associations prédictives, non causales.',
        '',
        'Résultats :',
    ]
    for sector, summary in payload['results'].items():
        lines.append(f'\nSecteur {sector} — version retenue sur validation : {summary["selected_variant"]}')
        for variant, record in summary['variants'].items():
            val, test = record['validation'], record['test']
            selected = record['tuning']['selected']
            lines += [
                f'  {variant} : C={selected["C"]}, poids={selected["class_weight"]}',
                f'    Validation : {val["rows"]} lignes, {val["procedures"]} procédures ; '
                f'{val["alerts"]} alertes, {val["procedures_among_alerts"]:.1f} procédures attendues ; '
                f'AP={val["average_precision"]:.4f}, précision attendue={val["precision"]:.2%}, '
                f'rappel attendu={val["recall"]:.2%}, lift attendu={val["lift"]:.2f}.',
                f'    Test : {test["rows"]} lignes, {test["procedures"]} procédures '
                f'({test["prevalence"]:.2%}) ; {test["alerts"]} alertes '
                f'({test["alert_rate"]:.2%}), {test["procedures_among_alerts"]:.1f} procédures '
                f'attendues ({test["concrete_procedures_among_alerts"]} dans la liste concrète) ; '
                f'précision attendue={test["precision"]:.2%}, rappel attendu={test["recall"]:.2%}, '
                f'lift attendu={test["lift"]:.2f}, AP={test["average_precision"]:.4f}.',
            ]
            if variant == summary['selected_variant']:
                coeff = record['coefficients']
                lines.append('    Principaux coefficients en unités du modèle (ratios standardisés, indicateurs manquants binaires) : ' + '; '.join(
                    f'{item["feature"]} {item["coefficient"]:+.3f}' for item in coeff[:5]))
                lines.append('    Par année test, liste concrète issue du classement global (n, procédures, alertes, rappel, lift) :')
                for year, metric in record['test_by_year'].items():
                    lines.append(f'      {year}: {metric["rows"]}, {metric["procedures"]}, '
                                 f'{metric["alerts"]}, {metric["recall"]:.1%}, {metric["lift"]:.2f}')
    lines += ['', 'Lecture des résultats :']
    for sector, summary in payload['results'].items():
        chosen = summary['variants'][summary['selected_variant']]
        test = chosen['test']
        lines.append(
            f'  En {sector}, {test["alerts"]} dossiers signalés sur {test["rows"]} '
            f'({test["alert_rate"]:.1%}) retrouvent {test["procedures_among_alerts"]:.1f}/'
            f'{test["procedures"]} procédures attendues ; lift attendu {test["lift"]:.2f}.')
        other = summary['variants'][next(v for v in VARIANTS if v != summary['selected_variant'])]
        if other['test']['average_precision'] > test['average_precision']:
            lines.append(
                f'  En {sector}, la version {other["variant"]} fait mieux en AP sur test '
                f'({other["test"]["average_precision"]:.4f} contre '
                f'{test["average_precision"]:.4f}) ; le gain de la version retenue '
                'sur validation ne se confirme pas sur cet indicateur.')
        if test['average_precision'] < chosen['validation']['average_precision'] / 2:
            lines.append(
                f'  En {sector}, l’AP baisse de {chosen["validation"]["average_precision"]:.4f} '
                f'sur validation à {test["average_precision"]:.4f} sur test : prudence '
                'sur la stabilité du classement.')
    lines += [
        'Le choix de variante a été figé sur validation, avant lecture du test.',
        '',
        'Interprétation : la précision est le taux de procédure parmi les dossiers signalés ;',
        'le rappel est la part de premières procédures repérées. Le lift compare la',
        'précision au taux de procédure du secteur dans le même jeu. Un lift > 1',
        'indique un enrichissement, mais la rareté des cas impose de lire aussi',
        'les effectifs absolus. La précision moyenne résume le classement à tous les seuils.',
        'Les probabilités ne sont pas garanties calibrées, surtout avec class_weight=balanced.',
        'Un bilan N−1 déposé en N est admis dans cette étude rétrospective : ce résultat',
        'ne prouve pas une capacité d’alerte avant la date réelle de dépôt.',
        'La première procédure est seulement observée depuis 2017 ; les publications',
        'BODACC tardives et la couverture des comptes limitent la portée des résultats.',
        'La stabilité par taille ne peut pas être vérifiée dans les jeux préparés actuels',
        'car aucune variable de taille n’y figure.',
        '',
    ]
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=DEFAULT_INPUT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--notes', type=Path, default=DEFAULT_NOTES)
    args = parser.parse_args()
    run(args.input, args.output, args.notes)
    print(f'Rapport : {args.output / "report.json"}\nCommentaires : {args.notes}')


if __name__ == '__main__':
    main()
