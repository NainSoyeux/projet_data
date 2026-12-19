<!-- DOCUMENT: rapport -->
# Anticiper la défaillance des entreprises françaises

**Mathis Lucas et Romain Lafont — 19 décembre 2026.** Nous avons construit ce classement pour aider un analyste à choisir les dossiers qu'il examinera en priorité. Les résultats viennent du jeu test du [notebook](../notebooks/defaillance.ipynb) et sont repris dans [resultats-rendu.json](resultats-rendu.json). Notre étude est rétrospective : elle ne démontre pas qu'une alerte aurait pu être donnée à temps dans chaque cas.

## 1. Cadrage

Une banque veut prioriser les dossiers à examiner lorsqu'une première procédure de redressement ou de liquidation judiciaire est susceptible de survenir dans l'année cible N. L'unité statistique est une entreprise pour une année. La cible vaut 1 lorsque cette première procédure est observée en N. À capacité d'examen fixée à 10 % des dossiers, nous comparons le rappel, la précision, le lift et le nombre d'alertes. La décision envisagée est une revue humaine supplémentaire. Source : [cahier des charges](cahier-des-charges.md).

## 2. Données et fuite temporelle

Le panneau combine comptes annuels publics INPI (N−3 à N−1), historique Sirene et annonces de procédures BODACC pour trois secteurs NAF, 43, 47 et 56, et les années cibles 2020 à 2025. Les données et leurs limites sont détaillées dans [data/README.md](../data/README.md). Le découpage train, validation, test est fixé par entreprise : un même SIREN ne figure pas dans deux jeux. Imputation, bornage et normalisation sont appris sur train seulement. Le jeu test compte 16 657 dossiers et 99 procédures en 43, 17 536 et 76 en 47, 9 494 et 62 en 56 (résultats, clés `n` et `positives`).

La disponibilité *au moment de la décision* n'est pas démontrée : 216 707 bilans N−1 sur 247 997 dans train et validation (87,4 %) sont déposés pendant N, dont 334 sur 1 171 entreprises avec procédure le jour du jugement ou après. Source : notebook, section « Contrôle chronologique », calcul `batch/audit_timing.py`. Cette incertitude peut surestimer les performances d'une alerte anticipée. Les entreprises sans trois bilans exploitables sont exclues.

## 3. Méthodes

Le CART peu profond fournit une règle lisible sur trois ratios de N−1. La régression logistique teste des versions légère et historique. XGBoost teste également les deux versions avec les évolutions N−3 à N−1. Les modèles sont ajustés sur train et sélectionnés sur validation ; le test est réservé à la comparaison. Les ratios sont fonds propres sur actif, marge d'exploitation et résultat net sur actif, avec indicateurs de manque et transformations apprises sur train. Source : notebook, sections 3 à 5 et `src/prepare_models.py`.

## 4. Comparaison sur données jamais vues

Nous avons comparé les trois modèles sur le même jeu test, en examinant les 10 % de dossiers les mieux classés dans chaque secteur. En construction, la logistique retrouve 50 des 99 procédures (50,5 % de rappel), contre 45,2 attendues pour le CART et 48 pour XGBoost. Dans le commerce, le CART en retrouve 36,4 attendues sur 76 (47,9 %), devant XGBoost à 36. En restauration, les trois modèles sont presque à égalité, autour de 22 procédures sur 62. Le tableau complet figure dans `resultats-rendu.json` et dans le notebook, cellule 62.

Les comptes fractionnaires viennent des ex æquo du CART à la frontière des 10 % : nous répartissons les places restantes entre les dossiers de même score. Pour apprécier l'incertitude, nous avons rééchantillonné les entreprises par SIREN 500 fois. L'intervalle exploratoire à 95 % du rappel est de 41,1 à 61,1 % pour la logistique en 43, de 36,6 à 58,9 % pour le CART en 47 et de 24,2 à 46,4 % pour le CART en 56. Ces intervalles sont dans `resultats-rendu.json`, clé `uncertainty`.

Nous avons aussi comparé les listes concrètes d'alertes deux à deux sur les cas positifs, par un test exact de McNemar, puis corrigé les neuf comparaisons par la méthode de Holm. Toutes les valeurs p corrigées valent 1,0 (`resultats-rendu.json`, clé `paired_tests`). Nous ne pouvons donc pas établir qu'un modèle repère davantage de procédures que les autres à ce budget. Ce test reste exploratoire : les modèles ont déjà été commentés à partir du même jeu test.

## 5. Seuil et coût

