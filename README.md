# Anticiper la défaillance des entreprises

[Notebook](main.ipynb) · [Cahier des charges](docs/cahier-des-charges.md) · [Sources et reproduction](docs/sources.md)

Projet de machine learning pour identifier, à partir des comptes annuels publics pluriannuels, les entreprises dont le risque d'une première ouverture observée de redressement ou de liquidation judiciaire dépasse celui de leur secteur. Croisement des données INPI, BODACC et Sirene sur les années cibles 2020 à 2025, préparation d'un CSV entreprise–année et comparaison de modèles entraînés séparément pour la construction (43), le commerce (47) et la restauration (56).

## Reproduction

Le même flux sert à tous les modèles : construire le panneau, préparer les jeux sectoriels, puis exécuter les analyses. Placer d'abord dans `data/sources/` les onze fichiers décrits dans [la documentation des sources](docs/sources.md). Ces données volumineuses ne sont pas dans Git. Leurs empreintes sont figées dans `config/source_manifest.json`.

```bash
make setup
make verify-sources
make reproduce
make test
```

`make reproduce` installe les dépendances, reconstruit les données, vérifie la configuration du CART puis exécute le notebook. Le CART, la régression logistique, XGBoost et les contrôles de robustesse sont tous calculés dans le notebook. Sur macOS, XGBoost exige aussi la bibliothèque système OpenMP (`brew install libomp`). Un clone seul ne suffit pas tant que les sources ne sont pas fournies. Le notebook décrit les limites temporelles de l'étude.

