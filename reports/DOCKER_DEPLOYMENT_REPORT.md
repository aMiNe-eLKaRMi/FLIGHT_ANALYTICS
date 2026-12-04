# Déploiement Docker de Flight Analytics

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
