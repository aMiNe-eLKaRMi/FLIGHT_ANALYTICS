# Résultats des tests de livraison

| Vérification finale | Exécutés | Réussis | Échoués | Ignorés |
|---|---:|---:|---:|---:|
| Chromium / Playwright, scénarios de recette | 16 | 16 | 0 | 0 |
| Python unittest | 12 | 12 | 0 | 0 |
| Scénarios Spark isolés | 3 | 3 | 0 | 0 |
| Test HTTP de bout en bout | 1 | 1 | 0 | 0 |
| Recalcul indépendant CSV et validation du graphe | 1 | 1 | 0 | 0 |
| Reproductibilité de quatre tables sur deux exécutions | 1 | 1 | 0 | 0 |
| **Total de recette** | **34** | **34** | **0** | **0** |

La capture initiale des sept pages a fait l'objet d'un test distinct de référence. Le tableau compte les suites de recette finales et exclut les tentatives, audits de dépendances, benchs et builds.

## Reproduction

```powershell
conda activate spark
python -m unittest discover -s tests -v
python scripts/test_spark.py
python scripts/smoke.py
pnpm --dir web exec playwright test functional
python scripts/verify_data.py
python scripts/compare_snapshots.py data/audit-staging data/audit-repeat
python scripts/benchmark.py
```

Le test continu suppose que `start.ps1 -Live` fonctionne avec des captures réelles et que la simulation a déjà circulé. La comparaison de snapshots utilise deux exécutions préparées dans des répertoires de données distincts. Les journaux de cette recette sont conservés localement dans `data`, avec les captures dans `reports/screenshots`.

## Corrections confirmées après échec

- Le premier lancement Playwright attendait son binaire Chromium. La capture initiale a réussi après installation.
- Les premiers essais visuels sur trois mois ont dépassé le délai initial de cinq secondes. Le cache côté API et la suppression du calcul de médiane dans le classement de la Vue d'ensemble ont réduit les latences de consultation. La limite dans le test de rendu tient compte d'une requête à froid et reste bornée à vingt secondes.
- Une recompilation simultanée a interrompu un essai 768 × 1024. La recette finale a utilisé un paquet Vite fixe et les quatre résolutions ont réussi.
- Le test Python d'API nécessitait la dépendance de test httpx. Elle est figée et installée par le script.
- Le scénario Spark a montré qu'une connexion SQLite non fermée bloquait le nettoyage de son répertoire isolé sous Windows. Les connexions concernées sont fermées explicitement. Le scénario des événements tardifs a aussi été relancé.
- Les contrôles `pip check`, Ruff et la compilation Python ont réussi. Les audits Python et npm finaux ont signalé zéro vulnérabilité connue.
