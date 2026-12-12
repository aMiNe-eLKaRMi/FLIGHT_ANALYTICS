# Déploiement Docker de Flight Analytics

> Mise à jour du 12 décembre 2026 : l'image Spark compile désormais `graphx/src/main/scala/flight/GraphXJob.scala` avec le compilateur Scala de PySpark et exécute GraphX pendant le pipeline batch. Le job a été testé sur un graphe déterministe et sur le snapshot historique; détails dans [l'audit final](FINAL_COMPLETION_REPORT.md) et [la validation GraphX](05_GRAPH_VALIDATION.md). Les mentions GraphFrames ci-dessous décrivent les recettes antérieures.

Docker Desktop 4.90.0, moteur Linux amd64 29.7.2 et Compose 5.5.1 ont été relevés sur le poste Windows avec WSL2. Le moteur disposait de 24 processeurs logiques et environ 15,2 Gio de RAM. Aucun GPU n'est requis.

| Service | Image et responsabilité | Limite |
|---|---|---|
| web | React compilé avec Node 24.22.3 et pnpm 11.25.0, servi par Nginx sans privilèges | 1 CPU, 128 Mio |
| api | Python 3.11.17, FastAPI 0.165.1, SQLite, score portable | 2 CPU, 512 Mio |
| collector | OAuth2 OpenSky et publication de captures dans le dossier surveillé | 1 CPU, 256 Mio |
| streaming | Spark 4.2.0, OpenJDK 17, fenêtres et checkpoint | 4 CPU, 4 Gio |
| batch, train, tools | Tâches ponctuelles Spark et GraphFrames 0.11.0 | 8 CPU, 10 Gio |

Compose utilise un réseau privé et publie uniquement le port frontal 18427 sur loopback. La santé vérifie le proxy et l'API, puis les signaux de vie des deux workers lorsque le profil Live est activé. Les traitements batch et ML sont déclenchés explicitement. L'UID/GID des services Python est configurable. Les JAR GraphFrames téléchargés pendant le build sont comparés à des SHA-256 connus.

Le montage `FLIGHT_DATA_DIR` réutilise les fichiers BTS, OurAirports, archives OpenSky, entrepôts, instantanés et modèles. Le checkpoint Docker est isolé dans `docker-live` parce que Spark enregistre les chemins absolus des fichiers traités. Le checkpoint Windows reste sur le disque. Les fichiers SQLite restent sur un stockage local. FastAPI les monte en lecture seule. Le montage d'identifiants OpenSky est limité au collecteur, en lecture seule, et les données locales sont exclues des contextes de build.

Le premier build web avait emporté le répertoire `node_modules` du poste Windows. Le contexte a été resserré et la copie ne charge désormais que les sources de compilation.

## Compatibilité et mesures

Le premier test Parquet direct pendant des opérations concurrentes a rencontré une erreur de lecture Java sur le montage Windows. La vérification de portabilité copie les Parquet et le modèle vers un dossier temporaire Linux avant de les lire. La source et la version du modèle sont conservées. Le batch complet a aussi été exécuté depuis un montage Windows distinct avec les trois CSV existants.

Les lectures SQLite non préparées à travers le montage Windows ont dépassé 30 s pendant la première mesure. Le service prépare désormais un fichier local par identifiant d'instantané avant sa disponibilité. Après préparation et mise en cache des requêtes, avec quatre appels concurrents et douze mesures par route, les médianes via Nginx sont de 16,91 ms pour la vue d'ensemble, 19,28 ms pour les liaisons, 18,67 ms pour les compagnies avec médiane et 74,37 ms pour le flux. Le flux reste lu sur le stockage persistant. Le transfert initial peut être plus long en cas d'accès disque concurrents.

Mesure ponctuelle de Docker avant la charge batch : environ 38 Mio pour l'API, 23 Mio pour le collecteur, 581 Mio pour le streaming et 18 Mio pour Nginx. Pendant la charge, un instantané `docker stats` a montré environ 1 Gio pour le streaming et 4,4 Gio pour le batch. Les tailles disque indiquées par Docker Desktop pour les premières versions des images étaient 224 Mo pour l'API, 1,58 Go pour Spark et 91,8 Mo pour le web. Ces mesures décrivent cette machine et ce snapshot.

