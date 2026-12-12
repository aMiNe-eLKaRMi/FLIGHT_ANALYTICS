"""Build the French academic report DOCX from the verified project snapshot."""
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "Rapport_Final_Flight_Analytics.docx"
IMAGES = ROOT / "reports" / "screenshots" / "1440x900"


def set_cell_shading(cell, fill):
    props = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    props.append(shade)


def set_repeat_table_header(row):
    element = OxmlElement("w:tblHeader")
    element.set(qn("w:val"), "true")
    row._tr.get_or_add_trPr().append(element)


def keep_table_row_together(row):
    element = OxmlElement("w:cantSplit")
    row._tr.get_or_add_trPr().append(element)


def field(run, instruction):
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for item in (begin, instr, separate, text, end):
        run._r.append(item)


def set_cell_text(cell, value, bold=False, color=None):
    cell.text = str(value)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for paragraph in cell.paragraphs:
        paragraph.paragraph_format.space_after = Pt(2)
        for run in paragraph.runs:
            run.font.name = "Aptos"
            run.font.size = Pt(8.5)
            run.bold = bold
            if color:
                run.font.color.rgb = RGBColor(*color)


def table(doc, headers, rows, widths=None):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Light Shading Accent 1"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_repeat_table_header(tbl.rows[0])
    for i, header in enumerate(headers):
        set_cell_text(tbl.rows[0].cells[i], header, True, (255, 255, 255))
        set_cell_shading(tbl.rows[0].cells[i], "24476B")
    for row in rows:
        new_row = tbl.add_row()
        keep_table_row_together(new_row)
        cells = new_row.cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], value)
    if widths:
        for row in tbl.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return tbl


def add_bullet(doc, text):
    doc.add_paragraph(text, style="List Bullet")


