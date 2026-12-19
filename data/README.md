# Sources de données

Les fichiers bruts restent dans `data/sources/` et ne sont pas publiés dans Git. Leurs tailles et empreintes exactes figurent dans [`config/source_manifest.json`](../config/source_manifest.json). Pour les récupérer, suivre le [README du projet](../README.md#reproduire-les-résultats).

| Source | Producteur et accès | Cliché utilisé | Taille approximative |
| --- | --- | --- | ---: |
| Comptes annuels RNE, niveau 1 | INPI, serveur FTP du compte DATA INPI (`INPI_FTP_HOST` dans `.env`) | Archive du 20 mars 2026 | 4,30 Go |
| Historique des unités légales Sirene | Insee, [fichier Parquet sur data.gouv.fr](https://www.data.gouv.fr/fr/datasets/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/) | Fichier du 1er décembre 2026 | 871 Mo |
| Annonces de procédures collectives BODACC | DILA, [export API Opendatasoft](https://bodacc-datadila.opendatasoft.com/explore/dataset/annonces-commerciales/information/) | Exports annuels 2017–2026 | 22 Mo au total |

Les dates ci-dessus désignent les clichés des fichiers, pas la date de téléchargement local, qui n'est pas conservée dans le manifeste. Vérifier les conditions de réutilisation auprès de chaque producteur avant toute redistribution des données brutes.

Le panneau couvre trois secteurs NAF (43, 47, 56) et les années cibles 2020–2025. Les comptes publics peuvent être déposés après la date à laquelle une alerte aurait été nécessaire ; l'étude est donc rétrospective. La construction du panneau requiert trois bilans exploitables et écarte les entreprises qui n'en disposent pas. Les premières procédures sont observées dans les annonces disponibles depuis 2017, avec d'éventuels délais de publication.
