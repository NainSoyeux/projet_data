# Journal des décisions

## 19 décembre 2026

- La logique de préparation est placée dans `src/`, les commandes dans `batch/` et le notebook dans `notebooks/` pour suivre la structure demandée au rendu.
- Les neuf modèles nécessaires à l'interface sont copiés dans `app/models/` par `make reproduce` ou `make package-models`. Cela permet de lancer la démonstration sans télécharger les sources dans un Codespace.
- Le serveur reste lancé manuellement avec `make serve`. Le partage du port 8000 est réglé dans Codespaces par la personne qui ouvre la démonstration.
