"""PDF elegant rose poudre : avancement de la semaine vs semaines precedentes.

Genere presentation/Smart_Resto_360_avancement_15-12-2026.pdf (4 pages) :
  1. Couverture + chiffres cles de la semaine
  2. Avant (Sem.1-7, ~73 %) vs Cette semaine (15/12) — tableau comparatif
  3. Preuves chiffrees (graphiques reels generes par scripts/make_slides.py)
  4. DERNIERE PAGE : comment tout lancer devant l'encadrant, pas a pas

Usage:
    python -m scripts.make_pdf_avancement
"""

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
PRES = ROOT / "presentation"
OUT = PRES / "Smart_Resto_360_avancement_15-12-2026.pdf"
CHARTS = PRES / "charts"

# Palette rose poudre elegante
ROSE_BG = colors.HexColor("#FDF3F6")
ROSE_BAND = colors.HexColor("#F3D3DE")
ROSE_DEEP = colors.HexColor("#C4507C")
ROSE_DARK = colors.HexColor("#7A2E4A")
PLUM = colors.HexColor("#5B2A3A")
GOLD = colors.HexColor("#C9A86A")
ROW_ALT = colors.HexColor("#FBEBF0")
LINE = colors.HexColor("#E5B8C6")
WHITE = colors.white

styles = {
    "cover_title": ParagraphStyle("cover_title", fontName="Times-Bold", fontSize=34,
                                  leading=38, textColor=ROSE_DARK, alignment=TA_CENTER),
    "cover_sub": ParagraphStyle("cover_sub", fontName="Times-Italic", fontSize=15,
                                leading=20, textColor=ROSE_DEEP, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="Times-Bold", fontSize=17, leading=21,
                         textColor=ROSE_DARK, spaceBefore=6, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Times-Bold", fontSize=12.5, leading=16,
                         textColor=ROSE_DEEP, spaceBefore=10, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15.5,
                           textColor=PLUM, alignment=TA_LEFT, spaceAfter=5),
    "bullet": ParagraphStyle("bullet", parent=ParagraphStyle("b", fontName="Helvetica",
                                                              fontSize=10.5, leading=15.5,
                                                              textColor=PLUM),
                             leftIndent=14, bulletIndent=4, spaceAfter=3),
    "small": ParagraphStyle("small", fontName="Helvetica-Oblique", fontSize=9, leading=12,
                            textColor=colors.HexColor("#9A6B7D"), alignment=TA_CENTER),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=9.5, leading=12.5, textColor=PLUM),
    "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=9.5, leading=12.5, textColor=PLUM),
    "cellw": ParagraphStyle("cellw", fontName="Helvetica-Bold", fontSize=9.5, leading=12.5, textColor=WHITE),
    "kpi_num": ParagraphStyle("kpi_num", fontName="Times-Bold", fontSize=19, leading=22,
                              textColor=ROSE_DARK, alignment=TA_CENTER),
    "kpi_lab": ParagraphStyle("kpi_lab", fontName="Helvetica", fontSize=8.5, leading=11,
                              textColor=ROSE_DEEP, alignment=TA_CENTER),
    "cmd": ParagraphStyle("cmd", fontName="Courier-Bold", fontSize=9.5, leading=13, textColor=PLUM),
    "step": ParagraphStyle("step", fontName="Helvetica", fontSize=10, leading=14.5,
                           textColor=PLUM, spaceAfter=4),
}


def _header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(ROSE_BG)
    canvas.rect(0, 0, w, h, fill=1, stroke=0)
    canvas.setFillColor(ROSE_BAND)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, h - 17.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
    canvas.setFillColor(ROSE_DARK)
    canvas.setFont("Times-Bold", 10)
    canvas.drawString(15 * mm, h - 10 * mm, "SMART RESTO 360")
    canvas.setFont("Helvetica", 8.5)
    canvas.drawRightString(w - 15 * mm, h - 10 * mm, "PFA 2026/2027 — EMSI")
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.7)
    canvas.line(15 * mm, 13 * mm, w - 15 * mm, 13 * mm)
    canvas.setFillColor(colors.HexColor("#9A6B7D"))
    canvas.setFont("Helvetica", 8)
    canvas.drawString(15 * mm, 9 * mm, "Avancement de la semaine — du prototype au flux video reel")
    canvas.drawRightString(w - 15 * mm, 9 * mm, f"{doc.page}")
    canvas.restoreState()


def _p(text, style="body"):
    return Paragraph(text, styles[style])


def _bullets(items):
    return [_p(f"•&nbsp;&nbsp;{t}", "bullet") for t in items]


def _styled_table(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.6, LINE),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [WHITE, ROW_ALT]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), ROSE_DEEP),
                  ("TEXTCOLOR", (0, 0), (-1, 0), WHITE)]
    t.setStyle(TableStyle(style))
    return t