Le seuil actuel est un **budget de revue**, 10 % par secteur, et non une probabilité de défaut. Cela représente 1 666 + 1 754 + 949 = **4 369 alertes** sur le test. Le choix de travail est logistique en 43, CART en 47 et CART en 56, mais aucun seuil opérationnel n'a été validé par une banque. Le test de robustesse à 5 % et 20 % modifie parfois le modèle en tête : voir notebook, cellule 67, et `data/multisector/robustness.json`. Le coût d'une revue et la valeur d'une détection doivent être confirmés avant de fixer un budget réel.

## 6. Prédiction conforme

Nous avons essayé une méthode conforme par classe sur les modèles retenus, avec un objectif de couverture de 90 %. Les entreprises du test ont été séparées par SIREN : 40 % pour fixer les seuils de calibration, 60 % pour mesurer les ensembles obtenus. Sur cette seconde partie, la couverture observée est de 90,3 % en 43, 91,0 % en 47 et 91,9 % en 56. La couverture des procédures est respectivement 95,3 %, 100 % et 100 %, sur seulement 64, 50 et 34 cas positifs (`resultats-rendu.json`, clé `conformal`).

Cette couverture ne signifie pas que l'outil sait conclure sur chaque dossier. Les ensembles contiennent les deux réponses possibles dans 66,7 % des cas en 43, 90,8 % en 47 et 91,7 % en 56. Dans ces cas, il doit s'abstenir. Le rang de l'interface reste distinct de cette analyse et ne devient pas une probabilité. Comme le jeu test a déjà servi à discuter les modèles et que plusieurs années d'une entreprise peuvent rester corrélées, cette expérience n'établit pas une garantie pour de futurs dossiers. Il faudrait une calibration indépendante sur des données ultérieures avant d'intégrer une abstention à l'API.

## 7. Équité

Nous avons comparé les rappels par année et par taille d'entreprise, approchée par l'actif N−1 (notebook, cellule 69). Pour les modèles de travail, le rappel des petites entreprises est de 25/39 en construction, 17/38 dans le commerce et 9/23 en restauration ; pour les grandes, il est de 16/34, 3/10 et 4/16. Ces écarts méritent une revue, mais les groupes comptent peu de procédures. En restauration, le CART ne retrouve aucune des six procédures de 2020. Ces découpages ne sont pas des groupes protégés et les entreprises sans trois bilans ne figurent pas dans l'étude. Nous ne pouvons donc pas conclure à l'équité du système ; un pilote devrait mesurer la couverture des entreprises exclues et faire définir les groupes pertinents par le client.

## 8. Suivi

Nous proposons un suivi par secteur dès le pilote. Chaque mois, l'équipe données contrôle les dates de disponibilité et la part de dossiers exclus ; si plus de 5 % des dossiers proposés n'ont pas d'historique exploitable ou de date vérifiable, elle suspend leur classement et documente la cause. La validation modèle compare la distribution des trois ratios à la référence d'entraînement : un PSI supérieur à 0,10 déclenche une revue, supérieur à 0,20 une suspension jusqu'à décision. Pour éviter un indicateur instable, elle ne calcule le PSI que sur au moins 1 000 dossiers du secteur, sinon elle regroupe plusieurs mois. Après douze mois, elle compare le rappel et la précision au pilote de référence. Ces seuils sont des règles de départ à faire approuver et recalibrer sur données prospectives, pas des limites déduites du test.

## 9. Valeur en euros

Le [mémo client](memo-client.pdf) illustre un **scénario**, pas un gain estimé : 200 € par dossier examiné et 10 000 € de valeur par procédure détectée. Pour 108,2 procédures attendues et 4 369 alertes, la valeur brute hypothétique est 1 082 000 €, le coût 873 800 €, le solde **208 200 €** sur le volume du test. Le point mort est environ **8 076 €** par procédure détectée. Ces montants ne sont pas observés dans les sources ; le client doit fournir ses coûts, sa capacité et une estimation du gain causal.

## 10. Limites et décision

Le dépôt tardif des bilans, la couverture partielle des entreprises, les publications BODACC retardées, le faible nombre de cas par année et l'absence de validation temporelle empêchent de recommander un déploiement. Le score sert à prioriser une analyse humaine, jamais à refuser automatiquement un crédit. Étape suivante : vérifier la disponibilité réelle des informations à une date d'alerte définie, tester des années futures, calibrer l'incertitude et faire valider les coûts par la banque.


---

## Annexes du rapport


### A. Fiche des modèles de classement

