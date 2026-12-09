# Suivi de finalisation

- Point de départ préservé dans la branche locale `audit-baseline-20261204`, au commit `0b953db`. Données et modèles existants conservés.
- Priorité donnée aux scénarios navigateur, au suivi OpenSky continu et aux écarts vérifiables entre interface et stockage.
- Environnement constaté : Windows, Conda spark, Ryzen 9 7845HX, environ 32 Go de RAM, RTX 4060 Laptop 8 Gio. Service initial répond sur le port 18427.
- Analyse du premier trimestre BTS, alias PBI contrôlé, deux recalculs indépendants et publication du snapshot final.
- Modèle MLlib optimisé avec évaluation chronologique, parité Spark/API et comparaison sur le test de mars.
- Services PowerShell, OpenSky continu et reprise de checkpoint testés. Application laissée active sur le port 18427.
- Revalidation finale du 9 décembre 2026 : Parquet BTS republié de 2025 récupéré, SHA-256 enregistré, 7 001 619 lignes annuelles et 1 645 503 vols du premier trimestre chargés.
- Deux exécutions Spark concordantes; vérification Python indépendante, 30 tests de parité Spark/API sans écart et modèle chronologique réel réentraîné. Distance de vol dérivée depuis OurAirports, car le repack omet le champ BTS `Distance`.
- Recette finale : 13 tests Python, 3 scénarios Spark, smoke HTTP et 18 tests Chromium passés. Captures rafraîchies aux quatre tailles et dans les deux thèmes.
- L'application locale utilise `./data`, démarre sur le port 18427 et garde son profil live OpenSky healthy. `data-ci/` demeure réservé aux fixtures synthétiques.
- Consultez le [rapport de recette](FINAL_ACCEPTANCE_REPORT.md) pour la provenance du miroir, les métriques du modèle et la réserve persistante sur les ZIP BTS originaux ainsi que l'accord pédagogique GraphFrames.
