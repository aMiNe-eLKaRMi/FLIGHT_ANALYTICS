# État initial audité

Référence locale : branche `audit-baseline-20261204`, commit `0b953db`, serveur local port 18427. Aucun dépôt distant configuré lors de l'inspection. Le PDF de 18 pages a été extrait pour relire les spécifications, l'architecture, les sources, les livrables et les critères d'acceptation. Les sept pages initiales ont été ouvertes et capturées avec Chromium dans `screenshots/initial`. Une capture montre la présence des composants, tandis que leurs résultats sont vérifiés dans la suite fonctionnelle.

Inventaire initial : modules Python de collecte, batch, API, modèle et streaming, SQL et frontend React/Vite, CSV BTS (un mois), CSV OurAirports, archives OpenSky, entrepôt Parquet partitionné par année, instantané SQLite avec agrégats et fréquences de retard, modèles et checkpoint Spark. L'environnement spark contenait PySpark 4.2.0, GraphFrames 0.11 et Java 17. Les JAR GraphFrames locaux sont dans les données ignorées par Git.

| Exigence | État initial constaté | Preuve ou limite | Action |
|---|---|---|---|
| F01 / A01 | Partiellement vérifié | CSV BTS janvier actif, import et contrôle dans `flight/batch.py`. Réponses JSON OpenSky archivées. | Recalcul indépendant, test d'échecs et reprise. |
| F02 | Partiel | 2 945 départs et 2 941 arrivées sans référentiel, tous de code PBI. | Alias historique documenté, préservation des codes BTS. |
| F03 / A04 | Présent | KPI, provenance et dates visibles dans la capture Overview. | Vérifier les filtres combinés et le retour à l'état initial. |
| F04 / A03 | Présent | Moyenne, médiane et distribution disponibles via `flight/api.py` et `flight/analytics.sql`. | Vérifier export, dénominateurs et résultats filtrés. |
| F05 | Partiel | Cartes Leaflet présentes, recherche de destination/centre absente et détails ADS-B incomplets. | Recherche IATA/ICAO, cap, vitesse et détails. |
| F06 / A05 | Partiel | Évaluation chronologique initiale sur un mois, rappel de la régression de 0,03 %. | Trois périodes plus un historique antérieur, scores et seuil validés. |
| F07 / A06 | Partiel | Fenêtres réelles et simulées déjà stockées. Exécution continue nécessitait une publication manuelle des captures. | Automatiser la chaîne OpenSky → Spark → API → React. |
| F08 / A07 | Présent | Parquet des arêtes et degrés disponibles. Page sans recherche utilisable. | Tests de cohérence indépendants et interactions. |
| F09 | Présent | CSV journalier filtré et lien de téléchargement. | Inspecter le fichier téléchargé. |
| F10 | Partiel | Totaux, rejets et manquants. Pas d'état opérationnel des services live. | Exposer fraîcheur et état opérationnel. |
| A02 | Partiel | Un instantané actif publié. | Relancer sur les mêmes trois fichiers et comparer. |
| A08 | Partiel | Secrets ignorés par Git. Gestion OAuth2 présente. | Simuler 401/429/erreurs réseau et auditer les versions. |
| A09 | Partiel | Procédure manuelle et test HTTP. | Scripts Windows et suite Chromium. |

Kafka et PostgreSQL sont optionnels pour cette démonstration locale. GraphFrames reste soumis à la validation pédagogique du choix de technologie.
