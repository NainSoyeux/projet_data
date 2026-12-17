# Anticiper la défaillance des entreprises

[Notebook](main.ipynb) · [Cahier des charges](docs/cahier-des-charges.md)

Projet de machine learning pour identifier, à partir des comptes annuels publics pluriannuels, les entreprises dont le risque d'une première ouverture observée de redressement ou de liquidation judiciaire dépasse celui de leur secteur. Croisement des données INPI, BODACC et Sirene sur les années cibles 2020 à 2025, préparation d'un CSV entreprise–année et comparaison de modèles entraînés séparément pour la construction (43), le commerce (47) et la restauration (56).

## Reproduction

Le même flux sert à tous les modèles : construire le panneau, préparer les jeux sectoriels, puis exécuter les analyses. Placer d'abord dans `data/sources/` l'archive INPI `stock_RNE_comptes_annuels_NIVEAU1_20260320_1400.zip`, le fichier Sirene `sirene_historique_20261201.parquet` et les exports `bodacc_collective_*.csv.gz` de 2017 à 2026. Ces données volumineuses ne sont pas dans Git.

```bash
make reproduce
make test
```

`make reproduce` installe les dépendances, reconstruit les données, vérifie la configuration du CART puis exécute le notebook. Le CART, la régression logistique, XGBoost et les contrôles de robustesse sont tous calculés dans le notebook. Sur macOS, XGBoost exige aussi la bibliothèque système OpenMP (`brew install libomp`). Un clone seul ne suffit pas tant que les sources ne sont pas fournies. Le notebook décrit les limites temporelles de l'étude.