## Recette Docker

- Les quatre services ont atteint l'état healthy. Nginx sert React et relaie FastAPI sur le réseau interne. Le test HTTP couvre les historiques, filtres, exports, graphe, modèle et fenêtres.
- Les 16 scénarios Playwright ont réussi contre le port Docker 18427, sans test ignoré. La recette couvre les sept pages, les quatre résolutions, les deux thèmes et une nouvelle capture OpenSky apparue automatiquement. Les 35 [captures Docker](screenshots/docker) ont été examinées.
- Les 12 tests Python en conteneur ont réussi, dont le renouvellement après 401 et le délai de quota 429. Les trois scénarios Spark isolés ont réussi, y compris le watermark et la réouverture du checkpoint.
- Le batch réel Linux et le recalcul indépendant retrouvent 1 645 503 vols, 317 266 retards sur 1 611 046 arrivées renseignées, 5 914 liaisons et 333 hubs. Aucune nouvelle collecte BTS ni réécriture du modèle Windows n'a été nécessaire.
- L'échantillon CI de 1 280 entrées simulées est distinct du snapshot réel. Le batch avec GraphFrames et le test Chromium de cet échantillon ont réussi.

## Commandes

```powershell
docker compose up -d --build
docker compose --profile live up -d --build
docker compose --profile live logs --tail 100
docker compose --profile live down
```

Les tests et les mesures effectués sont consignés dans les rapports de recette. La conformité pédagogique de GraphFrames et SQLite ne change pas avec le déploiement.

## Revalidation locale du 7 décembre 2026

Cette revalidation a été exécutée depuis le checkout Windows avec Docker Desktop/WSL2. Le dossier `data/` était vide et aucun `credentials.json` OpenSky n’a été trouvé dans le profil Windows. Le snapshot BTS de 1 645 503 vols et le modèle antérieur n’étaient donc pas disponibles dans ce checkout. Aucun historique n’a été téléchargé, aucune donnée historique n’a été supprimée et aucun modèle existant n’a été remplacé. Pour vérifier les traitements, un jeu CI synthétique isolé de 1 280 vols a été créé sous `data-ci/`; tous les résultats ci-dessous le désignent comme simulation.

Les images `flight-analytics-web:latest` (91,8 Mo), `flight-analytics-api:local` (224 Mo) et `flight-analytics-spark:4.2.0` (1,58 Go) ont été construites. Le premier build Spark a pris environ 18 minutes, dominé par le téléchargement de PySpark 4.2.0 (450 Mo). Le build chaud du web s’est achevé en quelques secondes. Les services disponibles `web`, `api` et `streaming` sont restés healthy après un cycle `docker compose --profile live down`, puis `up` des services principaux et du streaming. Ce cycle n’a utilisé ni `-v` ni ne supprimé les données bind-mountées : les 1 280 vols, cinq fenêtres de flux, les deux événements de la fenêtre de continuité et le modèle synthétique étaient toujours disponibles après redémarrage.

| Mesure après redémarrage | Résultat observé |
|---|---:|
| `web` | healthy, 19,9 Mio / limite 128 Mio, CPU 0 % |
| `api` | healthy, 36,3 Mio / limite 512 Mio, CPU 0,13 % |
| `streaming` | healthy, 428,3 Mio / limite 4 Gio, CPU 0,27 % |
| GPU | non utilisé |
| Jeu de données temporaire `data-ci/` | 392 011 octets, 203 fichiers |
| Espace libre sur C: au relevé | 744,22 Gio |
| Démarrage chaud après recréation | API/web healthy en environ 30 s; streaming healthy en environ 10 s |

Seul Nginx publie un port, lié à `127.0.0.1:18427`; l’API reste sur le réseau Compose. Aucun port public, tunnel ou service d’hébergement n’a été créé. Docker Desktop a fourni 24 CPU logiques et 15,2 Gio de RAM au moteur pendant la recette.

