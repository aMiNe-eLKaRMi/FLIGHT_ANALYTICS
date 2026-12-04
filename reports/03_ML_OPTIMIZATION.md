# Optimisation et évaluation MLlib

## Protocole

Les CSV BTS réels de janvier à mars 2025 totalisent 1 645 503 lignes. Les historiques lissés de compagnie, origine, destination et liaison sont calculés du 1er au 20 janvier, puis figés. L'apprentissage porte sur 180 000 vols échantillonnés de manière déterministe du 21 janvier au 3 mars. La validation couvre 265 589 vols du 4 au 17 mars et le test final 271 249 vols du 18 au 31 mars. La classe retard représente 18,56 % de l'apprentissage et 18,80 % du test. Aucun label de validation ou de test n'alimente les fréquences historiques ou l'entraînement.

Les variables cycliques encodent mois, jour et heure prévue en minutes, avec distance et statistiques par catégorie. Les annulations, déroutements et vols sans retard connu ou horaire exploitable sont exclus. Deux configurations par modèle ont été évaluées. Les poids de classe sont inverses à la fréquence observée pendant l'apprentissage. La configuration et le seuil maximisant le F1 sur la validation ont été retenus, puis le test a été utilisé pour le bilan. GBT reste facultatif et n'a pas été ajouté.

| Modèle | Accuracy | Balanced accuracy | Précision | Rappel | F1 | ROC AUC | PR AUC | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Majoritaire | 0,8120 | 0,5000 | 0,0000 | 0,0000 | 0,0000 | 0,5000 | 0,1880 | 0,1880 |
| Régression logistique | 0,4035 | 0,5649 | 0,2156 | 0,8236 | 0,3418 | 0,6024 | 0,2409 | 0,2061 |
| Arbre | 0,4996 | 0,5848 | 0,2324 | 0,7214 | 0,3515 | 0,6064 | 0,2532 | 0,2465 |
| Forêt aléatoire | 0,4722 | 0,5844 | 0,2291 | 0,7642 | 0,3525 | 0,6171 | 0,2507 | 0,2290 |

| Modèle | TN / FP / FN / TP | Ajustement retenu | Inférence Spark du test | Objet sérialisé |
|---|---|---:|---:|---:|
| Majoritaire | 220 255 / 0 / 50 994 / 0 | — | — | — |
| Régression | 67 458 / 152 797 / 8 994 / 42 000 | 12,47 s | 0,43 s | 381 octets |
| Arbre | 98 723 / 121 532 / 14 207 / 36 787 | 2,53 s | 0,41 s | 736 octets |
| Forêt | 89 120 / 131 135 / 12 022 / 38 972 | 6,75 s | 0,47 s | 39 639 octets |

Les durées sont propres à cette machine. L'inférence mesure le calcul Spark sur le jeu de test mis en cache. La taille désigne uniquement le modèle portable, hors données historiques et métadonnées.

La forêt est retenue pour son F1 de validation (0,3801, contre 0,3798 pour l'arbre) avec un seuil de 0,44. Elle détecte 38 972 retards sur le test. Le volume de faux positifs et les scores de Brier appellent à lire le résultat comme un score expérimental. Les courbes ROC et précision-rappel et les matrices sont disponibles dans la page Prédiction. Les courbes utilisent des pas de 0,01 alors que Spark calcule les aires à partir des scores. L'API publie également les valeurs observées et prédites par tranche de calibration.

Sur 50 lignes, la probabilité portable a concordé avec celle de Spark pour chacun des trois modèles. Le plus grand écart absolu est de 1,11 × 10⁻¹⁶. Le test Chromium vérifie le formulaire jusqu'au résultat HTTP puis contrôle qu'une modification des caractéristiques influence le résultat. La présentation de janvier utilisait un seuil de 0,5 et un autre test. La différence de protocole limite les comparaisons directes avec les chiffres antérieurs. L’ancienne régression Spark sauvegardée a aussi été évaluée sur les 271 249 vols du test de mars, à son seuil de 0,5. Elle détecte 27 retards sur 50 994, pour un F1 de 0,0011, un AUC ROC de 0,6199, un PR AUC de 0,2647 et un Brier de 0,1491. La progression du F1 et du rappel ne correspond donc pas à une hausse de l’AUC ou de la calibration.