def _cmd_box(cmd):
    t = Table([[Paragraph(cmd.replace("\n", "<br/>"), styles["cmd"])]], colWidths=[170 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7E3EC")),
        ("BOX", (0, 0), (-1, -1), 0.8, ROSE_DEEP),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("ROUNDEDCORNERS", [5, 5, 5, 5]),
    ]))
    return t


def build(ml_res):
    doc = SimpleDocTemplate(str(OUT), pagesize=A4,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=22 * mm, bottomMargin=16 * mm,
                            title="Smart Resto 360 — Avancement de la semaine (15/12/2026)",
                            author="Malak AZALIM & Mouad RAJI")
    W = 180 * mm
    story = []

    # ---------------- Page 1 : couverture + chiffres cles ----------------
    story.append(Spacer(1, 10 * mm))
    story.append(_p("Smart Resto 360", "cover_title"))
    story.append(Spacer(1, 3 * mm))
    story.append(_p("Avancement de la semaine", "cover_sub"))
    story.append(_p("Du prototype pilote sur donnees simulees au flux video reel<br/>"
                    "qui alimente le dashboard en direct", "cover_sub"))
    story.append(Spacer(1, 5 * mm))
    story.append(HRFlowable(width="55%", thickness=1.4, color=GOLD, hAlign="CENTER"))
    story.append(Spacer(1, 6 * mm))
    info = [
        [_p("<b>Projet</b>", "cellb"), _p("Smart Resto 360 — supervision de salle de restaurant "
                                          "(YOLO + ByteTrack, Kafka, PySpark Medallion, ML, dashboard)", "cell")],
        [_p("<b>Equipe</b>", "cellb"), _p("Malak AZALIM &amp; Mouad RAJI — EMSI, 5<sup>e</sup> annee Ingenierie", "cell")],
        [_p("<b>Encadrant</b>", "cellb"), _p("M. Nadir YOUNESS", "cell")],
        [_p("<b>Reference</b>", "cellb"), _p("Fiche d'avancement §1–§15 (scripts/avancement.txt) et "
                                           "cahier des charges V2", "cell")],
        [_p("<b>Periode</b>", "cellb"), _p("Semaines 1–7 (avant) → semaine du 15 decembre 2026 (cette semaine)", "cell")],
    ]
    story.append(_styled_table(info, [30 * mm, 150 * mm], header=False))
    story.append(Spacer(1, 7 * mm))
    story.append(_p("Les chiffres de cette semaine", "h1"))
    kpis = [
        [_p("87,2 %", "kpi_num"), _p("105", "kpi_num"), _p("110", "kpi_num"), _p("10/10", "kpi_num")],
        [_p("mAP50 du modele<br/>YOLO11n v2 (test)", "kpi_lab"),
         _p("clients detectes<br/>sur video CCTV reelle", "kpi_lab"),
         _p("evenements<br/>« table occupee »", "kpi_lab"),
         _p("tests automatiques<br/>verts", "kpi_lab")],
    ]
    kt = Table(kpis, colWidths=[45 * mm] * 4)
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7E3EC")),
        ("BOX", (0, 0), (-1, -1), 0.8, ROSE_DEEP),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, 0), 7),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    story.append(kt)
    story.append(Spacer(1, 5 * mm))
    story.append(_p("En une phrase : le projet savait deja detecter (Sem. 3) et calculer (Sem. 6-7) ; "
                    "cette semaine, il <b>voit en direct</b> — une vraie camera alimente l'interface, "
                    "et chaque ecran affiche des valeurs produites par le modele.", "body"))
    story.append(_p("Progression globale : <b>73 % → 78 %</b> en comptant le rapport (encore a produire) — "
                    "soit <b>~88 % sur le perimetre technique</b>. Le detail suit.", "body"))

    # ---------------- Page 2 : avant vs cette semaine ----------------
    story.append(PageBreak())
    story.append(_p("1 &nbsp;·&nbsp; Avant / Apres — l'avancement en un tableau", "h1"))
    story.append(_p("Etat au demarrage de la semaine (fiche §8, global ~73 %) versus etat au 15/12 "
                    "(ajouts §9–§15). Les pourcentages sont ceux de la fiche d'avancement.", "body"))
    rows = [
        [_p("<b>Pilier</b>", "cellw"), _p("<b>Avant cette semaine</b>", "cellw"),
         _p("<b>Cette semaine (15/12)</b>", "cellw"), _p("<b>%</b>", "cellw")],
        [_p("Dataset + contrat", "cellb"), _p("5 classes figees, schema TableEvent", "cell"),
         _p("Inchange (base solide reutilisee)", "cell"), _p("100", "cell")],
        [_p("Modele YOLO11n v2", "cellb"), _p("Entraine, evalue (mAP50 0,872)", "cell"),
         _p("Seuil optimal mesure : 0,30 (balayage F1 sur 250 images test) ; affiche dans l'interface", "cell"),
         _p("100", "cell")],
        [_p("Flux video reel", "cellb"), _p("Code CLI ecrit, <b>jamais execute sur source reelle</b>", "cell"),
         _p("<b>Execute</b> : MP4 importe, URL directe et video dataset testees ; CCTV reelle : 105 clients detectes", "cell"),
         _p("75 → 95", "cellb")],
        [_p("Logique tables", "cellb"), _p("Polygones theoriques : 0 table reconnue sur video reelle", "cell"),
         _p("<b>Calibration par camera</b> (profil cctv_resto) : 0 → 110 tables occupees detectees", "cell"),
         _p("—", "cell")],
        [_p("Kafka → MongoDB", "cellb"), _p("Code pret, Docker/WSL bloque", "cell"),
         _p("Inchange (reste a valider en reel ; degrade JSON operationnel)", "cell"), _p("60", "cell")],
        [_p("Medallion Spark", "cellb"), _p("Valide sur donnees d'exemple", "cell"),
         _p("Gold genere aussi depuis les evenements CCTV reels", "cell"), _p("90 → 95", "cellb")],
        [_p("Alertes metier", "cellb"), _p("Regles validees par tests", "cell"),
         _p("Affichees en direct dans le dashboard, y compris depuis la session video", "cell"), _p("100", "cell")],
        [_p("ML predictif", "cellb"), _p("Valide uniquement sur donnees simulees", "cell"),
         _p("<b>Recalib re sur 565 evenements reels</b> (holdout temporel CCTV : F1 0,80)", "cell"),
         _p("65 → 70", "cellb")],
        [_p("Dashboard", "cellb"), _p("Code pret, demo jamais lancee, donnees mock", "cell"),
         _p("<b>Design de l'encadrant applique</b> (dark, 2 zones, 4 blocs) + video live integree + mode session en secondes", "cell"),
         _p("60 → 90", "cellb")],
        [_p("Rapport + slides", "cellb"), _p("Fiche de revision deposee", "cell"),
         _p("Mini-presentation de demo generee (7 slides + graphiques, notes orateur)", "cell"),
         _p("0 → 30", "cellb")],
    ]
    story.append(_styled_table(rows, [32 * mm, 52 * mm, 76 * mm, 20 * mm]))
    story.append(Spacer(1, 4 * mm))
    story.append(_p("Ce qui a change de nature cette semaine", "h2"))
    for b in _bullets([
        "<b>Du simule au reel</b> : les ecrans ne montrent plus seulement le mock — une vraie video CCTV produit les detections, les etats de tables et les graphiques.",
        "<b>De l'heure a la seconde</b> : faute logique corrigee — les graphiques de session utilisent la duree reelle de la video ; les courbes horaires sont reservees au Gold historique, etiquetees comme telles.",
        "<b>Du theorique au calibre</b> : chaque camera a son profil de tables ; la calibration est <b>montree</b> (0 → 110) plutot qu'affirmee.",
        "<b>Du devine au mesure</b> : seuil de confiance balaye sur le test partage (optimum 0,30), ML evalue en holdout temporel contre son baseline.",
    ]):
        story.append(b)

    # ---------------- Page 3 : preuves ----------------
    story.append(PageBreak())
    story.append(_p("2 &nbsp;·&nbsp; Les preuves en images", "h1"))
    ht = ml_res.get("holdout_temporel_cctv", {})
    story.append(_p("Modele — precision par classe sur le split test officiel", "h2"))
    story.append(_p("mAP50 global 0,872 · Precision 0,845 · Rappel 0,828. Classe la plus difficile : "
                    "<b>table_a_debarrasser</b> (0,735 — peu d'exemples, etat visuel proche des autres classes).", "body"))
    img1 = CHARTS / "yolo_map50.png"
    if img1.exists():
        story.append(Image(str(img1), width=96 * mm, height=48 * mm))
    story.append(_p("Video CCTV reelle — occupation au fil des secondes", "h2"))
    story.append(_p("59 secondes de camera fixe plongeante : les tables occupees apparaissent des les "
                    "premieres secondes et restent stables — exactement ce qu'attend la logique metier "
                    "(sejour &gt; seuil, puis passage a « a debarrasser » apres depart des clients).", "body"))
    img2 = CHARTS / "cctv_timeline.png"
    if img2.exists():
        story.append(Image(str(img2), width=96 * mm, height=48 * mm))
    story.append(_p("Calibration des polygones : avant / apres, meme video, meme modele", "h2"))
    story.append(_p("Avant : detections presentes mais attribuees a aucune table (grille theorique). "
                    "Apres profil calibre sur la camera : <b>110 evenements « occupee »</b> et "
                    "<b>29 « a debarrasser »</b>. C'est le resultat le plus parlant de la semaine.", "body"))
    img3 = CHARTS / "avant_apres_calibration.png"
    if img3.exists():
        story.append(Image(str(img3), width=76 * mm, height=47 * mm))
    story.append(Spacer(1, 3 * mm))
    story.append(_p(f"ML recalibre sur reel — session CCTV, holdout temporel : accuracy "
                    f"<b>{ht.get('accuracy', '—')}</b>, F1 <b>{ht.get('f1', '—')}</b> (persistance seule : "
                    f"{ht.get('baseline_persistance', '—')}). Limite assumee : une seule session contient "
                    "des tables occupees ; l'historique multi-jours reste a collecter.", "body"))

    # ---------------- Page 4 (derniere) : lancement devant l'encadrant ----------------
    story.append(PageBreak())
    story.append(_p("3 &nbsp;·&nbsp; Le jour J — tout lancer devant l'encadrant", "h1"))
    story.append(_p("<b>Cette page est a garder sous les yeux pendant la demonstration.</b> "
                    "Tout se fait depuis le dossier du projet ; l'ordre ci-dessous est celui de la demo.", "body"))
    story.append(_p("Etape 0 — Une seule fois (preparation)", "h2"))
    story.append(_cmd_box("cd D:\\Bureau\\PFA_S9\\smart_resto_360\n"
                            "pip install -r requirements.txt\n"
                            "python -m scripts.make_test_video --n 30   # video dataset de secours (optionnel)"))
    story.append(Spacer(1, 3 * mm))
    story.append(_p("Etape 1 — Lancer l'interface", "h2"))
    story.append(_cmd_box("python -m streamlit run src/dashboard.py --server.port 8501"))
    story.append(_p("Puis ouvrir dans le navigateur : <b>http://localhost:8501</b> "
                    "(si un ancien onglet est ouvert : <b>F5</b> ou fermer/rouvrir l'onglet).", "step"))
    story.append(_p("Etape 2 — Preparer la demo video (30 secondes)", "h2"))
    for i, t in enumerate([
        "Zone gauche « SOURCE DU FLUX » → <b>Fichier MP4 importe</b> → choisir la video CCTV.",
        "Cliquer le bouton <b>« Reglages recommandes pour cette CCTV »</b> (confiance 0,25 — indispensable).",
        "Verifier la ligne « Parametres actuels » : confiance <b>0.25</b> · profil <b>cctv_resto</b> · mode <b>Demo courte</b>.",
        "Cliquer <b>« Lancer l'analyse video »</b> et laisser la barre de progression avancer (Frame X/59).",
    ], 1):
        story.append(_p(f"<b>{i}.</b>&nbsp;&nbsp;{t}", "step"))
    story.append(_p("Etape 3 — Ce qu'il faut montrer", "h2"))
    for b in _bullets([
        "Les <b>boites « client #id »</b> sur les personnes, en direct dans le cadre camera.",
        "Bloc 1 : les tuiles passent de <b>LIBRE</b> (vert) a <b>OCCUPIED</b> (rouge) sur les vraies tables.",
        "Blocs 3/4 en <b>mode session video</b> : occupation en <b>secondes</b>, coherente avec la duree reelle.",
        "Les compteurs finaux : frames analysees, fps d'inference, detections par classe.",
    ]):
        story.append(b)
    story.append(_p("Etape 4 — (Optionnel) le pipeline complet en ligne de commande", "h2"))
    story.append(_cmd_box("python -m src.inference_rtsp --source data/upload_test.mp4 --tables-profile cctv_resto\n"
                            "python -m src.spark_medallion --engine pandas --bronze data/events.jsonl"))
    story.append(_p("Secours si « 0 detection » : (1) confiance trop haute → bouton reglages recommandes ; "
                    "(2) onglet ancien → F5 ; (3) fichier problematique → source « Video de demonstration (dataset) ». "
                    "Commande d'arret de l'interface : <b>Ctrl+C</b> dans le terminal.", "step"))
    story.append(Spacer(1, 2 * mm))
    story.append(HRFlowable(width="45%", thickness=1.2, color=GOLD, hAlign="CENTER"))
    story.append(_p("Smart Resto 360 — le modele voit, le pipeline comprend, l'interface decide.", "small"))

    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return OUT


def main():
    ml_res = {}
    p = PRES / "ml_reel_resultats.json"
    if p.exists():
        ml_res = json.loads(p.read_text(encoding="utf-8"))
    out = build(ml_res)
    print(f"PDF -> {out} ({out.stat().st_size // 1024} Ko)")


if __name__ == "__main__":
    main()