Le benchmark HTTP dans le réseau Compose (12 mesures par route, après la mesure initiale) a relevé les médianes suivantes : `/overview` 8,50 ms (p95 12,02 ms), `/routes?limit=30` 7,17 ms (p95 9,81 ms), `/airlines/performance` 8,50 ms (p95 11,65 ms) et `/stream/status` 18,90 ms (p95 20,26 ms). Ces chiffres concernent uniquement l’échantillon synthétique.

### Vérifications rejouées dans Docker

- `compileall` a réussi avec `PYTHONPYCACHEPREFIX=/tmp/flight-pycache`. La commande CI initiale échouait car l’utilisateur non privilégié ne pouvait pas écrire dans `/app/__pycache__`; le workflow a été corrigé.
- Les 12 tests Python ont réussi. Les trois scénarios de `scripts/test_spark.py` ont validé les entrées, le watermark et la reprise d’un checkpoint.
- Le batch du jeu synthétique a produit 1 280 lignes, avec SQL, RDD et GraphFrames. L’entraînement MLlib a comparé la régression logistique, l’arbre et la forêt et a enregistré le modèle gagnant dans `data-ci/`.
- `scripts/verify_container.py` a relu les Parquet et le modèle dans Linux, puis comparé 30 prédictions du modèle Spark avec l’API : écart absolu maximal **0**. `scripts/smoke.py` a validé le frontend, les endpoints historiques, filtres, export, graphe, prédiction et fenêtres streaming.
- Ruff 0.16.4 a réussi avec `EXE002` ignoré : le montage Windows rend les sources exécutables dans le conteneur malgré le mode Git non exécutable. Le cache Ruff a été redirigé vers `/tmp` dans le workflow CI.
- Le conteneur `streaming` Structured Streaming a tourné en continu, est resté healthy et a traité un nouvel événement synthétique. L’interface Live a affiché la fenêtre qui est passée de 1 à 2 événements sans rechargement de page. Les données persistées ont survécu au redémarrage du conteneur.
- Dans Chromium, les sept pages ont été ouvertes. Les filtres Overview ont ramené l’échantillon à 440 vols; les six regroupements Trafic et la pagination, le graphique et filtre Retards, une prédiction MLlib et le rejet d’aéroports identiques, le filtre de zone Live, la recherche d’aéroport et le zoom Réseau, l’export CSV, les compteurs Qualité, le thème persistant et les sept liens de navigation mobile ont été exercés. Les quatre résolutions demandées ont été contrôlées sur chacune des sept pages, soit 28 mesures sans débordement après stabilisation de la mise en page.
- Dans le navigateur Playwright avec l’échantillon déjà en cache, les transitions vers les sept pages jusqu’à la fin de leur état de chargement ont pris 22 ms (Overview), puis de 119 à 130 ms pour les six autres pages. Il s’agit de temps observés sur le jeu simulé, pas d’une mesure de démarrage à froid.
- Cette navigation a mis en évidence une erreur Leaflet après un zoom suivi d’un changement de page. Le nettoyage arrête maintenant l’animation et les transitions de zoom sont désactivées pour cette carte. Après reconstruction, le même scénario n’a généré aucune nouvelle erreur de console. Des captures de l’interface desktop et mobile ont été observées dans le navigateur; l’archive antérieure est conservée sous `reports/screenshots/docker/`.

La suite Playwright Test complète de 16 scénarios n’a pas été relancée comme runner : l’image Chromium dédiée était trop lente à télécharger. Les interactions ci-dessus ont été conduites dans le navigateur via les locators Playwright disponibles. Les scénarios qui requièrent des positions OpenSky authentiques n’étaient pas validables sans identifiants. Les rapports précédents consignent la recette complète antérieure, mais cette revalidation ne prétend pas la reproduire.

### Identifiants, données réelles et publication

Le collecteur `collector` n’a pas été démarré : aucun fichier local de secrets n’était disponible. L’interface Live affichait donc le statut collecteur inactif et aucune position ADS-B réelle. Avec le fichier local correctement renseigné, `COMPOSE_PROFILES=live` dans `.env` active le profil afin que `docker compose up -d --build` lance aussi le collecteur et le streaming. Le profil live n’est pas activé par défaut quand les identifiants manquent.

