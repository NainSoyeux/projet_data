# Cahier des charges — Anticiper la défaillance des entreprises françaises

## Question du projet, en une phrase

Quels dossiers parmi les sociétés françaises disposant de comptes annuels publics l'analyste financier de Vigie Partenaires doit-il examiner en priorité pour repérer la plus grande part des premières ouvertures de redressement ou de liquidation judiciaire dans les douze mois suivants, en ne contrôlant que 5 % des dossiers ?

Cette question fixe la **décision** (quels dossiers examiner), la **mesure** (la part des défaillances repérées), le **périmètre** (les sociétés françaises avec comptes annuels publics et un horizon de douze mois) et le **responsable** (l'analyste financier de Vigie Partenaires).

## Lignes 1 à 5 du cahier des charges

### Ligne 1 — La décision

À une date de prédiction donnée, l'analyste financier de Vigie Partenaires choisit les entreprises qu'il examinera en priorité. Pour un client pilote, ce classement pourra servir à surveiller ses clients et fournisseurs, sous réserve de disposer de la liste de ces partenaires. Le système sert à organiser une revue humaine, sans décider seul d'une relation commerciale.

### Ligne 2 — La cible

Le premier périmètre comprend les sociétés françaises identifiées par un SIREN, ayant des comptes annuels individuels publics, exprimés en euros et disponibles à la date de prédiction. Les comptes consolidés d'un groupe sont exclus. L'unité d'étude est **une entreprise à une date de prédiction**.

La variable à prédire vaut 1 si un **premier jugement d'ouverture de redressement ou de liquidation judiciaire** intervient pendant les douze mois suivant cette date, et 0 si aucun de ces jugements n'intervient pendant une période de suivi complète de douze mois. Une sauvegarde seule n'est pas une défaillance dans ce projet. Une entreprise déjà concernée par un jugement de défaillance dans l'historique étudié est exclue. Un redressement suivi d'une liquidation pendant l'horizon est compté comme un seul événement.

Cette cible est une trace juridique datée. Elle ne mesure ni les factures effectivement impayées à un partenaire, ni les ruptures de livraison sans jugement de redressement ou de liquidation.

L'objectif opérationnel est de repérer davantage de futures défaillances que la règle simple fondée sur le secteur et la taille, à capacité d'examen égale. Aucun seuil de performance chiffré n'est annoncé avant la constitution d'un échantillon de référence fiable.

### Ligne 3 — La métrique

La métrique principale est le **rappel à 5 % des dossiers examinés** :

> Nombre d'entreprises défaillantes dans les 5 % de dossiers les mieux classés ÷ nombre total d'entreprises défaillantes dans la population évaluée.

Pour chaque date de prédiction, les dossiers sont classés selon leur score ; le budget d'examen est fixé à 5 % des entreprises éligibles. La règle simple et les modèles sont comparés sur **les mêmes entreprises**, avec ce même budget et sur une période récente gardée à part. La précision parmi les 5 % signalés est également rapportée, car elle indique la proportion de dossiers examinés qui feront effectivement défaillance. Les effectifs et le taux de défaillance de la population évaluée accompagnent ces résultats.

La **mesure métier** est le rappel à 5 % : elle indique ce que l'analyste peut détecter avec une capacité de revue limitée. La **mesure technique** utilisée pour comparer les modèles pendant leur mise au point est l'aire sous la courbe précision-rappel (*average precision*), adaptée à une cible rare. Le rappel à 5 % et la précision à 5 % sont ensuite rapportés sur la période finale tenue à l'écart.

### Ligne 4 — Les garde-fous

- **Aucune fuite temporelle** : seules les informations effectivement disponibles à la date de prédiction entrent dans les variables du modèle ; la date de clôture d'un exercice ne suffit pas à prouver que ses comptes étaient déjà publiés.
- **Évaluation chronologique** : l'entraînement utilise des périodes anciennes et l'évaluation finale une période ultérieure jamais utilisée pour choisir les variables, les modèles ou le seuil de 5 %.
- **Suivi complet** : une absence de défaillance n'est attribuée qu'après douze mois observables dans BODACC ; les dossiers sans suivi suffisant sont écartés de l'évaluation.
- **Qualité des rapprochements** : contrôle des SIREN, des doublons de dépôts, des dates, des corrections et des valeurs manquantes. Les comptes sélectionnés, leurs dates et les exclusions sont documentés.
- **Utilité et limites** : publier aussi la précision à 5 %, les faux positifs, les résultats par secteur et taille lorsque les effectifs le permettent, et l'ancienneté des comptes. Une méthode complexe sans gain démontré sur la règle simple ne sera pas présentée comme une amélioration.
- **Arrêt et validation** : suspendre l'usage du score si les dates ou les rapprochements ne permettent pas une évaluation fiable, ou si le rappel à 5 % est inférieur à celui de la règle simple sur la période finale. Camille Durand, directrice financière du client pilote dans la persona, valide tout seuil et tout usage opérationnel ; un analyste revoit chaque dossier signalé.

### Ligne 5 — Les données

| Source | Rôle dans le projet | Informations nécessaires |
| --- | --- | --- |
| INPI | Décrire la situation financière connue à la date de prédiction | SIREN, exercice, dépôt et disponibilité des comptes, comptes individuels, chiffre d'affaires, dettes, trésorerie, résultat et postes permettant de calculer les ratios |
| BODACC | Établir la défaillance observée dans les douze mois | SIREN, type de jugement, date du jugement et annonces permettant d'identifier le premier événement |
| Sirene (Insee) | Définir le profil et le périmètre de l'entreprise | SIREN, activité, date de création, forme juridique, historique administratif et, si correctement datés, effectifs |

Le rapprochement se fait par SIREN. Un jeu de données conserve **une ligne par entreprise et date de prédiction**, la provenance des pièces, les dates de disponibilité, les règles de sélection et les motifs d'exclusion. La taille utilisée par la règle simple sera définie à partir d'une information disponible à cette date, par exemple une tranche de chiffre d'affaires ; les effectifs ne seront employés que si leur datation est vérifiée. Le volume de documents INPI mentionné dans le cadrage initial est un volume de pièces à examiner, pas un nombre d'entreprises éligibles déjà établi.

Pour chaque source, la fiche de données consignera aussi la licence de réutilisation applicable et la date d'extraction avant la constitution du jeu final.

## Ligne 6 — Le plan, les jalons et la répartition des tâches

| Niveau | Méthode prévue | Ce qu'elle permet de vérifier |
| --- | --- | --- |
| *Naive* | Règle de risque fondée sur les taux historiques de défaillance par secteur et tranche de taille, calculés sur les périodes d'entraînement | Disposer d'une référence simple et reproductible |
| *Best* | Modèle statistique simple, par exemple une régression logistique, sur des ratios financiers, leur évolution lorsqu'elle est disponible et l'ancienneté des comptes | Mesurer le gain d'une combinaison explicable des variables |
| *Heavy* | Modèle d'apprentissage automatique plus flexible, par exemple des arbres de décision renforcés, avec réglage limité aux données d'entraînement | Vérifier si une méthode plus complexe apporte un gain réel sur la période finale |

| Jalon | Livrable vérifiable | Responsable |
| --- | --- | --- |
| J1 — Cadrage | Question, six lignes du cahier des charges, persona, présentations de l'équipe et courriel à l'enseignant | Mathis Lucas et Romain Lafont ; répartition à compléter |
| J2 — Données | Extrait INPI–BODACC–Sirene rapproché, règles d'éligibilité et contrôles de dates documentés | Mathis Lucas et Romain Lafont ; répartition à compléter |
| J3 — Référence | Jeu d'entraînement et période finale définis, règle *naive* exécutée et rappel/précision à 5 % calculés | Mathis Lucas et Romain Lafont ; répartition à compléter |
| J4 — Comparaison | Modèles *best* et *heavy* évalués sur le même échantillon, avec analyse des erreurs et de l'incertitude | Mathis Lucas et Romain Lafont ; répartition à compléter |
| J5 — Restitution | Tableau de consultation des scores, rapport de résultats et limites, code et paramètres reproductibles | Mathis Lucas et Romain Lafont ; répartition à compléter |

La remise de J1 doit être poussée dans le dépôt GitHub partagé avant le **16 décembre 2026 à 23 h 59**. Pour bénéficier de l'éventuel bonus, elle doit l'être **avant le mardi 15 décembre 2026**.

## Qui sommes-nous ?

### 1. Persona du projet

- **Entreprise incarnée par l'équipe** : Vigie Partenaires, cabinet fictif d'analyse financière des entreprises. Mathis Lucas et Romain Lafont y incarnent deux analystes financiers.
- **Client ou interlocuteur** : Manufacture Horizon, entreprise industrielle française fictive dont la direction financière souhaite surveiller ses clients et fournisseurs. La liste de ces partenaires n'est pas encore une donnée du projet ; le prototype est évalué d'abord sur les sociétés françaises éligibles définies à la ligne 2.
- **Personne qui signe et valide le projet** : Camille Durand, directrice financière fictive de Manufacture Horizon. Elle valide la capacité de revue de 5 %, le seuil d'usage et toute mise en service après lecture des résultats et limites.
- **Usage prévu** : aider un analyste à prioriser l'examen de partenaires commerciaux exposés à un risque de défaillance judiciaire ; vérifier l'utilité de cette priorisation auprès d'un utilisateur.

### 2. Personnes réelles

| Membre | Parcours | Métier visé | Pourquoi cette filière | Centres d'intérêt | Travail dans le projet |
| --- | --- | --- | --- | --- | --- |
| Mathis Lucas | À compléter par Mathis | À compléter par Mathis | À compléter par Mathis | À compléter par Mathis | À répartir avec Romain |
| Romain Lafont | À compléter par Romain | À compléter par Romain | À compléter par Romain | À compléter par Romain | À répartir avec Mathis |

**À compléter avant la remise** : les deux membres doivent renseigner leurs présentations personnelles et attribuer nominativement les tâches et jalons. La consigne rend cette partie et le plan obligatoires pour l'acceptation du jalon.

## Sources du cadrage

Ce cahier des charges reprend le cadrage du projet établi le 5 décembre 2026, notamment sa définition de la défaillance, ses trois sources publiques, son horizon de douze mois et sa comparaison chronologique des méthodes.
