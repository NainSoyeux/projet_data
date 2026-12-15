# Anticiper la défaillance des entreprises françaises

## Problématique du projet

Quels signaux financiers issus de l'analyse pluriannuelle des comptes annuels publics l'analyste crédit entreprises d'une banque doit-il retenir pour identifier les profils de sociétés françaises dont le taux de premier redressement ou de liquidation judiciaire à douze mois dépasse celui de l'ensemble étudié ?

## Cadrage

1. **Décision** : Repérer les signaux financiers associés à une première procédure en N et évaluer leur intérêt pour prioriser l'examen des dossiers.
2. **Cible** : 1 si la première ouverture observée de redressement ou liquidation survient en N, 0 sinon ; une ligne par entreprise et année cible.
3. **Métrique** : Comparer le risque relatif des dossiers signalés, la part des premières procédures repérées et le nombre de dossiers à examiner.
4. **Garde-fous** : Étude rétrospective ; bilan N−1 déposé en N admis, première procédure observée depuis 2017 et publications BODACC tardives possibles.
5. **Données** : Bilans INPI de N−3 à N−1, procédures BODACC en N et historique Sirene ; secteurs 43, 47 et 56, années 2020 à 2025, CSV unique.
6. **Plan** :
   - **Mathis — Constitution des données** : extraire, nettoyer et relier les
     données INPI, BODACC et Sirene. Construire un CSV unique conservant
     les postes financiers de N−3 à N−1. Réaliser un découpage fixe par entreprise pour créer des jeux d'entraînement, validation et de test, sans présence d'un SIREN dans plusieurs jeux.
   - **Romain — Analyse exploratoire** : étudier la qualité, la couverture et les
     biais potentiels des données, décrire la fréquence des premières procédures par secteur et année et analyser les principaux ratios financiers selon le statut.
   - **Mathis — Modèle naïf** : construire un modèle de référence simple et
     interprétable, fondé sur des seuils de ratios financiers, par un arbre de décision peu profond (CART)
   - **Romain — Modèle best** : entraîner une régression logistique par secteur pour estimer la probabilité d'une première ouverture en année N.
   - **Mathis — Modèle heavy** : entraîner un modèle XGBoost intégrant
     les ratios financiers, leurs évolutions de N−3 à N−1 et les variables de
     contexte retenues dans l'étude.
   - **Romain — Analyse de l’historique et robustesse** : mesurer l’apport des
     variables historiques, interpréter les signaux retenus et vérifier la stabilité des résultats par année et taille.
   - **Mathis et Romain — Évaluation et restitution** : comparer les trois modèles sur le jeu de test, à l’aide du rappel, de la précision et du taux de procédure parmi les entreprises signalées, formuler les limites et les recommandations d’usage métier.

## Qui sommes-nous ?

**Persona.** Nous incarnons une société d'analyse financière. Nos clients potentiels sont des banques et des investisseurs. Dans ce projet, l'analyste crédit entreprises d'une banque utilise les signaux financiers identifiés pour prioriser l'examen des dossiers, en complément de ses dispositifs existants de gestion du risque crédit. Le responsable du risque crédit entreprises de cette banque signe le cahier des charges et valide les seuils retenus ainsi que leurs conditions d'utilisation.

### Membres du groupe

**Mathis Lucas.** Après deux années de classe préparatoire MP, j'ai intégré Centrale Méditerranée. Je suis actuellement en dernière année dans la filière DDEFI, spécialisation Data & Décision, et j'ai effectué un échange universitaire à Séville en génie industriel. Je souhaite travailler dans le conseil en transformation digitale, notamment sur des projets de data et d'intelligence artificielle. J'ai choisi cette filière pour développer mes compétences en statistiques, en optimisation et en machine learning afin de répondre à des problématiques concrètes d'aide à la décision. Je m'intéresse à la finance, à l'économie, aux investissements et à l'exploitation des données financières. Je pratique également le sport et la production musicale.

**Romain Lafont.** Je suis actuellement en dernière année à Centrale Méditerranée, école d’ingénieurs que j’ai intégrée après deux années de classes préparatoires scientifiques (PCSI/PC). Au cours de ma formation d’ingénieur généraliste, j’ai développé un intérêt particulier pour l’économie et la finance, que j’ai approfondi lors d’un échange universitaire à Bologne, avant de me spécialiser en finance d’entreprise.
Je souhaite aujourd’hui m’orienter vers les métiers du capital-investissement, qui me permettraient de conjuguer mes compétences financières et ma compréhension des enjeux techniques et opérationnels des entreprises afin d’évaluer leur potentiel, de construire des convictions d’investissement et d’accompagner les entrepreneurs dans leur développement.

**Avant la remise :** Un courriel distinct doit présenter le projet et les deux membres à l'enseignant.
