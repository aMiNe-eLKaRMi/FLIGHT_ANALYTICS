# Flight Analytics

Application locale d’analyse du trafic historique BTS, d’estimation des retards et de consultation des observations OpenSky. Le [rapport](RAPPORT.md) détaille les exigences, l’architecture et la validation.

## Démarrage rapide avec Docker

Docker Engine avec Compose suffit. Sur Windows, utiliser Docker Desktop en mode conteneurs Linux. Copier `.env.example` vers `.env` si un réglage doit être modifié.

```sh
git clone git@github.com:aMiNe-eLKaRMi/FLIGHT_ANALYTICS.git
cd FLIGHT_ANALYTICS
docker compose up -d --build --wait
```

Ouvrir [le tableau de bord](http://localhost:18427/) ou [OpenAPI](http://localhost:18427/docs). Sur ce poste, `FLIGHT_DATA_DIR=./data` pointe maintenant vers le snapshot BTS du premier trimestre 2025 et le modèle réentraîné. Les sources, modèles et bases locales sont exclus de Git. Si le JSON OAuth2 OpenSky est disponible, renseigner son chemin dans `.env`; les volumes `FLIGHT_LIVE_DATA_DIR` et `FLIGHT_LIVE_SERVING_DIR` gardent séparées les observations live et les historiques. Pour activer ces deux services, utiliser le profil `live`.

Le bandeau propose les modes **Historique** (vols BTS importés) et **Temps réel** (page Observations). Le temps réel affiche les seules positions reçues d'OpenSky et les fenêtres Spark; les périodes 5 min–24 h sont activées seulement quand la couverture récente les permet. Les métriques de trafic historique, retards et prédictions ne sont jamais calculées à partir des positions ADS-B. L'API `GET /api/v1/stream/analytics?period=now|5m|15m|30m|1h|6h|24h` retourne état collector/stream, couverture, positions et agrégats live; les comptes distincts partiels sont signalés.

Sur un clone sans snapshot, exécuter la préparation ci-dessous **avant** de démarrer l'application. `data-ci/` est un échantillon synthétique réservé aux tests; il ne remplace pas les vols réels. La validation locale du 9 décembre 2026 a restauré 1 645 503 vols du premier trimestre 2025 à partir d'un Parquet BTS republié et contrôlé. Le fichier d'origine est conservé sous `data/raw/bts/bts_2025_mirror.parquet`; le rapport identifie son URL, son SHA-256, les transformations et les limites de provenance. Le miroir contient 7 001 619 vols en 2025 et le compte de janvier (539 747) concorde avec le compte indépendant du dépôt de données DoltHub. Les CSV de janvier à mars sont normalisés pour Spark. Ce miroir ne constitue pas les ZIP mensuels originaux BTS. Il omet le champ `Distance`, calculé ici en miles de grand cercle depuis les coordonnées OurAirports; les métriques du modèle reposent donc sur cette distance dérivée. Les filtres indiquent toujours la couverture importée et ne créent pas de vols après le 31 mars 2025.

Pour reproduire cette importation sur un clone, télécharger le Parquet public republié puis exécuter le script et les deux tâches Spark :

```powershell
New-Item -ItemType Directory -Force data/raw/bts | Out-Null
Invoke-WebRequest https://data.mathvsvibes.com/bts/bts_2025.parquet -OutFile data/raw/bts/bts_2025_mirror.parquet
docker compose build tools
docker compose run --rm tools python -m flight.import_bts_mirror
docker compose run --rm batch python -m flight.batch /data/raw/bts/2025-01.csv /data/raw/bts/2025-02.csv /data/raw/bts/2025-03.csv
docker compose run --rm train
```

Le script refuse une autre année, un total annuel inattendu ou un compte de janvier différent de 539 747. L'alternative qui télécharge les ZIP officiels reste documentée ci-dessous. `data-ci/` demeure réservé aux tests.

```sh
docker compose build tools
docker compose run --rm tools python -m flight.collect airports
docker compose run --rm tools python -m flight.collect bts 2025 1
docker compose run --rm tools python -m flight.collect bts 2025 2
docker compose run --rm tools python -m flight.collect bts 2025 3
docker compose run --rm batch
docker compose run --rm train
docker compose run --rm tools python -m flight.stream --simulate
```

Sous Linux, préparer le dossier de données pour le compte non privilégié de l’image avec `sudo install -d -o 10001 -g 10001 -m 0755 data` sur un clone vierge. Spark attend un UID qui correspond à un compte Linux dans l’image. Pour le mode Live, fournir son JSON OAuth2 local au chemin `OPENSKY_CREDENTIALS_FILE`. Sur Linux, rendre une copie dédiée lisible par l’UID 10001 uniquement. Le collecteur monte cette copie en lecture seule.

```sh
docker compose --profile live up -d --build --wait
docker compose --profile live ps
docker compose --profile live logs --tail 100 collector streaming
docker compose stop collector streaming
docker compose --profile live down
```

Le checkpoint Structured Streaming courant se trouve dans `data/docker-live/checkpoint-v2`. Le checkpoint antérieur `checkpoint` est conservé lors de la migration du schéma. Si 18427 est occupé, arrêter le serveur Windows ou modifier `FLIGHT_PORT`. Pour un essai parallèle, fournir un autre port et un autre dossier de données. Sur Docker Desktop, l'API prépare au démarrage une copie locale de la base historique immuable. Le premier démarrage sur un gros snapshot peut prendre plus longtemps quand le disque Windows est sollicité. Les analyses suivantes évitent les lectures SQLite aléatoires à travers le montage. Les données BTS du premier trimestre et les modèles ne sont pas distribués par Git. Les chiffres du rapport décrivent le snapshot vérifié.

```sh
docker compose --profile tools run --rm tools python -m unittest discover -s tests -v
docker compose --profile tools run --rm tools python scripts/test_spark.py
docker compose --profile tools run --rm tools python scripts/test_graphx.py
docker compose --profile tools run --rm tools python scripts/check_graphx_api.py
docker compose --profile tools run --rm tools python scripts/smoke.py http://web:8080
docker compose --profile tools run --rm tools python scripts/verify_container.py
```

GitHub Actions construit les images et teste un échantillon déterministe en conteneurs, sans identifiants personnels. La recette complète utilise les données réelles et le profil Live. Voir le [rapport Docker](reports/DOCKER_DEPLOYMENT_REPORT.md) et le [rapport de publication](reports/GITHUB_PUBLICATION_REPORT.md).

![Vue d’ensemble de Flight Analytics exécutée dans Docker](reports/screenshots/1440x900/overview.png)

## Architecture et structure

```mermaid
flowchart LR
    BTS[BTS et OurAirports] --> Batch[Spark batch ponctuel]
    Batch --> Parquet[(Parquet)]
    Batch --> EdgeInput[Parquet des routes agrégées]
    EdgeInput --> GraphX[Scala / Spark GraphX natif]
    GraphX --> GraphParquet[Parquet routes, sommets, hubs]
    GraphParquet --> SQLite[(SQLite)]
    Parquet --> Train[MLlib ponctuel]
    Train --> Model[Modèle et métriques]
    OpenSky --> Collector[Collecteur OAuth2]
    Collector --> Stream[Structured Streaming]
    Stream --> SQLite
    SQLite --> API[FastAPI]
    Model --> API
    API --> Web[Nginx et React]
```

`flight/` contient les pipelines et l'API. `graphx/` contient le job Scala exécutant l'API native Apache Spark GraphX. `web/` contient React et Playwright. `docker/` contient les images et le proxy. `scripts/` et `tests/` contiennent la préparation et les vérifications. Le [rapport](RAPPORT.md) présente les 1 645 503 vols vérifiés. Le modèle final chargé par l'API est l'arbre de décision (F1 test 0,3514; ROC AUC 0,5995), retenu sur validation. La prédiction reste expérimentale.

## Démarrage sous Windows

```powershell
conda activate spark
.\start.ps1 -Live
```

Ouvrir [Flight Analytics](http://127.0.0.1:18427/) et [OpenAPI](http://127.0.0.1:18427/docs). Sans `-Live`, le tableau de bord lit les captures existantes sans effectuer de collecte. Avec `-Live`, les observations OpenSky sont publiées automatiquement. L'intervalle par défaut est de 120 secondes. `-Interval 60` convient à la boîte de démonstration. `-BBox @(30,-10,36,-4)` suit l'ordre sud, ouest, nord, est.

```powershell
.\stop.ps1
```

Les journaux et le manifeste de processus sont dans `data/runtime`. Une nouvelle préparation, une collecte historique ou un entraînement se lance explicitement, sans modifier la commande de démarrage.

### Installation et préparation sur un nouveau poste

```powershell
conda activate spark
.\scripts\project.ps1 -Action check
.\scripts\project.ps1 -Action install
.\scripts\project.ps1 -Action prepare
.\scripts\project.ps1 -Action batch
.\scripts\project.ps1 -Action train
.\scripts\project.ps1 -Action frontend
.\start.ps1 -Live
```

`prepare` télécharge le premier trimestre 2025 à partir de BTS. `train` exécute le protocole chronologique optimisé. Les fonds géographiques Natural Earth et les polices sont compilés avec l'interface pour servir ces éléments localement.

### Commandes directes et environnement

Ouvrir PowerShell à la racine du projet. Dans l’environnement fourni, Python 3.11, PySpark 4.2 et Java 17 sont utilisés. Hadoop pour Windows utilise les binaires du répertoire indiqué par `HADOOP_HOME`. Le projet réutilise le PySpark de Conda si le `SPARK_HOME` configuré ne contient plus le lanceur.

```powershell
conda activate spark
python -m pip install -r requirements.txt
pnpm --dir web install --frozen-lockfile
pnpm --dir web build
python -m uvicorn flight.api:app --host 127.0.0.1 --port 18427
```

Consulter [le tableau de bord](http://127.0.0.1:18427/) et [la documentation OpenAPI](http://127.0.0.1:18427/docs). Les résultats préparés sont lus dans `data/serving`. Sur un nouveau poste, préparer les données avant d’ouvrir le tableau de bord.

## Reproduire les calculs

Dans un autre terminal avec `conda activate spark` :

```powershell
python -m flight.collect airports
python -m flight.collect bts 2025 1
python -m flight.batch
python -m flight.optimize
python -m flight.stream --simulate
```

Pour un autre échantillon, fournir des fichiers CSV BTS, JSON ou JSONL à `python -m flight.batch chemin1 chemin2`. Les champs minimaux et les alias sont dans `flight/batch.py`. Les valeurs de retard sont en minutes et les distances BTS en miles. Les dates sont des dates de service BTS et les heures prévues restent locales à l’aéroport de départ. Les lignes de la source d’origine sont conservées sur disque. Des dates supplémentaires se collectent avec la commande BTS suivie de l’année et du mois, puis en relançant le batch et le modèle.

Le batch publie un manifeste après écriture des résultats. Une relance avec les mêmes entrées produit les mêmes indicateurs et crée un nouveau snapshot. Le job Scala natif consomme le Parquet des routes construit par Spark SQL, puis écrit les poids, sommets, degrés et volumes de trafic. L’API utilise le dernier snapshot complet. Chaque modèle est lié à son snapshot historique. Les snapshots précédents permettent de retrouver les résultats des exécutions antérieures et occupent de l’espace disque.

Le conteneur Spark compile `graphx/src/main/scala/flight/GraphXJob.scala` avec le compilateur Scala déjà inclus dans les JAR PySpark, puis exécute le JAR au cours du batch. Aucune installation Scala manuelle n'est nécessaire. Les identifiants GraphX sont attribués par ordre lexicographique des codes IATA. Les degrés comptent les routes distinctes; les colonnes de volumes somment les poids des arêtes. Le nombre de fils Spark et la mémoire du pilote peuvent être ajustés avec `FLIGHT_SPARK_MASTER` et `FLIGHT_SPARK_MEMORY`. `FLIGHT_DATA` permet de choisir un autre répertoire de données.

## Collecter et rejouer OpenSky

Le collecteur lit le JSON local `credentials.json` déjà fourni. Les variables `OPENSKY_CLIENT_ID` et `OPENSKY_CLIENT_SECRET` ou un chemin dans `OPENSKY_CREDENTIALS` peuvent aussi être utilisés. Garder les identifiants locaux.

```powershell
python -m flight.collect opensky
python -m flight.stream
```

Par défaut, une requête est effectuée sur la boîte `30 -10 36 -4` (sud, ouest, nord, est). `--bbox` permet de changer la boîte. `--count 3 --interval 60` effectue trois requêtes espacées d’une minute. Les états OpenSky bruts sont archivés avec horodatage. `flight.stream` publie les archives dans le dossier surveillé, rattrape le flux et termine.

Pour démarrer la collecte continue intégrée, lancer `.\\start.ps1 -Live`. Pour publier des captures à la main, lancer `python -m flight.stream --continuous` dans un terminal. Dans un autre, collecter une archive puis exécuter `python -m flight.stream --publish-only`. Le tableau Observations s’actualise toutes les 20 secondes. Un seul consommateur doit utiliser le checkpoint d’un dossier à la fois. Le mode `--simulate` crée un scénario reproductible de quatre fenêtres, avec dix événements dont les coordonnées sont invalides, en plus des archives OpenSky disponibles. Pour rejouer la simulation depuis le début en conservant les traitements existants, utiliser un répertoire isolé via `FLIGHT_DATA`.

## Sources

- [BTS TranStats](https://www.transtats.bts.gov/) · historique de ponctualité des transporteurs déclarants américains.
- [OpenSky REST API](https://openskynetwork.github.io/opensky-api/rest.html) · observations ADS-B utilisées pour la carte et le streaming.
- [OurAirports](https://ourairports.com/data/) · noms et coordonnées des aéroports.
- [Apache Spark GraphX](https://spark.apache.org/docs/latest/graphx-programming-guide.html) · graphe orienté distribué, degrés et agrégations de volumes.

## Vérification

```powershell
python -m compileall -q flight
.\scripts\project.ps1 -Action test
python scripts/verify_data.py
```

Le test de bout en bout s’exécute pendant que FastAPI fonctionne et après préparation des données et du modèle. Il accepte en argument une autre URL locale.
