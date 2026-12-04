# Validation visuelle

Voir le [rapport d'audit fonctionnel](FRONTEND_FUNCTIONAL_AUDIT.md) et les images dans `screenshots`. Les dossiers 1920x1080, 1440x900, 768x1024 et 390x844 contiennent les sept pages en mode sombre. Le dossier light-1440x900 contient les sept équivalents en mode clair.

Les premiers essais sur trois mois ont mis en évidence un temps de chargement supérieur à cinq secondes sur les calculs répétés. Le backend met en cache uniquement les requêtes sur snapshots immuables. Le tableau des compagnies de la Vue d'ensemble évite le calcul de médiane. Une exécution intermédiaire a coïncidé avec une recompilation des assets. La recette finale est lancée sur un build fixe.

Les tables de grande largeur défilent dans leur conteneur et chaque page reste dans la largeur de l'écran. Les positions et les liaisons sont rendues sur une géographie Natural Earth embarquée. L'interface peut afficher les cartes et charger ses polices même sans accès aux services de tuiles ou de polices. Les données OpenSky requièrent une connexion du collecteur.
