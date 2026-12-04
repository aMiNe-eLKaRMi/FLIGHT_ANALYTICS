# Validation OpenSky et Structured Streaming

`start.ps1 -Live` lance le serveur et le worker. Celui-ci renouvelle le jeton en mémoire, collecte à intervalle configurable, archive le JSON brut, publie un fichier au dossier surveillé et fait traiter les fenêtres par Spark sans commande manuelle. La boîte testée est sud 30°, ouest −10°, nord 36°, est −4°. À 60 s, cette boîte de 36 degrés carrés utilise un budget théorique de 2 880 crédits par jour selon le barème OpenSky. Le worker impose un minimum selon la surface et le service respecte les délais 429. Les requêtes sont limitées à la zone configurée.

Tests contrôlés : jeton conservé puis renouvelé après 401, même capture archivée une seule fois, délai 429 remonté au planificateur, erreur de réseau et réponse JSON malformée. Les essais n'ont consommé aucun quota réel pour provoquer 401 ou 429. Les collectes réelles et la reprise du checkpoint sont exercées par le service et la suite Playwright. La page Observations permet de changer de zone, d'afficher une capture OpenSky réelle ou les fenêtres simulées et d'ouvrir les détails d'un aéronef. Elle actualise ses requêtes toutes les dix secondes.

Les fenêtres de cinq minutes retiennent les aéronefs distincts par zone et source. Le watermark est de trente minutes. Les positions invalides sont comptées séparément. La carte montre la dernière capture valide disponible avec date et source. Les observations des deux anciennes captures gardent le libellé historique OpenSky. Les nouvelles captures reçues par le worker portent OpenSky direct. Les archives ajoutées par un rejeu portent OpenSky archive.

Au contrôle de 14 h 40 UTC, quatre fenêtres contenaient des captures OpenSky direct. La fenêtre 14 h 35–14 h 40 UTC contenait 120 événements valides et 29 aéronefs distincts. Le test contrôlé Spark a vérifié la réouverture du checkpoint, l'exclusion d'un événement après fermeture de sa fenêtre et le maintien des compteurs d'aéronefs distincts et de positions invalides.

Référence OAuth2 et quotas [OpenSky REST API](https://openskynetwork.github.io/opensky-api/rest.html).
