# Préparation des données pour les trois modèles

Commande depuis la racine du dépôt :

```bash
python3 scripts/prepare_models.py
```

Le script lit `data/multisector/study_panel.csv` sans le modifier. Il écrit un
audit et les jeux dérivés dans `data/multisector/model_ready/` (dossier ignoré
par Git). Chaque secteur a des fichiers `light` et `heavy`, `scaled` et
`unscaled`, pour `train`, `validation` et `test`. Utiliser `light_unscaled`
pour l'arbre simple, `light_scaled` pour la régression logistique et
`heavy_unscaled` pour XGBoost. Les colonnes de contrôle `sector`, `siren`,
`target_year`, `split` et `first_opening_observed_n` sont conservées dans les
CSV de sortie, mais **ne sont pas des prédicteurs**. La liste exacte des
prédicteurs figure dans chaque fichier `*_parameters.json`.

## Variables

Les codes des postes simplifiés proviennent de
`scripts/financial_mapping.json`. Leur interprétation comptable est vérifiée
dans `build_financial_features_SIMPLIFIED` de `scripts/inpi.py`. Le code 110.m3
est l'actif net, 142.m3 les capitaux propres, 232.m1 les produits
d'exploitation, 270.m1 le résultat d'exploitation et 310.m1 le résultat net.
Les types de bilan C sont harmonisés vers cette nomenclature par le pipeline
source. Ces cinq postes sont renseignés dans environ 98 % à 100 % des lignes
selon l'exercice, bien davantage que la majorité des postes du panneau.

| Variable | Formule | Interprétation |
|---|---|---|
| `equity_to_assets_nK` | 142.m3 / 110.m3 | Solvabilité |
| `operating_margin_nK` | 270.m1 / 232.m1 | Rentabilité d'exploitation |
| `return_on_assets_nK` | 310.m1 / 110.m3 | Rentabilité de l'actif |
| `*_change_n3_n1` | ratio N−1 moins ratio N−3 | Évolution en points de ratio |

`K` vaut 1, 2 ou 3. La base légère ne garde que les trois ratios N−1. La base
heavy ajoute les ratios N−2 et N−3 et les trois variations N−3 vers N−1.
Tous les ratios sont sans unité. Un dénominateur nul, négatif ou absent donne
une valeur manquante. Une valeur nulle au numérateur reste un vrai zéro.
Le proxy `(actif − capitaux propres) / actif` aurait apporté une mesure de
l'endettement, mais il est exactement complémentaire du ratio de fonds propres.
Il est donc écarté pour éviter un doublon. Le dictionnaire disponible ne
permet pas encore de choisir sans ambiguïté un poste de dette financière
distinct. C'est un choix de variable à valider avant l'entraînement.

Les dates de dépôt, identifiants de comptes, SIREN, secteur, année, split et
informations sur la procédure cible sont exclus des prédicteurs. Les dates
restent importantes pour contrôler le protocole rétrospectif, pas pour ce
premier jeu de variables.

## Transformations

Pour chaque secteur, variante et variable, les seuils de limitation aux
quantiles 1 % et 99 %, la médiane d'imputation, puis la moyenne et l'écart type
de la version `scaled` sont calculés **uniquement sur train**. Les mêmes
paramètres sont appliqués à validation et test. Un indicateur `_missing`
conserve la différence entre une valeur absente et un zéro réel. Aucune ligne
n'est supprimée pour obtenir un tableau complet. Le taux de positifs des jeux
validation et test n'est pas rééquilibré. Une éventuelle pondération des classes
sera décidée pendant l'entraînement, sur validation.

## Audit du panneau présent

L'exécution sur le CSV local lit **291 684** observations et **234** colonnes
financières. Elle ne trouve ni clé `(sector, siren, target_year)` dupliquée, ni
SIREN présent dans plusieurs splits, ni cible hors de 0/1, ni bilan manquant.
La couverture est inférieure à 90 % pour **171** colonnes et à 1 % pour **24**.
`audit.json` contient pour chacune le taux manquant, la part de zéros parmi les
valeurs présentes, le minimum, le maximum et les taux manquants séparés selon
la cible. Il donne aussi les effectifs et taux positifs par secteur, année et
split, et la couverture des postes sélectionnés par secteur et année.

Le contrôle `actif net (110.m3) = total passif (180.m3)` relève des écarts
supérieurs à 1 % de l'actif dans **690** comptes N−1, **736** comptes N−2 et
**752** comptes N−3, parmi environ 291 600 paires comparables à chaque
exercice. Les extrêmes comprennent des actifs nets négatifs et un résultat net
N−1 d'environ −55,8 milliards d'euros. Le script signale ces valeurs, sans
modifier les comptes source. Les causes possibles demandent une vérification
documentaire et ne peuvent pas être déduites du seul CSV.

Les effectifs et les positifs restent identiques après préparation :

| Secteur | Train | Validation | Test |
|---|---:|---:|---:|
| 43 | 79 423 (389 positifs) | 17 338 (84) | 16 657 (99) |
| 47 | 81 710 (324) | 17 410 (78) | 17 536 (76) |
| 56 | 43 008 (228) | 9 108 (68) | 9 494 (62) |

Le traitement des valeurs extrêmes est une règle de préparation, pas un gain
de performance démontré. Son utilité devra être évaluée sur validation. La
comparaison finale sur test doit rester fermée jusqu'au choix des modèles.