**Usage prévu.** Priorisation de l'examen humain de dossiers d'entreprises françaises des secteurs NAF 43, 47 et 56. **Usage exclu.** Décision automatique de crédit, probabilité de défaut individuelle ou généralisation à d'autres secteurs.

**Cible et données.** Première ouverture observée de redressement ou liquidation en année N, parmi les entreprises avec trois bilans publics exploitables. INPI, BODACC et Sirene, années cibles 2020–2025. Découpage train / validation / test par SIREN, transformations apprises sur train. Voir rapport ci-dessus, sections 2 et 3.

**Modèles.** Un CART, une régression logistique et un XGBoost par secteur. La version légère utilise trois ratios N−1 ; la version historique ajoute les ratios N−2 et N−3 et leurs évolutions. La version servie est choisie sur validation. Neuf artefacts sont versionnés dans `app/models/` et chargés par l'API.

**Résultats sur test au budget de 10 %.** En construction, la logistique atteint 50,5 % de rappel attendu et 3,00 % de précision. Dans le commerce, le CART atteint 47,9 % et 2,07 %. En restauration, le CART atteint 35,2 % et 2,30 %. Source : résultats du rendu (`resultats-rendu.json`), clés `recall_pct` et `precision_pct`. Les intervalles exploratoires à 95 % sur le rappel sont respectivement 41,1–61,1 %, 36,6–58,9 % et 24,2–46,4 % ; voir la clé `uncertainty`. Aucun des neuf tests appariés ne reste significatif après correction de Holm (`paired_tests`).

**Sortie de l'interface.** Rang 0–100 par rapport aux scores de validation du même secteur et modèle. Ce rang n'est pas une probabilité calibrée. Les modèles pondérés peuvent produire des probabilités brutes mal calibrées.

**Limites.** Disponibilité tardive des comptes, sélection des entreprises couvertes, faibles effectifs de procédures dans certains sous-groupes, stabilité temporelle non démontrée, équité non évaluée pour les groupes protégés. L'essai conforme s'abstient très souvent. Latence de service non mesurée sur machine de référence. Une validation indépendante et prospective est requise avant usage opérationnel.

### B. Analyse des écarts AI Act

**Périmètre.** Le prototype classe des dossiers pour prioriser une revue humaine dans un contexte de crédit aux entreprises. La qualification juridique précise dépendrait du destinataire, de l'usage réel et du texte applicable à la date du pilote. Cette note décrit les écarts documentaires ; elle ne conclut pas à une conformité.

Les points à documenter avant un usage bancaire sont les suivants :

- **Périmètre.** Faire signer au client les secteurs couverts, la finalité du classement et les usages interdits.
- **Données.** Vérifier les droits de réutilisation, la disponibilité effective de chaque bilan et les entreprises exclues.
- **Performance.** Compléter la comparaison exploratoire par un test temporel indépendant et l'analyse des sous-groupes pertinents.
- **Supervision.** Définir qui examine un dossier, peut ignorer le score ou suspendre le service, et comment ces décisions sont tracées.
- **Traçabilité.** Relier chaque réponse au modèle, aux données d'entraînement et à la version de l'API.
- **Suivi.** Fixer des seuils d'alerte sur données pilotes, des responsables et un processus d'incident.

**Conclusion.** Le dépôt permet une démonstration rétrospective, pas un déploiement conforme. Un responsable juridique et une équipe de validation indépendante devront qualifier l'usage exact et contrôler les exigences applicables avant un pilote réel. Source juridique à consulter lors de cette qualification : [règlement (UE) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj).

### C. Plan de suivi proposé

Pendant un pilote, l'équipe données suivra chaque mois la part des bilans disponibles à la date d'alerte et celle des dossiers écartés faute de trois bilans. La validation modèle comparera, par secteur, la distribution des ratios et des rangs à la référence. Le responsable des analystes mesurera le volume d'alertes, le temps de revue et son coût réel. Après douze mois d'observation, une équipe indépendante comparera le rappel et la précision au processus actuel.

Les seuils provisoires du pilote sont une revue à PSI supérieur à 0,10 et une suspension à PSI supérieur à 0,20, sur au moins 1 000 dossiers du secteur ; plus de 5 % de dossiers sans historique ou date vérifiable suspend le classement de ces dossiers. Ils devront être recalibrés sur les premières données prospectives. Le responsable du risque crédit signe la décision d'ouverture, de maintien ou d'arrêt du pilote. Les changements de modèle nécessitent une nouvelle validation sur une période future.

### D. Annexe sur l’usage de l’IA