def add_stage_table(doc):
    phases = [
        ("01 Sujet", "Objectif : étudier un cas concret d'analyse aérienne. Périmètre documenté : trafic déclaré, ponctualité, réseau de routes, prédiction expérimentale et observations live. Technologies choisies : Spark et application web; l'approbation pédagogique reste une pièce à confirmer."),
        ("02 Besoins", "Objectif : organiser les usages observables. Les besoins issus de l'application couvrent l'historique, les indicateurs, les filtres, les exports, la qualité, le réseau, la prédiction et les positions temps réel. Décision : isoler le flux ADS-B des vols commerciaux."),
        ("03 Spécifications", "Objectif : rendre le périmètre testable. Les sept pages correspondent aux vues d'ensemble, trafic, retards, prédiction, observations, réseau et qualité. Les contrôles d'entrée se prolongent par des routes API paginées et des scénarios Playwright."),
        ("04 Sources", "Objectif : assembler faits et géographie. La source est un miroir public MATH vs VIBES déclaré BTS; OurAirports fournit coordonnées et noms; OpenSky fournit des positions. Les ZIP BTS officiels étaient inaccessibles depuis le réseau vérifié; l'empreinte et la limite du miroir sont consignées."),
        ("05 Architecture", "Objectif : séparer calcul, service et temps réel. PySpark prépare les faits; Parquet conserve les sorties analytiques; Scala GraphX calcule le graphe; SQLite sert l'API FastAPI; React présente les résultats. Le streaming utilise son propre checkpoint et ses propres tables."),
        ("06 Base", "Objectif : conserver des sorties consultables et reproductibles. Les faits Parquet sont associés à un snapshot SQLite par identifiant d'exécution. Les tables de service incluent agrégats journaliers, qualité, aéroports, fréquences de retard et sorties GraphX; le modèle conserve sa référence au snapshot."),
        ("07 Ingestion", "Objectif : lire plusieurs formats et alimenter les positions. Le batch accepte CSV, JSON et JSONL en appliquant les alias documentés; les captures OpenSky sont archivées avec horodatage. Les secrets viennent de la configuration locale ou du secret Compose, jamais du code source."),
        ("08 Qualité", "Objectif : rendre les incohérences mesurables. Le batch normalise codes, dates et nombres, déduplique, compte les invalides et enrichit les aéroports. La fiche OurAirports historique du code PBI est un alias connu; la distance manquante est dérivée par grand cercle et signalée."),
        ("09 RDD", "Objectif : illustrer l'API RDD demandée. Le pipeline transforme les codes transporteurs en paires (code, 1), applique `reduceByKey` et sélectionne les premiers comptes. La mesure est enregistrée dans le manifeste sous `rdd_top`."),
        ("10 DataFrames", "Objectif : traiter des colonnes typées et des jointures distribuées. Les DataFrames portent le nettoyage, la jointure avec les aéroports, les retards admissibles, les statistiques de qualité et les écritures Parquet partitionnées. Aucun problème distinct n'est inventé au-delà des limites de données consignées."),
        ("11 Spark SQL", "Objectif : exprimer les agrégats relationnels. Une vue temporaire du lot alimente la requête analytique journalière, et un groupement origine-destination compte les vols des arêtes sans boucles. Ce Parquet constitue l'entrée explicite de GraphX."),
        ("12 GraphX", "Objectif : répondre au besoin de graphe natif. Scala construit `Graph` à partir de RDD de `VertexId` et `Edge`; les IDs viennent du tri IATA. `inDegrees`, `outDegrees`, `degrees` et l'agrégation des poids produisent les métriques et volumes. Les routes et degrés sont comparés exhaustivement."),
        ("13 MLlib", "Objectif : évaluer le risque d'un retard d'au moins 15 minutes. La séparation chronologique réserve janvier aux historiques, 180 000 lignes à l'apprentissage, mars à la validation et au test. Régression, arbre et forêt sont comparés; l'arbre gagne sur le critère de validation, seuil 0,46."),
        ("14 OpenSky", "Objectif : obtenir des observations de vol live. Le collecteur utilise OAuth2 client credentials, met en cache le jeton jusqu'à `expires_in` moins une marge, respecte l'intervalle et les en-têtes de quota. Après 1 800 s annoncées, un renouvellement naturel est journalisé; une capture de 34 états suit immédiatement, sans exposer le jeton."),
        ("15 Streaming", "Objectif : transformer les archives en mesures récentes. Structured Streaming lit les fichiers, valide les états, agrège en fenêtres avec watermark et checkpoint. La version enrichie a nécessité de conserver l'ancien checkpoint et d'utiliser `checkpoint-v2`; les fenêtres historiques restent persistées."),
        ("16 API", "Objectif : exposer des réponses stables à l'interface. FastAPI valide les filtres, sert SQLite en lecture, pagine les routes, expose les prédictions et agrégats live. Le réseau non filtré provient des tables GraphX; la carte recalculée sous filtres reste SQL."),
        ("17 Frontend", "Objectif : rendre les analyses navigables. React assemble tableaux, cartes, graphiques, recherche d'aéroport, filtres et formulaires. Playwright couvre les sept pages aux tailles desktop, tablette et mobile, les thèmes, les exports et l'actualisation automatique."),
        ("18 Docker", "Objectif : rendre l'exécution portable. Compose distingue Web/API, les tâches Spark et le profil Live. Pour éviter une installation Scala sur Windows, l'image Spark compile le job avec `scala.tools.nsc.Main` et les JAR PySpark, puis le lance par `spark-submit`."),
        ("19 Vérification", "Objectif : relier chaque résultat à une preuve. Les suites Python et Spark testent API, nettoyage et Streaming; un graphe déterministe vérifie les poids et IDs; Playwright couvre les interactions; `verify_data.py` recalcule depuis CSV. Ruff, smoke HTTP et parité ML/API complètent les contrôles."),
        ("20 Difficultés", "Difficultés attestées : ZIP BTS non accessibles, champ distance absent, alias PBI, schéma checkpoint évolutif et expiration OAuth2. Les réponses sont provenance qualifiée, distance dérivée signalée, alias explicite, checkpoint versionné conservé et renouvellement contrôlé/loggé sans secret."),
        ("21 Résultats", "Objectif : établir un état mesuré. Le lot compte 1 645 503 vols, 5 914 routes et 333 sommets; GraphX correspond aux anciens résultats et au CSV. Le modèle final atteint F1 test 0,3514 avec précision 22,30 %, rappel 82,74 % et ROC AUC 0,5995."),
        ("22 Limites", "Les archives officielles mensuelles n'ont pas été obtenues; distance est estimée; le modèle produit de nombreux faux positifs; la couverture OpenSky dépend de l'ADS-B. Le nombre de membres, l'accord enseignante, les présentations et l'échéance ne sont pas inférables du dépôt."),
        ("23 Conclusion", "Le livrable rassemble les paradigmes Spark du module dans une application Dockerisée. GraphX est maintenant le graphe de production et ses sorties atteignent l'interface. Les preuves techniques sont distinguées des réserves de source, de modèle et des confirmations administratives."),
    ]
    table(doc, ["Étape", "Objectif, méthode et résultat documenté"], phases, [3.1, 14.0])


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.1)
    section.right_margin = Cm(2.1)
    styles = doc.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10)
    styles["Normal"].paragraph_format.space_after = Pt(5)
    for style_name, size, color in (("Title", 26, "183153"), ("Heading 1", 17, "183153"),
                                    ("Heading 2", 12, "2B6590")):
        style = styles[style_name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Flight Analytics · Rapport académique · ")
    field(footer.add_run(), "PAGE")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(80)
    r = p.add_run("UNIVERSITÉ / ÉTABLISSEMENT À COMPLÉTER")
    r.bold, r.font.size, r.font.color.rgb = True, Pt(13), RGBColor(36, 71, 107)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(55)
    run = p.add_run("FLIGHT ANALYTICS")
    run.bold, run.font.size, run.font.color.rgb = True, Pt(30), RGBColor(24, 49, 83)
    p = doc.add_paragraph("Analyse distribuée du trafic aérien, du réseau et des retards")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.runs[0].font.size = Pt(16)
    p = doc.add_paragraph("Rapport de projet — Processus décisionnel Big Data")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(22)
    table(doc, ["Information", "Valeur"], [
        ("Enseignante", "Pr. BENHADDI Meriem"),
        ("Année universitaire", "2026 / 2027"),
        ("Membres du groupe", "À compléter — groupe de 3 à 4 personnes"),
        ("Établissement", "À compléter"),
        ("Date de remise", "À confirmer selon l'échéance officielle"),
    ], [5.0, 12.1])
    p = doc.add_paragraph("Version documentée le 12 décembre 2026")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(28)
    doc.add_page_break()

    doc.add_heading("Table des matières", level=1)
    p = doc.add_paragraph()
    field(p.add_run(), 'TOC \\o "1-2" \\h \\z \\u')
    doc.add_paragraph("La table est navigable dans Word; actualiser les champs si la pagination change.")
    doc.add_page_break()

    doc.add_heading("Résumé", level=1)
    doc.add_paragraph(
        "Flight Analytics est une application de démonstration Big Data consacrée aux vols déclarés aux États-Unis. "
        "Elle combine un historique BTS du premier trimestre 2025, des indicateurs de ponctualité, un graphe "
        "aérien exécuté par Apache Spark GraphX natif, un modèle de classification MLlib et des observations "
        "OpenSky traitées séparément par Structured Streaming. Les résultats sont servis par FastAPI et consultés "
        "dans une interface React. L'historique vérifié contient 1 645 503 vols. Le rapport distingue les résultats "
        "mesurés des limites de provenance, de prédiction et des obligations administratives à confirmer."
    )
    table(doc, ["Indicateur", "Valeur du snapshot"], [
        ("Période", "1 janvier–31 mars 2025"),
        ("Vols", "1 645 503"),
        ("Retards ≥ 15 min", "317 266 sur 1 611 046 arrivées renseignées"),
        ("Annulations / déroutements", "30 640 / 3 817"),
        ("Réseau dirigé", "5 914 liaisons; 333 aéroports-sommets"),
        ("Modèle final", "Arbre de décision MLlib; F1 test 0,3514"),
    ], [7.2, 9.9])

    doc.add_heading("1. Contexte, problématique et objectifs", level=1)
    doc.add_paragraph(
        "Le transport aérien produit des événements nombreux, temporels et géographiques. Le projet vise à "
        "transformer des données de vols en indicateurs de trafic et de retard, à représenter les liaisons en réseau, "
        "à proposer une estimation expérimentale du risque de retard et à illustrer l'ingestion en continu de positions ADS-B."
    )
    doc.add_heading("Objectifs", level=2)
    for item in [
        "Mettre en œuvre RDD, DataFrames, Spark SQL, Structured Streaming, MLlib et GraphX dans une chaîne reproductible.",
        "Préserver les données historiques et leurs métadonnées de provenance dans des formats adaptés à l'analyse et au service.",
        "Présenter les résultats dans une application Dockerisée avec des vues historiques et temps réel distinctes.",
        "Évaluer avec des contrôles de qualité, des tests et des comparaisons indépendantes.",
    ]:
        add_bullet(doc, item)

    doc.add_heading("2. Cahier des charges et fonctionnalités", level=1)
    table(doc, ["Vue", "Fonctions principales"], [
        ("Vue d'ensemble", "Indicateurs de volume, retards, annulations, couverture et provenance."),
        ("Trafic", "Agrégations par période, transporteur, aéroport ou pays; filtres et exports."),
        ("Retards", "Distribution des retards, moyennes, médianes et annulations."),
        ("Prédiction", "Formulaire de score, seuil et métriques du modèle expérimental."),
        ("Observations", "Positions OpenSky, fenêtres live, recherche et filtres de carte."),
        ("Réseau", "Carte de routes, recherche d'aéroport, classement des hubs et volumes."),
        ("Qualité des données", "Valeurs manquantes, période, compteurs, sources et limites."),
    ], [4.0, 13.1])

    doc.add_heading("3. Sources et modèle de données", level=1)
    doc.add_paragraph(
        "Les vols sont tirés d'un miroir Parquet annuel public MATH vs VIBES qui déclare le jeu BTS « Reporting Carrier "
        "On-Time Performance » comme origine. Les comptes locaux ont été recoupés et les empreintes sont consignées "
        "dans le manifeste de provenance. Les ZIP mensuels officiels n'étaient pas accessibles depuis le réseau utilisé "
        "lors de la vérification; les données ne sont donc pas présentées comme des téléchargements directs BTS. "
        "Le miroir ne contient pas Distance. Le pipeline estime la distance en miles selon la formule de grand cercle "
        "sur les coordonnées OurAirports et expose le nombre de valeurs dérivées."
    )
    table(doc, ["Entité", "Champs et rôle"], [
        ("Vol", "Date de service, transporteur, origine, destination, horaire, retards, annulation, déroutement, distance."),
        ("Aéroport", "Codes IATA/ICAO, nom, municipalité, pays et coordonnées."),
        ("Agrégat journalier", "Grain date/transporteur/origine/destination et compteurs de performance."),
        ("Route GraphX", "Arête dirigée origine→destination; poids égal au nombre de vols de cette liaison."),
        ("Observation live", "Capture datée OpenSky; position et attributs ADS-B, conservés séparément de l'historique BTS."),
    ], [4.0, 13.1])

    doc.add_heading("4. Architecture et échanges", level=1)
    doc.add_paragraph(
        "Le batch Python lit les entrées, prépare les colonnes et écrit les faits ainsi qu'un Parquet de routes agrégées. "
        "Un job Scala natif GraphX consomme ce Parquet et produit routes, sommets, degrés et trafics de sommets. Le batch "
        "publie les tables de service dans SQLite et ne fait pointer le manifeste courant sur ce snapshot qu'après réussite "
        "de la publication GraphX. FastAPI lit SQLite et le modèle MLlib; React consomme ces routes HTTP. Le chemin live "
        "collecte OpenSky, archive le JSON puis traite les fichiers par Structured Streaming avec checkpoint versionné."
    )
    table(doc, ["Flux", "Composants"], [
        ("Historique", "BTS / OurAirports → PySpark → Parquet → Scala GraphX → SQLite → FastAPI → React"),
        ("Prédiction", "Parquet historique → features chronologiques → Spark MLlib → modèle et métriques → API"),
        ("Temps réel", "OpenSky OAuth2 → JSON brut → Structured Streaming → fenêtres/checkpoint → API → page Observations"),
    ], [3.2, 13.9])

    doc.add_heading("5. Mise en œuvre Spark", level=1)
    doc.add_heading("RDD, DataFrames et Spark SQL", level=2)
    doc.add_paragraph(
        "Le traitement RDD convertit chaque compagnie en paire (code, 1), réduit les comptes par clé et sélectionne les "
        "plus fréquentes. Les DataFrames portent les étapes typées de nettoyage, d'enrichissement par aéroport, de calcul "
        "des retards admissibles et d'écriture Parquet. La requête SQL calcule les indicateurs journaliers et l'agrégat "
        "des routes. L'utilisation conjointe montre les paradigmes demandés et maintient la séparation entre transformation "
        "distribuée et stockage de consultation."
    )
    doc.add_heading("Graphe orienté avec GraphX natif", level=2)
    doc.add_paragraph(
        "Le job Scala utilise org.apache.spark.graphx.Graph, Edge et VertexId ainsi que les RDD de sommets et d'arêtes. "
        "Les codes IATA distincts apparaissant dans les routes sont triés et numérotés à partir de 1; cette règle rend les "
        "identifiants reproductibles pour un même ensemble de codes. Les poids de routes répétées sont additionnés dans "
        "GraphX. Les degrés `inDegrees`, `outDegrees` et `degrees` mesurent les connexions distinctes. Une agrégation "
        "sur les attributs des arêtes additionne séparément les volumes entrants et sortants. La page Réseau lit les tables "
        "SQLite alimentées par cette sortie; ses routes filtrées sont recalculées par SQL historique, et le snapshot non filtré "
        "est celui du graphe GraphX."
    )
    doc.add_heading("Machine Learning avec MLlib", level=2)
    doc.add_paragraph(
        "Le protocole réserve une période antérieure aux historiques de catégories, puis sépare chronologiquement "
        "apprentissage, validation et test. Les candidats comprennent régression logistique, arbre de décision et forêt "
        "aléatoire. Le critère de sélection est le F1 de validation et le seuil retenu est 0,46. L'arbre est le modèle publié "
        "par l'API; les scores du test sont calculés sur 271 249 vols admissibles."
    )
    table(doc, ["Métrique du modèle final", "Valeur"], [
        ("F1 validation / seuil", "0,3827 / 0,46"),
        ("F1 test", "0,3514"),
        ("Précision / rappel test", "22,30 % / 82,74 %"),
        ("ROC AUC / PR AUC", "0,5995 / 0,2103"),
        ("Brier / effectif test", "0,2545 / 271 249"),
    ], [8.2, 8.9])
    doc.add_paragraph(
        "La précision faible indique beaucoup de faux positifs: ce modèle sert d'expérience pédagogique et ne doit pas être "
        "interprété comme un outil opérationnel de décision. Il n'a pas été réentraîné pour ce rapport."
    )

    doc.add_heading("6. OpenSky et Structured Streaming", level=1)
    doc.add_paragraph(
        "Le collecteur obtient des jetons OAuth2 avec le flux client credentials, met en cache l'access token jusqu'à "
        "expires_in moins une marge de sécurité et relance l'authentification à expiration ou après un HTTP 401. Les jetons "
        "et secrets ne sont pas consignés dans ce rapport. Les appels OpenSky respectent la cadence configurée et les en-têtes "
        "de quota; les positions sont archivées sans les interpréter comme des retards commerciaux. Structured Streaming "
        "lit les archives, applique les contrôles et fenêtres temporelles, puis persiste les événements avec un checkpoint. "
        "L'authentification, la collecte et le traitement ont fonctionné pendant la période observée; un renouvellement après "
        "expiration naturelle est apprécié au regard de la durée expires_in et des captures qui continuent, sans journaliser "
        "la valeur du jeton."
    )

    doc.add_heading("7. API, interface et Docker", level=1)
    doc.add_paragraph(
        "FastAPI valide les paramètres, construit les filtres et renvoie les résultats paginés. La couche React présente "
        "les séries et tableaux, une carte Leaflet et les formulaires d'interaction. Docker Compose maintient les composants "
        "web/API et les tâches Spark; le profil live ajoute collecteur et streaming. L'image Spark installe Java 17 et compile "
        "le code Scala à l'aide du compilateur livré avec PySpark, puis la commande de batch exécute le JAR avec `spark-submit`. "
        "L'utilisateur n'a pas à installer Scala manuellement. Les résultats et checkpoints demeurent dans le répertoire de données."
    )
    for file, caption in [("overview.png", "Vue d'ensemble du snapshot historique"),
                          ("graphx-network-proof.png", "Page Réseau — degrés et volumes affichés depuis GraphX"),
                          ("prediction.png", "Page de prédiction du modèle expérimental"),
                          ("live.png", "Page Observations temps réel")]:
        image = ROOT / "reports" / "screenshots" / file
        if image.is_file():
            doc.add_picture(str(image), width=Inches(6.35))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            p = doc.add_paragraph(caption)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.runs[0].italic = True

    doc.add_page_break()
    doc.add_heading("8. Étapes chronologiques de réalisation", level=1)
    doc.add_paragraph(
        "La chronologie suit l'organisation réelle des modules, l'historique Git et les rapports de recette. Elle ne prête "
        "pas de dates ou de décisions non établies. Chaque phase relie besoin, technologie et livrable observable."
    )
    add_stage_table(doc)

    doc.add_heading("9. Résultats et validation", level=1)
    table(doc, ["Contrôle", "Résultat"], [
        ("Vols Janvier / Février / Mars", "539 747 / 504 884 / 600 872"),
        ("Total / retards ≥15 / annulations / déroutements", "1 645 503 / 317 266 / 30 640 / 3 817"),
        ("Routes / sommets attendus du snapshot", "5 914 / 333"),
        ("Interface", "Sept pages; suites Playwright vérifiées aux quatre résolutions et dans les thèmes clair/sombre."),
        ("Python / Spark / navigateur", "17 / 3 / 25 tests réussis; un test de capture baseline est ignoré par configuration."),
        ("GraphX", "Graphe déterministe et snapshot réel; comparaison exhaustive des 5 914 routes et 333 hubs."),
        ("Parité modèle / smoke", "30 prédictions à delta nul; smoke HTTP réussi."),
    ], [7.5, 9.6])
    doc.add_paragraph(
        "Le résultat Playwright se compose des tests fonctionnels, live et régressions. Le test CI qui attend 1 280 vols "
        "a été exécuté sur un snapshot fixture isolé; il ne doit pas être dirigé vers le snapshot BTS de 1 645 503 vols. "
        "Les détails des commandes et sorties sont dans `reports/09_TEST_RESULTS.md` et `reports/05_GRAPH_VALIDATION.md`."
    )

    doc.add_heading("10. Conformité au Projet.pdf", level=1)
    table(doc, ["Exigence académique", "État et preuve"], [
        ("Cas d'usage et document descriptif", "Application concrète, objectif et fonctionnalités détaillés."),
        ("Base de données", "SQLite de service avec données persistantes Parquet."),
        ("RDD, DataFrames, Spark SQL", "Comptage RDD, transformations DataFrames et agrégations SQL."),
        ("Spark Streaming", "Structured Streaming, fenêtres et checkpoint."),
        ("MLlib", "Comparaison chronologique, métriques et modèle final versionné."),
        ("GraphX", "PASS — job natif Scala, IDs stables, poids/degrés comparés au snapshot et données affichées dans Réseau."),
        ("Application et rapport", "Sept pages, API, objectifs, spécifications et étapes réelles décrites."),
        ("Groupe, validation du sujet, séances, échéance", "Non vérifiable depuis le dépôt; confirmation de l'équipe requise."),
    ], [7.0, 10.1])

    doc.add_heading("11. Difficultés, limites et perspectives", level=1)
    for item in [
        "Provenance : le dataset est un miroir tiers déclaré BTS; les ZIP mensuels originaux n'ont pas été accessibles sur le réseau utilisé.",
        "Distance : le champ n'existant pas dans ce repack, la distance est dérivée de coordonnées géographiques et non présentée comme la distance BTS mesurée.",
        "Modèle : la précision de 22,30 % et les faux positifs nombreux limitent l'utilité prédictive hors démonstration académique.",
        "Temps réel : la couverture dépend de l'API OpenSky et de la réception ADS-B dans la boîte observée; elle ne représente pas l'ensemble du trafic commercial.",
        "Administration : l'identité des membres, l'accord enseignant, les présentations de séance et la date de remise doivent être confirmés par le groupe.",
    ]:
        add_bullet(doc, item)
    doc.add_paragraph(
        "Les perspectives raisonnables sont la comparaison avec les archives officielles BTS si elles deviennent accessibles, "
        "l'élargissement temporel du jeu de test, et l'ajout d'une preuve d'expiration OAuth2 instrumentée sans exposer les jetons."
    )

    doc.add_heading("Conclusion", level=1)
    doc.add_paragraph(
        "Flight Analytics assemble une chaîne distribuée intégrant les principales familles d'API Apache Spark demandées, "
        "un service d'analyse et une interface de démonstration. Le graphe natif GraphX a été exécuté sur l'historique, ses "
        "routes et degrés concordent avec les références et ses hubs sont servis dans l'application. Les limites méthodologiques "
        "sont explicitées; les obligations administratives restent à compléter par les personnes concernées."
    )
    doc.add_heading("Références bibliographiques", level=1)
    refs = [
        "Projet.pdf, consignes du module Processus décisionnel Big Data, document fourni pour cette mission.",
        "Apache Spark, GraphX Programming Guide, https://spark.apache.org/docs/latest/graphx-programming-guide.html (consulté le 12 décembre 2026).",
        "Apache Spark, Structured Streaming Programming Guide, https://spark.apache.org/docs/latest/streaming/index.html (consulté le 12 décembre 2026).",
        "Apache Spark, MLlib Guide, https://spark.apache.org/docs/latest/ml-guide.html (consulté le 12 décembre 2026).",
        "Bureau of Transportation Statistics, TranStats, https://www.transtats.bts.gov/ (documentation de la source déclarée par le jeu).",
        "MATH vs VIBES, miroir BTS annuel, https://data.mathvsvibes.com/bts/bts_2025.parquet (source republiée décrite dans le manifeste local).",
        "OurAirports, Airport Data, https://ourairports.com/data/ (noms et coordonnées d'aéroports).",
        "OpenSky Network, REST API, https://openskynetwork.github.io/opensky-api/rest.html (observations ADS-B).",
        "FastAPI Documentation, https://fastapi.tiangolo.com/; React Documentation, https://react.dev/.",
    ]
    for ref in refs:
        doc.add_paragraph(ref, style="List Number")

    doc.core_properties.title = "Flight Analytics — Rapport final académique"
    doc.core_properties.subject = "Projet de processus décisionnel Big Data"
    doc.core_properties.author = "Groupe Flight Analytics — noms à compléter"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build()