`.gitignore` exclut `.env`, `credentials.json`, `data/` et `data-ci/`; `.dockerignore` exclut aussi les secrets, données, rapports et `.git` des contextes de build. Les chemins sensibles ne sont pas suivis dans Git et aucun marqueur de clé privée ou jeton GitHub n’a été trouvé dans l’historique vérifié. La branche `main` était synchronisée avec `origin/main` au début de cette revalidation. L’état de publication des corrections figure à la fin de cette section; aucune pipeline de déploiement externe n’est présente.

Le commit d’application `c9e1463` a été poussé sans force sur `origin/main`; le hash renvoyé par `git ls-remote` correspondait à `HEAD`. La mise à jour de ce bilan sera publiée dans le commit suivant. L’arbre de travail était propre après le push.

**Limites restantes de cette revalidation :** le snapshot BTS réel et les modèles conservés par l’utilisateur ne se trouvaient pas dans le checkout; la collecte OAuth2 et les points ADS-B réels n’ont donc pas pu être vérifiés. Le frontend est actuellement accessible avec le jeu synthétique de test. Il faut remettre le dossier de données réel dans `FLIGHT_DATA_DIR` avant d’utiliser les résultats comme historiques réels.

## Mise à jour live après fourniture des identifiants — 9 décembre 2026

Les identifiants OpenSky ont été placés dans `credentials.json`, exclu de Git et des contextes de build. Compose les expose au seul collecteur au chemin `/run/secrets/opensky.json`, en lecture seule. Le secret n'est ni une variable d'environnement d'application ni incorporé à une image.

La configuration du poste sépare maintenant les volumes de l'historique de démonstration (`data-ci/`) et des observations live (`data/`). `FLIGHT_LIVE_DATA_DIR` pilote l'écriture collector/streaming; `FLIGHT_LIVE_SERVING_DIR` est monté en lecture seule par l'API comme `/live`. Cette séparation conserve la simulation historique annoncée par l'interface et permet à la page Observations de lire les positions OpenSky réelles. Les valeurs par défaut restent `./data` pour un clone préparé normalement.

L'authentification et la collecte sont réussies. Au dernier relevé, onze captures étaient persistées; le flux contenait 236 événements répartis sur 5 fenêtres, aucune entrée invalide, et l'instantané affichait 23 positions. Le test navigateur « Mode continu » a vu une nouvelle capture sans rechargement manuel.

La commande `docker compose --profile live down` puis `docker compose --profile live up -d --build --wait` a été exécutée sans option de suppression de volumes. Les services `web`, `api`, `collector` et `streaming` sont tous revenus healthy. Les fenêtres SQLite et le checkpoint Spark étaient encore présents après le redémarrage; le collecteur a repris ses captures.

La configuration locale `.env` active `COMPOSE_PROFILES=live`, pointe délibérément l'historique vers `./data-ci` tant que les données BTS ne sont pas récupérées, et garde le live dans `./data`. La commande standard `docker compose up -d --build --wait` démarre et vérifie les quatre services. Cette configuration correspond aux montages; ne pas la présenter comme un chargement BTS réel. La recherche sur Windows, WSL, les pièces jointes et les volumes Docker n'a retrouvé aucun des CSV bruts, ZIP, Parquet ou SQLite historiques. Le seul `Downloads/flight-analytics.csv` trouvé fait 1,6 Ko et ne contient que des agrégats journaliers.

