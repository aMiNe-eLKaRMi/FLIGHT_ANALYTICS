# Publication GitHub

Cible : [aMiNe-eLKaRMi/FLIGHT_ANALYTICS](https://github.com/aMiNe-eLKaRMi/FLIGHT_ANALYTICS), branche `main`, accès SSH. Le dépôt existant est public et sa visibilité est conservée. Le commit initial distant `b50163e` contient le README d'origine.

Le PDF du cahier des charges reste dans l'historique local sauvegardé. La branche publique est préparée à partir de l'historique distant et d'une copie filtrée du projet, ce qui laisse le PDF hors de toutes les révisions publiques. Les données, modèles générés, checkpoints, environnements et identifiants restent locaux. Aucune réécriture forcée de la branche distante n'est nécessaire.

La procédure de publication vérifie les chemins exclus et l'absence des valeurs actives OpenSky dans les objets Git accessibles depuis la branche candidate. La recette depuis un clone propre utilise un projet Compose et un dossier de données distincts.

## Publication finale — 9 décembre 2026

Le commit applicatif `fe7a3e3` ajoute l'importeur du Parquet BTS republié, le repli de distance de grand cercle pour les sources qui omettent `Distance`, la correction du décodage des téléchargements HTTP compressés, les rapports finaux et les captures UI rafraîchies depuis les données du premier trimestre.

Le contrôle `scripts/check_publication.py HEAD --credentials credentials.json` et `git diff --check` ont réussi avant publication. Le Parquet de 84,6 Mo, les trois CSV historiques, le snapshot SQLite/Parquet et le modèle demeurent dans `data/`, ignoré par Git; `.env` et `credentials.json` restent exclus de Git et du contexte Docker. Le secret OpenSky n'a été ajouté à aucun objet Git. La publication fast-forward vers `origin/main` a réussi et les branches `main` locale et distante étaient synchronisées en clôture de recette.

## Finalisation GraphX et dossier académique — 12 décembre 2026

Le commit d'intégration `b9015bbf2dd45a7ffbd2497ee201d7a0fb997a7c` a été poussé sans force sur `origin/main`. La vérification des objets Git a confirmé l'absence des chemins exclus, des données volumineuses et des identifiants OpenSky. Le hash local et le hash distant correspondaient immédiatement après le push. Le commit comprend le job natif GraphX, les tests et rapports actualisés ainsi que les livrables Word/PDF; les sources BTS, bases, modèles, checkpoints et identifiants restent ignorés.
