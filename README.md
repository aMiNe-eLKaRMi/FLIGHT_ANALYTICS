# Flight Analytics

Application locale d’analyse du trafic historique BTS, d’estimation des retards et de consultation des observations OpenSky. Le [rapport](RAPPORT.md) détaille les exigences, l’architecture et la validation.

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

Le batch publie un manifeste après écriture des résultats. Une relance avec les mêmes entrées produit les mêmes indicateurs et crée un nouveau snapshot. L’API utilise le dernier snapshot complet. Chaque modèle est lié à son snapshot historique. Les snapshots précédents permettent de retrouver les résultats des exécutions antérieures et occupent de l’espace disque.

GraphFrames utilise deux JAR de version 0.11.0. S’ils se trouvent dans `data/jars`, Spark les utilise directement. Sinon, Spark les résout depuis Maven Central. Le nombre de fils Spark et la mémoire du pilote peuvent être ajustés avec `FLIGHT_SPARK_MASTER` et `FLIGHT_SPARK_MEMORY`. `FLIGHT_DATA` permet de choisir un autre répertoire de données.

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
- [GraphFrames](https://graphframes.io/02-quick-start/01-installation.html) · degrés du graphe orienté.

## Vérification

```powershell
python -m compileall -q flight
.\scripts\project.ps1 -Action test
python scripts/verify_data.py
```

Le test de bout en bout s’exécute pendant que FastAPI fonctionne et après préparation des données et du modèle. Il accepte en argument une autre URL locale.
