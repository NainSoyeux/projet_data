# Anticiper la défaillance des entreprises

[Notebook](main.ipynb) · [Cahier des charges](docs/cahier-des-charges.md)

Le projet cherche à repérer les entreprises susceptibles d'entrer en redressement ou en liquidation judiciaire. Il utilise leurs comptes annuels (INPI), les annonces du BODACC et l'historique Sirene. L'étude porte sur les années 2020 à 2025 et sur trois secteurs : construction (43), commerce (47) et restauration (56). Le notebook compare un arbre de décision, une régression logistique et XGBoost.

## Reproduire les résultats

Les données brutes (environ 4,8 Go) ne sont pas dans le dépôt. Le script récupère le fichier Sirene et les exports BODACC, puis cherche l'archive INPI sur le serveur FTP du compte. Renseigner les trois lignes suivantes dans un fichier `.env` à la racine du projet. Ce fichier est ignoré par Git.

```text
INPI_FTP_USER=identifiant
INPI_FTP_PASSWORD=mot_de_passe
INPI_FTP_HOST=www.inpi.net
```

```bash
make setup
.venv/bin/python scripts/download_sources.py
make verify-sources
make reproduce
make test
```

Le téléchargement saute les fichiers déjà présents. Il compare chaque fichier au [cliché utilisé pour le notebook](config/source_manifest.json) et s'arrête si une source a changé. Pour BODACC, l'ordre des lignes n'entre pas dans la comparaison. `make reproduce` reconstruit ensuite les jeux de données et exécute le notebook. Sur macOS, installer aussi OpenMP avec `brew install libomp` pour utiliser XGBoost.