L'assistance IA a servi à la réorganisation du dépôt, à la rédaction initiale de documents et à la vérification de calculs simples. Les chiffres de performance sont repris des sorties du notebook, et les hypothèses économiques sont identifiées comme telles dans le mémo.

Deux propositions automatisées ont été corrigées pendant le projet :

1. Une première présentation du score pouvait laisser croire à une probabilité de procédure. Le code et l'interface affichent désormais un rang relatif aux dossiers de validation du même secteur et modèle. La fiche du modèle explique que ce rang n'est pas calibré.
2. Une première configuration de Codespaces reposait sur un Dockerfile supplémentaire. Après vérification du besoin, la configuration a été réduite à un seul fichier `devcontainer.json` utilisant une image Python existante.

Ces exemples portent sur la formulation et le déploiement. Ils ne constituent pas une validation indépendante des modèles, des coûts ou de la conformité juridique. La revue finale des textes et des chiffres relève des auteurs du projet.

<!-- DOCUMENT: memo -->
# Mémo au responsable du risque crédit entreprises

Nous proposons un pilote limité aux secteurs 43, 47 et 56, dans lequel le score aide les analystes à choisir les dossiers à examiner. Il ne doit ni décider d'un crédit ni être présenté comme une probabilité de défaut.

Sur notre jeu test, examiner les 10 % de dossiers les mieux classés dans chaque secteur représente 4 369 revues. Nous aurions ainsi repéré environ 108,2 premières procédures : 50 avec la logistique en construction, 36,4 attendues avec le CART dans le commerce et 21,8 dans la restauration. Les décimales correspondent aux ex æquo du CART à la frontière de sélection. Ces effectifs proviennent de `resultats-rendu.json`.

Pour donner un ordre de grandeur à discuter, nous avons posé un coût de 200 € par revue et une valeur de 10 000 € par procédure repérée. Sur le volume du test, cela donnerait 1 082 000 € de valeur brute, 873 800 € de coût d'examen et un solde de **208 200 €**. Le point mort est d'environ **8 076 € par détection**. Ces montants sont des hypothèses, pas des coûts fournis par une banque ni un gain démontré. Avec une valeur par détection plus faible, le solde pourrait devenir négatif.

Avant ce pilote, il faut fixer la date d'alerte, vérifier quels bilans sont alors disponibles et connaître la capacité réelle de revue des analystes. Nous proposons de comparer prospectivement le processus actuel et le processus assisté, avec une répartition et une règle d'arrêt décidées à l'avance. Les coûts de revue seront mesurés pendant l'essai.

La principale réserve concerne le calendrier : beaucoup de bilans N−1 ont été déposés pendant l'année cible, parfois après la procédure. Nous ne savons pas si les mêmes alertes auraient été possibles en temps réel. Une validation temporelle et indépendante est nécessaire avant tout déploiement.

<!-- DOCUMENT: fiche -->
# Fiche individuelle — Mathis Lucas

J'ai construit la chaîne de données à partir des comptes annuels INPI, de l'historique Sirene et des annonces BODACC. Le point le plus délicat a été de relier ces sources sans perdre la chronologie : pour chaque entreprise et année cible, nous conservons les comptes des trois exercices précédents et la première procédure observée. J'ai fixé le découpage par SIREN pour qu'une même entreprise ne se retrouve pas à la fois dans l'entraînement et dans le test. J'ai aussi rendu les étapes de préparation exécutables par les commandes du dépôt.

Pour le modèle de référence, j'ai travaillé sur un CART peu profond. Ses règles sont faciles à expliquer à un analyste ; j'ai préféré comparer plusieurs arbres sur validation plutôt que choisir une profondeur à partir du test. J'ai ensuite travaillé sur XGBoost pour voir si les interactions entre ratios et leur évolution sur trois exercices apportaient quelque chose. À budget égal de 10 % des dossiers, son avantage n'est pas constant selon le secteur. Cette comparaison m'a appris à regarder les procédures réellement repérées, les fausses alertes et la simplicité du modèle, plutôt qu'un seul score.

J'ai contrôlé les empreintes des fichiers sources, la construction du panneau, la séparation des SIREN entre jeux et l'exécution des tests. La revue des dates de dépôt a changé ma lecture du résultat : un bilan N−1 peut arriver après l'ouverture de la procédure. Je considère donc le classement comme une aide à la revue humaine dans une étude rétrospective. Avant d'en faire une alerte opérationnelle, je voudrais vérifier que chaque information était disponible à la date où l'analyste aurait dû agir.
