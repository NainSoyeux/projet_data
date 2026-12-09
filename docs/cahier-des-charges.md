# Anticiper la défaillance des entreprises françaises

## Problématique du projet

Quels signaux financiers issus de l'analyse pluriannuelle des comptes annuels publics l'analyste crédit entreprises d'une banque doit-il retenir pour identifier les profils de sociétés françaises dont le taux de premier redressement ou de liquidation judiciaire à douze mois dépasse celui de l'ensemble étudié ?

## Cadrage

1. **Décision** : Sélectionner les signaux financiers à surveiller pour prioriser l'examen des dossiers, en complément des outils existants.
2. **Cible** : Premier jugement BODACC de redressement ou de liquidation judiciaire dans les douze mois suivant la date de prévision.
3. **Métrique** : Mesurer le risque relatif des profils signalés (leur taux de procédure rapporté au taux global), la part des procédures repérées et le nombre d'entreprises signalées.
4. **Garde-fous** : Respecter la disponibilité temporelle des données, valider sur des années ultérieures, considérer les biais de publication et distinguer association et causalité.
5. **Données** : Relier par SIREN les comptes INPI, les jugements BODACC et le profil Sirene, en conservant plusieurs exercices et leurs dates de clôture et de publication.
6. **Plan** :

   - **Mathis — Constitution des données** : extraire, nettoyer et relier les
     données INPI, BODACC et Sirene. Construire une base légère pour les premiers
     essais et une base enrichie intégrant l’historique pluriannuel. Réaliser un
     découpage temporel fixe entre entraînement, validation et test afin d’éviter
     toute fuite d’information.
   - **Romain — Analyse exploratoire** : étudier la qualité, la couverture et les
     biais potentiels des données ; décrire la fréquence des procédures et analyser
     les principaux ratios financiers selon le statut à douze mois.
   - **Mathis — Modèle naïf** : construire un modèle de référence simple et
     interprétable, fondé sur des seuils de ratios financiers, par exemple un arbre
     de décision peu profond (CART), afin d’évaluer la valeur ajoutée des modèles
     plus complexes.
   - **Romain — Modèle best** : entraîner une régression logistique pour estimer la
     probabilité qu’une entreprise connaisse son premier redressement ou sa première
     liquidation judiciaire dans les douze mois.
   - **Mathis — Modèle heavy** : entraîner un modèle XGBoost intégrant
     les ratios financiers, leurs évolutions pluriannuelles et les variables de
     contexte disponibles à la date de prévision.
   - **Romain — Analyse de l’historique et robustesse** : mesurer l’apport des
     variables historiques, interpréter les signaux retenus et vérifier la stabilité
     des résultats selon le secteur d’activité, la taille et la période.
   - **Mathis et Romain — Évaluation et restitution** : comparer les trois modèles
     sur le jeu de test jamais utilisé, à l’aide du rappel, de la précision et du
     taux de procédure parmi les entreprises signalées ; formuler les limites et
     les recommandations d’usage métier.

## Qui sommes-nous ?

**Persona.** Nous incarnons une société d'analyse financière. Nos clients potentiels sont des banques et des investisseurs. Dans ce projet, l'analyste crédit entreprises d'une banque utilise les signaux financiers identifiés pour prioriser l'examen des dossiers, en complément de ses dispositifs existants de gestion du risque crédit. Le responsable du risque crédit entreprises de cette banque signe le cahier des charges et valide les seuils retenus ainsi que leurs conditions d'utilisation.

### Membres du groupe

**Mathis Lucas.** Après deux années de classe préparatoire MP, j'ai intégré Centrale Méditerranée. Je suis actuellement en dernière année dans la filière DDEFI, spécialisation Data & Décision, et j'ai effectué un échange universitaire à Séville en génie industriel. Je souhaite travailler dans le conseil en transformation digitale, notamment sur des projets de data et d'intelligence artificielle. J'ai choisi cette filière pour développer mes compétences en statistiques, en optimisation et en machine learning afin de répondre à des problématiques concrètes d'aide à la décision. Je m'intéresse à la finance, à l'économie, aux investissements et à l'exploitation des données financières. Je pratique également le sport et la production musicale.

**Romain Lafont.** Je suis actuellement en dernière année à Centrale Méditerranée, école d’ingénieurs que j’ai intégrée après deux années de classes préparatoires scientifiques (PCSI/PC). Au cours de ma formation d’ingénieur généraliste, j’ai développé un intérêt particulier pour l’économie et la finance, que j’ai approfondi lors d’un échange universitaire à Bologne, avant de me spécialiser en finance d’entreprise.
Je souhaite aujourd’hui m’orienter vers les métiers du capital-investissement, qui me permettraient de conjuguer mes compétences financières et ma compréhension des enjeux techniques et opérationnels des entreprises afin d’évaluer leur potentiel, de construire des convictions d’investissement et d’accompagner les entrepreneurs dans leur développement.



**Avant la remise :** Un courriel distinct doit présenter le projet et les deux membres à l'enseignant.
