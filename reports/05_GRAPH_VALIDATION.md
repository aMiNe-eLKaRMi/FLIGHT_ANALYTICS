# Validation du réseau aérien — Apache Spark GraphX natif

## Implémentation et périmètre

Le batch PySpark construit par Spark SQL un Parquet de paires dirigées `(src, dst, weight)` à partir des vols admissibles, hors boucles de même origine et destination. `flight.graphx` compile et lance `graphx/src/main/scala/flight/GraphXJob.scala` avec les JAR Scala/Spark présents dans PySpark. Le job emploie les classes natives `Graph`, `Edge`, `VertexId`, des RDD de sommets et d'arêtes, ainsi que `inDegrees`, `outDegrees`, `degrees` et `aggregateMessages`.

Les routes répétées sont additionnées par clé. Les codes IATA apparaissant dans les arêtes sont triés lexicographiquement et reçoivent des IDs entiers commençant par 1. Cette règle n'utilise aucun ordre partitionné et rend l'assignation stable pour un jeu de codes identique. Le degré compte le nombre de routes dirigées distinctes; le poids d'arête et le volume entrant/sortant comptent des vols. Pour une route A→B, son poids contribue au trafic sortant d'A et entrant de B.

Le job écrit `vertices`, `routes`, `hubs` et `metrics` en Parquet. Le batch publie ensuite les résultats dans les tables SQLite `graph_vertices`, `graph_routes`, `hubs` et `graph_metrics`. Le manifeste courant n'est remplacé qu'après écriture réussie. L'API sert les routes GraphX lorsque le réseau est demandé sans filtre historique; la carte conserve le SQL dynamique pour les filtres de période, compagnie et aéroport. Les hubs affichés dans le classement sont issus de GraphX.

## Résultat sur le snapshot réel

Exécution le 12 décembre 2026, Spark 4.2.0 / Java 17.0.21 / Scala 2.13 :

| Mesure | Sortie GraphX | Contrôle indépendant |
|---|---:|---:|
| Sommets | 333 | 333 codes présents dans les liaisons |
| Arêtes dirigées | 5 914 | 5 914 paires orientées distinctes |
| Poids total des arêtes | 1 645 503 vols | 1 645 503 vols de janvier à mars |
| Somme des degrés totaux | 11 828 | 2 × 5 914, conforme à la définition des degrés entrants et sortants |

La sortie console réelle de `spark-submit` était `GRAPHX_RESULT vertices=333 edges=5914 route_flights=1645503 degree_total=11828`. Le résultat est consigné dans `data/serving/current.json` et le snapshot SQLite correspondant.

## Comparaisons exhaustives

| Comparaison | Résultat |
|---|---|
| Chaque poids de route GraphX ↔ entrée Parquet Spark SQL | PASS — `exceptAll` dans les deux directions; aucune route absente ou supplémentaire. |
| Chaque poids GraphX ↔ ancien Parquet GraphFrames du snapshot | PASS — comparaison exhaustive bidirectionnelle. |
| Degrés entrants/sortants GraphX ↔ ancien Parquet GraphFrames | PASS — comparaison exhaustive des 333 codes. |
| Agrégat CSV indépendant ↔ SQLite historique | PASS — 5 914 routes et tous les poids concordants; aucune origine/destination non appariée. |
| Volumes globaux | PASS — 1 645 503; même compte que le lot historique. |
| API ↔ SQLite | PASS — `scripts/check_graphx_api.py` compare le premier hub et la première route, leurs degrés, poids et volumes; l'API annonce `Apache Spark GraphX`. |
| Interface Réseau | PASS — Playwright vérifie la provenance GraphX, les colonnes de volumes, la recherche, la pagination et les routes filtrées. Capture `screenshots/graphx-network.png`. |
| Petit graphe déterministe | PASS — 3 sommets, 3 arêtes, poids exacts (routes répétées réduites), degrés, volumes et identifiants `JFK=1`, `LAX=2`, `ORD=3`; deux exécutions sont identiques. |
| Batch complet sur fixture CI isolée | PASS — 1 280 vols traversent le pipeline Python/SQL → Parquet → Scala GraphX; sortie: 3 sommets, 3 arêtes, 1 280 vols. |

Le vieux résultat GraphFrames n'est conservé que sous sa forme d'archive pour la comparaison; aucune dépendance ou exécution GraphFrames ne subsiste dans le batch courant. `hubs_graphframes` n'est pas la source de service. Le passage à GraphX ne modifie ni l'historique de vols ni le modèle.

## Vérifications à relancer

```powershell
docker compose build batch
docker compose --profile tools run --rm tools python scripts/test_graphx.py
docker compose --profile tools run --rm tools python -m flight.graphx backfill-current
docker compose --profile tools run --rm tools python scripts/check_graphx_api.py
python scripts/verify_data.py
```

Le re-calcul `backfill-current` ne réentraîne pas le modèle et ne remplace pas les lignes de vols; il reconstruit uniquement le graphe depuis le Parquet `daily` du snapshot courant.
