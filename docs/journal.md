# Journal des décisions

## 19 décembre 2026

- La logique de préparation est placée dans `src/`, les commandes dans `batch/` et le notebook dans `notebooks/` pour suivre la structure demandée au rendu.
- Les neuf modèles nécessaires à l'interface sont copiés dans `app/models/` par `make reproduce` ou `make package-models`. Cela permet de lancer la démonstration sans télécharger les sources dans un Codespace.
- Le serveur reste lancé manuellement avec `make serve`. Le partage du port 8000 est réglé dans Codespaces par la personne qui ouvre la démonstration.
- Le rendu final distingue résultats mesurés et hypothèses économiques. Au budget de revue de 10 %, les chiffres du rapport viennent du jeu test du notebook ; les coûts de 200 € par revue et la valeur de 10 000 € par détection sont un scénario à valider avec la banque.
- Un bootstrap exploratoire par SIREN fournit des intervalles de rappel sur test. Le rapport signale explicitement les analyses non réalisées : test corrigé, prédiction conforme et validation prospective. La fiche individuelle est soumise à la relecture de Mathis.
