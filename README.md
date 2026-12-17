# Anticiper la défaillance des entreprises

[Notebook](main.ipynb) · [Cahier des charges](docs/cahier-des-charges.md)

Le projet cherche à repérer les entreprises susceptibles d'entrer en redressement ou en liquidation judiciaire. Il utilise leurs comptes annuels (INPI), les annonces du BODACC et l'historique Sirene. L'étude porte sur les années 2020 à 2025 et sur trois secteurs : construction (43), commerce (47) et restauration (56). Le notebook compare un arbre de décision, une régression logistique et XGBoost.

## Reproduire les résultats

Les données brutes (environ 4,8 Go) ne sont pas dans le dépôt. Placer dans `data/sources/` l'archive INPI `stock_RNE_comptes_annuels_NIVEAU1_20260320_1400.zip`, le fichier `sirene_historique_20261201.parquet` et les neuf fichiers `bodacc_collective_*.csv.gz`. Les noms et les empreintes des fichiers utilisés sont dans [le manifeste](config/source_manifest.json).

```bash
make setup
make verify-sources
make reproduce
make test
```

`make reproduce` reconstruit les jeux de données et exécute le notebook. Sur macOS, installer aussi OpenMP avec `brew install libomp` pour utiliser XGBoost.

