# Anticiper la défaillance des entreprises

[Notebook](main.ipynb) · [Cahier des charges](docs/cahier-des-charges.md)

Projet de machine learning pour identifier, à partir des comptes annuels publics pluriannuels, les entreprises dont le risque d'une première ouverture observée de redressement ou de liquidation judiciaire dépasse celui de leur secteur. Croisement des données INPI, BODACC et Sirene sur les années cibles 2020 à 2025, préparation d'un CSV entreprise–année et comparaison de modèles entraînés séparément pour la construction (43), le commerce (47) et la restauration (56).

**Jalon 1 — Constitution de la base : validé.** Le CSV local contient 291 684 observations entreprise–année, chacune avec les bilans clos en N−3, N−2 et N−1 et une cible en N. L'étude est rétrospective : un bilan N−1 déposé pendant N est admis.
