# Anticiper la défaillance des entreprises

[Notebook](notebooks/defaillance.ipynb) · [Cahier des charges](docs/cahier-des-charges.md) · [Sources](data/README.md) · [Rapport](docs/rapport.pdf) · [Soutenance](slides/soutenance.pdf)

[![Tests](https://github.com/NainSoyeux/projet_data/actions/workflows/ci.yml/badge.svg)](https://github.com/NainSoyeux/projet_data/actions/workflows/ci.yml)

Le projet cherche à repérer les entreprises susceptibles d'entrer en redressement ou en liquidation judiciaire. Il utilise leurs comptes annuels (INPI), les annonces du BODACC et l'historique Sirene. L'étude porte sur les années 2020 à 2025 et sur trois secteurs : construction (43), commerce (47) et restauration (56). Le notebook compare un arbre de décision, une régression logistique et XGBoost.

## Organisation du dépôt

Le [cahier des charges](docs/cahier-des-charges.md) et le [journal des décisions](docs/journal.md) sont dans `docs/`. Le notebook est dans `notebooks/`, la logique de préparation dans `src/`, les commandes dans `batch/`, l'API et la page web dans `app/`, les tests dans `tests/`. Les données brutes, les jeux préparés et les modèles exportés sont créés sous `data/` et ignorés par Git. Leur provenance est décrite dans [data/README.md](data/README.md). Une copie des neuf modèles utilisés par l'interface se trouve dans `app/models/` ; le manifeste des sources est dans `config/source_manifest.json`. Les commandes de travail sont dans le `Makefile`.

## Reproduire les résultats

Les données brutes (environ 4,8 Go) ne sont pas dans le dépôt. Le script récupère le fichier Sirene et les exports BODACC, puis cherche l'archive INPI sur le serveur FTP du compte. Renseigner les trois lignes suivantes dans un fichier `.env` à la racine du projet. Ce fichier est ignoré par Git.

```text
INPI_FTP_USER=identifiant
INPI_FTP_PASSWORD=mot_de_passe
INPI_FTP_HOST=www.inpi.net
```

```bash
make setup
.venv/bin/python batch/download_sources.py
make verify-sources
make reproduce
make test
```

Le téléchargement saute les fichiers déjà présents. Il compare chaque fichier au [cliché utilisé pour le notebook](config/source_manifest.json) et s'arrête si une source a changé. Pour BODACC, l'ordre des lignes n'entre pas dans la comparaison. `make reproduce` reconstruit ensuite les jeux de données et exécute le notebook. Sur macOS, installer aussi OpenMP avec `brew install libomp` pour utiliser XGBoost.

## Interface web

En local, lancer `make setup`, puis `make serve` et ouvrir [l'interface](http://127.0.0.1:8000/). Les données brutes ne sont pas nécessaires pour utiliser les modèles déjà fournis. L'API est documentée sur [la page `/docs`](http://127.0.0.1:8000/docs) et expose `GET /health`, `GET /version` et `POST /predict`.

L'interface permet de choisir le secteur (43, 47 ou 56) et le modèle (CART, régression logistique ou XGBoost). Chaque combinaison utilise la version légère ou historique sélectionnée sur validation dans le notebook. Elle demande trois ratios N−1, et six ratios supplémentaires N−2 et N−3 si le modèle utilise l'historique. Tous les champs affichés sont requis. Saisir `25` pour 25 % ; l'API reçoit les ratios décimaux (`0.25` pour 25 %). Le rang de 0 à 100 situe le dossier parmi ceux de la validation du même secteur et du même modèle, en plaçant les ex æquo au milieu. Ce rang n'est pas une probabilité ni un seuil de décision. Le notebook exporte les modèles dans `data/multisector/serving/`. `make reproduce` met aussi à jour les copies dans `app/models/` ; après une exécution séparée du notebook, utiliser `make package-models`.

### Ouvrir depuis GitHub Codespaces

Dans le dépôt GitHub, cliquer sur **Code → Codespaces → Create codespace on main**, ou [ouvrir directement un Codespace](https://codespaces.new/NainSoyeux/projet_data). La création du Codespace installe les dépendances. Dans son terminal, lancer `make serve`. Dans l'onglet **Ports**, régler la visibilité du port **8000** sur **Public**, puis copier son adresse `https://…-8000.app.github.dev/` pour partager la page. L'interface fonctionne sans téléchargement des 4,8 Go de sources ni identifiants INPI.

L'adresse reste accessible pendant que le Codespace et le serveur tournent. Si le Codespace s'arrête, le relancer puis redémarrer `make serve`. Le port est privé par défaut ; le passage en **Public** permet à toute personne disposant de l'adresse d'ouvrir l'interface.

Après une modification de l'application, arrêter le serveur avec `Ctrl+C`, relancer `make serve`, puis recharger la page.

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"sector":"47","model":"cart","ratios":{"equity_to_assets_n1":0.25,"operating_margin_n1":0.08,"return_on_assets_n1":0.03}}'
```

La CI exécute les tests et valide la structure du notebook sans les données brutes. Le calcul complet se vérifie avec `make reproduce` après récupération des sources.

## Rendu final

Le [rapport](docs/rapport.pdf) reprend les dix sections du rendu, la fiche des modèles, le plan de suivi, l'analyse AI Act et l'annexe IA. Les chiffres proviennent du [notebook](notebooks/defaillance.ipynb) et de son [récapitulatif](docs/resultats-rendu.json), qui contient aussi les intervalles exploratoires, les comparaisons appariées et l'essai conforme. Le [mémo client](docs/memo-client.pdf) présente un scénario en euros explicitement hypothétique. La [fiche individuelle de Mathis](docs/fiche-individuelle-mathis.pdf) décrit son travail. Les [slides PDF](slides/soutenance.pdf) comptent dix pages. Les textes sources des trois documents sont réunis dans [rendu.md](docs/rendu.md).

Après une modification du texte source, `make deliverables` régénère les PDF du rapport, du mémo, de la fiche individuelle et des slides.

