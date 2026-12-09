# Optimisation et évaluation MLlib

## Protocole

Les CSV BTS republiés de janvier à mars 2025 totalisent 1 645 503 lignes. Le Parquet tiers déclare comme origine le jeu BTS « Reporting Carrier On-Time Performance »; le manifeste de la recette décrit les recoupements de comptes et les limites. Le repack omet la distance BTS : pour chaque vol, le pipeline calcule une distance de grand cercle en miles à partir des coordonnées OurAirports. Les historiques lissés de compagnie, origine, destination et liaison sont calculés du 1er au 20 janvier, puis figés. L'apprentissage porte sur 180 000 vols échantillonnés de manière déterministe du 21 janvier au 3 mars. La validation couvre 265 589 vols du 4 au 17 mars et le test final 271 249 vols du 18 au 31 mars. La classe retard représente 18,66 % de l'apprentissage et 18,80 % du test. Aucun label de validation ou de test n'alimente les fréquences historiques ou l'entraînement.

Les variables cycliques encodent mois, jour et heure prévue en minutes, avec distance et statistiques par catégorie. Les annulations, déroutements et vols sans retard connu ou horaire exploitable sont exclus. Deux configurations par modèle ont été évaluées. Les poids de classe sont inverses à la fréquence observée pendant l'apprentissage. La configuration et le seuil maximisant le F1 sur la validation ont été retenus, puis le test a été utilisé pour le bilan. GBT reste facultatif et n'a pas été ajouté.

| Modèle | Accuracy | Balanced accuracy | Précision | Rappel | F1 | ROC AUC | PR AUC | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Majoritaire | 0,8120 | 0,5000 | 0,0000 | 0,0000 | 0,0000 | 0,5000 | 0,1880 | 0,1880 |
| Régression logistique | 0,3837 | 0,5602 | 0,2127 | 0,8430 | 0,3396 | 0,6003 | 0,2395 | 0,2048 |
| Arbre | 0,4257 | 0,5800 | 0,2230 | 0,8274 | 0,3514 | 0,5995 | 0,2103 | 0,2545 |
| Forêt aléatoire | 0,4349 | 0,5821 | 0,2246 | 0,8180 | 0,3525 | 0,6117 | 0,2422 | 0,2273 |

| Modèle | TN / FP / FN / TP | Ajustement retenu | Inférence Spark du test | Objet sérialisé |
|---|---|---:|---:|---:|
| Majoritaire | 220 255 / 0 / 50 994 / 0 | — | — | — |
| Régression | 61 087 / 159 168 / 8 005 / 42 989 | 2,56 s | mesuré pendant recette | 378 octets |
| Arbre | 73 266 / 146 989 / 8 800 / 42 194 | 1,76 s | mesuré pendant recette | 736 octets |
| Forêt | 76 256 / 143 999 / 9 279 / 41 715 | 3,99 s | mesuré pendant recette | 40 275 octets |

Les durées sont propres à cette machine. L'inférence mesure le calcul Spark sur le jeu de test mis en cache. La taille désigne uniquement le modèle portable, hors données historiques et métadonnées.

L'arbre est retenu pour son F1 de validation (**0,3827**, contre 0,3817 pour la forêt) avec un seuil de **0,46**. Il détecte 42 194 retards sur le test et génère 146 989 faux positifs. Les scores de Brier et les faux positifs appellent à lire le résultat comme un score expérimental. Les courbes ROC, précision-rappel et les matrices sont disponibles dans la page Prédiction. Les courbes utilisent des pas de 0,01 alors que Spark calcule les aires à partir des scores. L'API publie également les valeurs observées et prédites par tranche de calibration.

Sur 50 lignes de validation croisée, la probabilité portable a concordé avec celle de Spark pour chacun des trois modèles; le plus grand écart absolu précédent était inférieur à la précision double. Après la conversion du Parquet annuel, `scripts/verify_container.py` a comparé 30 prédictions Spark et API sur le modèle réellement retenu, avec un écart maximal de **0**. Le test Chromium vérifie le formulaire jusqu'au résultat HTTP et contrôle qu'une modification des caractéristiques influence le résultat. Le score est entraîné et testé sur dates ultérieures distinctes.