Windows, WSL (Fedora Linux) et Docker ont tous échoué à télécharger le ZIP BTS avec une connexion réinitialisée/fermée. Sous Windows, la résolution DNS réussit; l'essai WSL a effectué trois reprises espacées. Aucune protection TLS n'a été désactivée. Le répertoire officiel [PREZIP](https://transtats.bts.gov/PREZIP/) référence les mois voulus, mais le ZIP reste indisponible depuis ce poste.

Après correction des préconditions (source réelle plutôt que zone simulation et pagination conditionnelle), les 18 tests Playwright passent. Un cas séparé injecte 26 entrées pour exercer réellement deux pages et vérifie que le bouton Suivant est désactivé sur la dernière page. Les tests Python (13), Spark (3), `smoke.py` et la parité de 30 prédictions (écart maximal 0) passent également.

**Mise à jour du 9 décembre 2026 :** le poste utilise désormais `FLIGHT_DATA_DIR=./data`. Le Parquet annuel republié de BTS (SHA-256 et URL consignés dans `data/raw/bts/source_provenance.json`) a produit trois CSV, deux exécutions batch et un modèle chronologique. L'API sert cet historique au lieu de `data-ci/`; les captures OpenSky restent sur le montage live séparé.

Le déploiement final expose 1 645 503 vols (janvier–mars 2025), 5 914 routes, 333 hubs et la prédiction du modèle retenu. Les quatre services web, API, collector et streaming sont healthy. Le smoke test, la vérification de parité Linux (30/30, delta 0) et les 18 tests Playwright réussissent. Limites : les archives ZIP BTS officielles ne sont pas accessibles depuis ce réseau; la source utilisée est un repack tiers et la distance non fournie est dérivée des coordonnées OurAirports. `data-ci/` demeure la fixture synthétique de tests.

## Livraison UI OpenSky — 9 décembre 2026

Le déploiement local courant a été reconstruit avec les services `web`, `api`, `collector`, `streaming` healthy sur `127.0.0.1:18427`. L'API lit toujours les artefacts historiques BTS; les positions réelles et le checkpoint Spark restent dans le stockage Live. Le contrôle observé a reçu des positions OpenSky directes et a affiché le collecteur et Structured Streaming actifs.

La page Observations lit `GET /api/v1/stream/analytics`. Spark persiste désormais les identifiants distincts, nombres en vol/au sol, altitudes et vitesses moyennes, pays déclarés, et positions de chaque fenêtre de cinq minutes. Une migration SQLite ajoute les colonnes sans effacer les fenêtres précédentes. Les anciennes fenêtres sans positions détaillées sont marquées comme incomplètes : le front n'affiche pas de faux décompte distinct. Les fenêtres `Simulation` et `OpenSky archive` restent identifiables et n'entrent pas dans les analyses `OpenSky direct`.

Le premier redémarrage après cette modification a confirmé que le checkpoint Spark antérieur a un schéma d'état incompatible avec la nouvelle agrégation. Ce checkpoint a été conservé; le flux utilise maintenant `checkpoint-v2` et rejoue les fichiers d'entrée dans la table de fenêtres SQLite à l'aide de clés et remplacements idempotents. Les anciennes fenêtres et captures ne sont pas effacées. Le test Spark crée un ancien checkpoint et une ancienne table, puis vérifie leur conservation et l'écriture au nouveau chemin.

Recette Docker de cette version : **17/17 tests unitaires Python, 3/3 scénarios Spark, 19/19 tests fonctionnels Chromium et 2/2 tests de régression CI**. Le smoke HTTP, Ruff et les 30 prédictions de parité (delta max 0) passent. Les captures desktop, tablette, mobile et thème clair sont sous `reports/screenshots`; le test mobile confirme que l'onglet sélectionné reste visible après navigation. Les rapports de résultats listent les commandes reproductibles.

## Recette de redémarrage final — 9 décembre 2026

Le redémarrage demandé `docker compose down` puis `docker compose up -d --build --wait` a été effectué sans option `-v`. Les services web, API, collector et streaming sont revenus healthy sur `127.0.0.1:18427`; le collecteur OpenSky et Spark Structured Streaming ont traité de nouvelles observations authentiques. Les sommes SHA-256 du manifeste courant, du modèle et de la base historique sont restées inchangées; le checkpoint `checkpoint-v2`, les fenêtres et l’historique sont conservés. Le contrôle de parité dans le conteneur Spark donne 30 prédictions, delta maximal 0. Les détails, ressources et captures figurent dans [l’audit final](FINAL_AUDIT_REPORT.md).
