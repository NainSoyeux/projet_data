# Sources nécessaires pour reproduire le jalon 2

Le dépôt ne contient pas les fichiers bruts (environ 4,8 Go). La commande `make reproduce` exige **le cliché exact** utilisé pour les résultats du notebook. La liste des onze fichiers, leurs tailles et leurs empreintes SHA-256 sont dans [`config/source_manifest.json`](../config/source_manifest.json). Après avoir placé les fichiers dans `data/sources/`, exécuter `make setup`, `make verify-sources`, puis `make reproduce` et `make test`.

## Origine des fichiers

- **INPI** : `stock_RNE_comptes_annuels_NIVEAU1_20260320_1400.zip`, cliché du stock RNE des comptes annuels saisis daté du 20 mars 2026. L'accès au stock INPI nécessite un compte sur [DATA INPI](https://data.inpi.fr/content/editorial/Acces_API_Entreprises). La version et son empreinte doivent correspondre au manifeste. Le dépôt ne contient ni identifiant ni copie de l'archive.
- **Sirene** : `sirene_historique_20261201.parquet`, cliché de l'historique des unités légales du 1er décembre 2026. L'[URL exacte de la ressource](https://static.data.gouv.fr/resources/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret/20261201-075430/stock-stockunitelegalehistorique-parquet.parquet) est conservée dans `scripts/sirene.py`. Renommer le fichier téléchargé selon le manifeste.
- **BODACC** : neuf exports `bodacc_collective_*.csv.gz` de 2017 à 2026. Ils ont été extraits de l'[API BODACC](https://bodacc-datadila.opendatasoft.com/explore/dataset/annonces-commerciales/) avec les dates et colonnes définies dans `scripts/bodacc.py`. Une nouvelle extraction peut différer si la source a été corrigée depuis décembre 2026. Pour retrouver les chiffres publiés, utiliser les exports du cliché et vérifier leurs empreintes.

## Transmission au correcteur

L'équipe doit fournir ces onze fichiers par un canal autorisé par le cours, ou indiquer au correcteur comment accéder au **même cliché**, en particulier à l'archive INPI. Un simple clone GitHub ne suffit pas. Ne pas ajouter les fichiers bruts ni des identifiants INPI au dépôt Git. Une fois les fichiers reçus, `make verify-sources` permet au correcteur de contrôler qu'ils correspondent à ceux utilisés pour le rendu.

La vérification des empreintes garantit l'identité des fichiers, pas la disponibilité du canal de transmission. Celle-ci reste à organiser avec l'équipe ou l'enseignant avant le jalon.
