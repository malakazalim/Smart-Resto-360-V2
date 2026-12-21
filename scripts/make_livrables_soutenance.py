import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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
DATA = ROOT / "data"
CHARTS = PRES / "charts"
OUT_PDF = PRES / "Smart_Resto_360_Rapport_V2.pdf"
OUT_PPTX = PRES / "Smart_Resto_360_soutenance_22-12-2026.pptx"
OUT_MD = PRES / "notes_soutenance_22-12-2026.md"

BG = "#0D131A"
PANEL = "#16202C"
GRID = "#263445"
TXT = "#E6EDF3"
CYAN = "#38BDF8"
GREEN = "#22C55E"
RED = "#EF4444"
AMBER = "#F59E0B"

ROSE_BG = colors.HexColor("#FDF3F6")
ROSE_BAND = colors.HexColor("#F3D3DE")
ROSE_DEEP = colors.HexColor("#C4507C")
ROSE_DARK = colors.HexColor("#7A2E4A")
PLUM = colors.HexColor("#5B2A3A")
GOLD = colors.HexColor("#C9A86A")
ROW_ALT = colors.HexColor("#FBEBF0")
LINE = colors.HexColor("#E5B8C6")
WHITE = colors.white


def load_numbers():
    events = [json.loads(line) for line in (DATA / "soutenance_events.jsonl").open(encoding="utf-8")]
    ml = json.loads((PRES / "ml_reel_resultats.json").read_text(encoding="utf-8"))
    states = Counter(row["table_state"] for row in events)
    tables = sorted({row["table_id"] for row in events})
    detected = Counter()
    for row in events:
        detected["client"] += row.get("client_count") or 0
        detected["serveur"] += row.get("server_count") or 0
    return {
        "events": len(events),
        "states": states,
        "tables": tables,
        "detected": detected,
        "ml": ml,
    }


def timeline_chart(events):
    rows = [json.loads(line) for line in (DATA / "soutenance_events.jsonl").open(encoding="utf-8")]
    seconds = sorted({int(row["video_time_s"]) for row in rows})
    series = [
        sum(1 for row in rows if int(row["video_time_s"]) == sec and row["table_state"] == "table_occupee")
        for sec in seconds
    ]
    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG,
        "text.color": TXT, "axes.edgecolor": GRID, "axes.labelcolor": TXT,
        "xtick.color": TXT, "ytick.color": TXT, "axes.grid": True,
        "grid.color": GRID, "grid.alpha": 0.5, "font.size": 11,
    })
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.fill_between(seconds, series, color=CYAN, alpha=0.25)
    ax.plot(seconds, series, color=CYAN, linewidth=2.2, marker="o", markersize=4,
            label="Tables occupees (T1-T7)")
    ax.set_xlabel("Temps video reel (secondes)")
    ax.set_ylabel("Tables occupees")
    ax.set_ylim(0, max(8, max(series) + 1))
    ax.set_title("Session soutenance webcam24 (7 tables visibles)", color=TXT, fontweight="bold", loc="left")
    ax.legend(frameon=False)
    CHARTS.mkdir(parents=True, exist_ok=True)
    path = CHARTS / "soutenance_timeline.png"
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def pdf_styles():
    return {
        "title": ParagraphStyle("title", fontName="Times-Bold", fontSize=25, leading=29,
                                textColor=ROSE_DARK, alignment=TA_CENTER, spaceAfter=4),
        "sub": ParagraphStyle("sub", fontName="Helvetica", fontSize=10.5, leading=14,
                              textColor=ROSE_DEEP, alignment=TA_CENTER, spaceAfter=8),
        "h1": ParagraphStyle("h1", fontName="Times-Bold", fontSize=14, leading=18,
                             textColor=ROSE_DARK, spaceBefore=10, spaceAfter=5),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=13.6,
                               textColor=PLUM, alignment=TA_LEFT, spaceAfter=4),
        "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.6, leading=13.4,
                                 textColor=PLUM, leftIndent=12, bulletIndent=3, spaceAfter=2),
        "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11.4, textColor=PLUM),
        "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.6, leading=11.4,
                                textColor=PLUM),
        "white": ParagraphStyle("white", fontName="Helvetica-Bold", fontSize=8.8, leading=11.4,
                                textColor=WHITE),
        "kpi": ParagraphStyle("kpi", fontName="Times-Bold", fontSize=17, leading=20,
                              textColor=ROSE_DARK, alignment=TA_CENTER),
        "kpil": ParagraphStyle("kpil", fontName="Helvetica", fontSize=8, leading=10,
                               textColor=ROSE_DEEP, alignment=TA_CENTER),
        "cmd": ParagraphStyle("cmd", fontName="Courier", fontSize=8.4, leading=11.5, textColor=PLUM),
    }


def header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(ROSE_BG)
    canvas.rect(0, 0, width, height, fill=1, stroke=0)
    canvas.setFillColor(ROSE_BAND)
    canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=1, stroke=0)
    canvas.setFillColor(GOLD)
    canvas.rect(0, height - 16.2 * mm, width, 1.2 * mm, fill=1, stroke=0)
    canvas.setFillColor(ROSE_DARK)
    canvas.setFont("Times-Bold", 9.5)
    canvas.drawString(15 * mm, height - 10 * mm, "SMART RESTO 360 — V2")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(width - 15 * mm, height - 10 * mm, "PFA 2026/2027 · 22/12/2026")
    canvas.setStrokeColor(LINE)
    canvas.line(15 * mm, 14 * mm, width - 15 * mm, 14 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(15 * mm, 10 * mm, "Malak AZALIM & Mouad RAJI · Encadrant : Nadir YOUNESS")
    canvas.drawRightString(width - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def make_pdf(n):
    s = pdf_styles()
    ml = n["ml"]
    hold = ml["holdout_temporel_cctv"]
    group = ml["groupkfold_session_table"]

    def p(text, style="body"):
        return Paragraph(text, s[style])

    def table(data, widths, header=True):
        t = Table([[p(cell, "white" if header and i == 0 else "cell") for cell in row]
                   for i, row in enumerate(data)], colWidths=widths, hAlign="LEFT")
        style = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, LINE),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), ROSE_DEEP)]
            style += [("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, ROW_ALT])]
        t.setStyle(TableStyle(style))
        return t

    kpis = [[p("87,2 %", "kpi"), p("7", "kpi"), p(str(n["events"]), "kpi"), p("10/10", "kpi")],
            [p("mAP50 YOLO test", "kpil"), p("tables T1-T7 visibles", "kpil"),
             p("events Bronze soutenance", "kpil"), p("tests pipeline OK", "kpil")]]
    kt = Table(kpis, colWidths=[42 * mm] * 4, hAlign="CENTER")
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ROSE_BAND),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
    ]))

    story = [
        p("Smart Resto 360 — Rapport V2", "title"),
        p("Pilotage de salle en temps réel · PFA 2026/2027 · EMSI 5e année Ingénierie", "sub"),
        p("Malak AZALIM &amp; Mouad RAJI · Encadrant : Nadir YOUNESS · Remise : 22/12/2026", "sub"),
        kt,
        Spacer(1, 8),
        HRFlowable(width="100%", thickness=0.7, color=LINE),
        p("1. Problème métier et évolution", "h1"),
        p("La V1 se limitait à de la détection sur MP4 pré-enregistré, sans temps ni suivi. La V2 cible un pipeline Big Data temps réel "
          "de bout en bout : flux CCTV continu, suivi des personnes, historisation NoSQL et décisions métier. "
          "Valeur ROI : alerte « rotation critique », alerte « table oubliée », plan de salle temps réel et aide au staffing."),
        p("2. Architecture livrée", "h1"),
        p("Source CCTV / MP4 / URL / RTSP / webcam → YOLO11n + ByteTrack (ID unique, durée) → événements TableEvent en JSONL Bronze "
          "→ Kafka → PySpark Medallion Bronze/Silver/Gold → MongoDB → alertes + ML → dashboard Streamlit."),
        p("3. Piliers du cahier des charges", "h1"),
        table([
            ["Pilier", "Statut", "Preuve"],
            ["Entrée flux continu", "OK", "src/inference_rtsp.py (fichier / URL / RTSP / webcam)"],
            ["Tracking + logique table", "OK", "ByteTrack, zones T1-T7, machine d'états"],
            ["Ingestion + stockage", "Code OK", "Kafka KRaft, Mongo, docker-compose.yml (E2E Docker à refaire)"],
            ["Medallion PySpark", "OK", "src/spark_medallion.py (Bronze → Silver → Gold)"],
            ["Alertes métier", "OK", "rotation critique, table inactive (&gt; 20 min)"],
            ["ML prédictif", "OK (réel)", "RandomForest, 565 échantillons, nowcasting par table"],
            ["Dashboard", "OK", "plan de salle, KPIs, alertes, test flux vidéo"],
        ], [38 * mm, 22 * mm, 105 * mm]),
        PageBreak(),
        p("4. Résultats mesurés", "h1"),
        p("4.1 Modèle YOLO11n v2 — split test (1 070 images, 8 456 instances) : précision 0,845 · rappel 0,828 · "
          "mAP50 0,872 · mAP50-95 0,534. mAP50 par classe : client 0,911 · serveur 0,899 · table_vide 0,904 · "
          "table_occupee 0,911 · table_a_debarrasser 0,735 (classe minoritaire : 242 instances)."),
        p("4.2 Test vidéo réelle demandé par l'encadrant — scénario webcam24 du 17/12 : modèle fine-tuné "
          "data/yolo_tables_finetuned.pt, profil de zones webcam24 (7 tables calibrées sur 1920x1080), confiance 0,15, "
          "source YOLO direct avec repli logique clients. Résultat : 60 frames lues, 12 analysées, "
          f"{n['detected']['client']} détections client, {n['states']['table_occupee']} événements table_occupee, "
          f"{n['states']['table_vide']} table_vide, {n['events']} événements Bronze, tables {', '.join('T' + str(t) for t in n['tables'])} toutes présentes."),
        p("4.3 Autre preuve terrain — CCTV plongeante réelle (59 s) : 105 clients détectés ; avant calibration des polygones 0 table occupée, "
          "après profil cctv_resto 110 événements occupés + 29 à débarrasser (T1/T2/T4)."),
        p("4.4 ML recalibré sur données réelles : 565 échantillons / 3 sessions. Holdout temporel CCTV : accuracy "
          f"{hold['accuracy']} · F1 {hold['f1']} (persistance {hold['baseline_persistance']}). "
          f"GroupKFold (session, table) : accuracy {group['accuracy']} · F1 {group['f1']}."),
        p("5. Test à présenter à l'encadrant", "h1"),
        p("1. Lancer le dashboard. 2. Ouvrir « Test flux vidéo réel ». 3. Cliquer « Réglages SOUTENANCE ». "
          "4. Importer data/webcam24_soutenance.mp4 puis Lancer l'analyse. 5. Montrer les 7 cadres de tables, les boîtes clients "
          "avec ID ByteTrack, les états cohérents, puis télécharger la vidéo annotée et events.jsonl. "
          "6. Refaire avec data/image.png ; tester l'URL live si le réseau répond, sinon rester sur la vidéo locale."),
        p("6. Commandes", "h1"),
        p("cd D:\\Bureau\\PFA_S9\\smart_resto_360", "cmd"),
        p("python -m streamlit run src/dashboard.py --server.port 8501", "cmd"),
        p("python -m pytest -q", "cmd"),
        p("7. Limites assumées", "h1"),
        p("YOLO direct ne sort pas encore 7 détections table_* sur chaque frame : les zones calibrées et la logique clients "
          "prennent le relais. Le personnel en zone sombre est peu détecté comme serveur. "
          "L'E2E Docker Kafka/MongoDB reste bloquée par un problème WSL I/O (mode dégradé JSON et mongomock fonctionnel). "
          "Le ML mesure la persistance d'occupation (nowcasting), pas encore une prévision J+1 faute d'historique multi-jours."),
    ]
    doc = SimpleDocTemplate(str(OUT_PDF), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=22 * mm, bottomMargin=20 * mm,
                            title="Smart Resto 360 - Rapport V2", author="Malak AZALIM & Mouad RAJI")
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    return OUT_PDF


def rgb(hexv):
    from pptx.dml.color import RGBColor

    h = hexv.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def make_slides(n, img_yolo, img_timeline):
    from pptx import Presentation
    from pptx.util import Inches, Pt

    ml = n["ml"]
    hold = ml["holdout_temporel_cctv"]
    group = ml["groupkfold_session_table"]
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    def slide(title, kicker=None):
        s = prs.slides.add_slide(blank)
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(BG)
        tb = s.shapes.add_textbox(Inches(0.55), Inches(0.32), Inches(12.2), Inches(0.95))
        tf = tb.text_frame
        tf.word_wrap = True
        para = tf.paragraphs[0]
        para.text = title
        para.font.size = Pt(28)
        para.font.bold = True
        para.font.color.rgb = rgb(TXT)
        if kicker:
            p2 = tf.add_paragraph()
            p2.text = kicker
            p2.font.size = Pt(14)
            p2.font.color.rgb = rgb(CYAN)
        return s

    def bullets(s, items, x=0.7, y=1.65, w=11.8, size=17):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(5.4))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            text, bold = item if isinstance(item, tuple) else (item, False)
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = text
            para.font.size = Pt(size)
            para.font.bold = bold
            para.font.color.rgb = rgb(TXT)
            para.space_after = Pt(11)
        return tb

    def notes(s, text):
        s.notes_slide.placeholders[1].text_frame.text = text

    s = slide("SMART RESTO 360", "V2 · Système temps réel de pilotage de salle")
    bullets(s, [
        ("Problème : optimiser rotation des tables, attente client et staffing", True),
        ("V1 = détection sur MP4, sans temps ni suivi", False),
        ("V2 = CCTV → YOLO + tracking → Kafka → Medallion → alertes + ML → dashboard", False),
        ("", False),
        ("PFA 2026/2027 · EMSI 5e année Ingénierie", True),
        ("Malak AZALIM & Mouad RAJI · Encadrant : Nadir YOUNESS", False),
    ], y=2.0, size=19)
    notes(s, "Bonjour. On présente la V2 : on est passé d'une détection sur vidéo statique à un pipeline temps réel complet. "
             "Trois valeur métier : rotation critique, table oubliée, plan de salle.")

    s = slide("Architecture du pipeline", "5 étapes, du flux vidéo à la décision")
    bullets(s, [
        ("1. Source : CCTV / MP4 / URL / RTSP / webcam", True),
        ("2. YOLO11n + ByteTrack : ID unique, durée de présence", True),
        ("3. Événements TableEvent en JSONL Bronze", True),
        ("4. Kafka → PySpark Medallion Bronze/Silver/Gold → MongoDB", True),
        ("5. Alertes métier + ML → dashboard Streamlit", True),
        ("", False),
        ("Limite assumée : E2E Docker Kafka/Mongo non validée (WSL I/O) ; mode dégradé JSON opérationnel.", False),
    ], y=1.9, size=18)
    notes(s, "Le même code traite fichier, URL et RTSP via cv2.VideoCapture. En production la caméra IP remplace le MP4 "
             "sans changer le pipeline. Bronze = brut, Silver = filtré, Gold = agrégé métier.")

    s = slide("Détection : YOLO11n v2 + spécialisation caméra", "mAP50 test = 0,872 · precision 0,845 · rappel 0,828")
    bullets(s, [
        ("Dataset v2 : 5 classes, 1 070 images de test", True),
        ("Fine-tuning sur la caméra de soutenance : modèle livré", True),
        ("data/yolo_tables_finetuned.pt (1er run, 640 px)", False),
        ("Zones calibrées webcam24 : T1 à T7, référence 1920x1080", True),
        ("YOLO direct quand disponible + repli logique clients dans les zones", False),
        ("Classe difficile : table_a_debarrasser (0,735, 242 instances)", False),
    ], w=5.45, size=16)
    s.shapes.add_picture(str(img_yolo), Inches(6.35), Inches(1.75), width=Inches(6.6))
    notes(s, "Le fine-tuning est une spécialisation sur la vue de la caméra, pas un nouveau modèle général. "
             "Les zones garantissent que les 7 tables restent visibles même si YOLO ne sort pas 7 détections table_* : "
             "c'est plus fiable que de compter uniquement sur les détections.")

    s = slide("Test flux réel demandé par l'encadrant", "Session webcam24 · 7 tables visibles · confiance 0,15")
    bullets(s, [
        ("60 frames lues, 12 analysées (~33 s CPU)", True),
        (f"{n['detected']['client']} détections client · {n['states']['table_occupee']} table_occupee", False),
        (f"{n['events']} événements Bronze · tables T1 à T7 présentes", False),
        ("Vidéo annotée + events.jsonl téléchargeables depuis l'interface", True),
        ("Plan B : vidéo locale si le live ne charge pas", False),
    ], w=5.45, size=16)
    s.shapes.add_picture(str(img_timeline), Inches(6.35), Inches(1.75), width=Inches(6.6))
    notes(s, "Montrer la timeline en secondes, cohérente avec la durée de la vidéo. "
             "Les 7 cadres de tables sont toujours affichés ; les états viennent des détections table_* et, à défaut, "
             "des clients dans les zones. Si le flux live échoue (DNS/YouTube), importer la vidéo locale de secours.")

    s = slide("Dashboard, alertes et ML réel", "De la détection à la décision métier")
    bullets(s, [
        ("Plan de salle temps réel : LIBRE / OCCUPIED / AWAITING CLEAR", True),
        ("Alertes : rotation critique, table inactive > 20 min sans serveur", True),
        ("Wait Times et Activity en secondes pendant une session vidéo", True),
        ("Gold historique affiché en heures quand aucune session n'est active", False),
        (f"ML : {ml['n_echantillons']} échantillons réels · accuracy {hold['accuracy']} · F1 {hold['f1']}", True),
        (f"GroupKFold : accuracy {group['accuracy']} · F1 {group['f1']} (volume limité)", False),
    ], y=1.85, size=17)
    notes(s, "Insister sur la cohérence des unités : pendant une vidéo de 60 s, les graphiques sont en secondes. "
             "Le ML bat la persistance sur la session CCTV en holdout temporel, pas en validation groupée : "
             "c'est une limite de volume de données, pas de code.")

    s = slide("Bilan et démonstration live", "Ce que vous allez voir maintenant")
    bullets(s, [
        ("Livré : pipeline complet, 10/10 tests, dashboard opérationnel", True),
        ("YOLO test mAP50 0,872 · 7 tables · 84 événements réels", False),
        ("Limites : E2E Docker, ML nowcasting, serveur en zone sombre", False),
        ("", False),
        ("1. python -m streamlit run src/dashboard.py", True),
        ("2. « Test flux vidéo réel » → « Réglages SOUTENANCE » → vidéo locale", False),
        ("3. Montrer detections, états, alertes, vidéo annotée", False),
        ("Merci — questions ?", True),
    ], y=1.8, size=17)
    notes(s, "Démo : lancer le dashboard, cliquer Réglages SOUTENANCE, importer data/webcam24_soutenance.mp4, "
             "lancer l'analyse, montrer les boîtes avec ID et les tuiles qui changent d'état, puis télécharger les events. "
             "Ne pas modifier le modèle pendant la soutenance.")

    prs.save(str(OUT_PPTX))
    return OUT_PPTX


def make_notes(n):
    hold = n["ml"]["holdout_temporel_cctv"]
    text = f"""# Notes de soutenance — 22/12/2026

## Scénario (8 min)
1. Ouvrir http://127.0.0.1:8501.
2. « Test flux vidéo réel » → « Reglages SOUTENANCE (modele fine-tune · YOLO direct · confiance 0,15) ».
3. Importer `data/webcam24_soutenance.mp4` → Lancer l'analyse (~33 s CPU).
4. Montrer : 7 cadres T1-T7, boîtes client + ID ByteTrack, états, alertes, timeline en secondes.
5. Télécharger vidéo annotée + events.jsonl.
6. Refaire avec `data/image.png`. URL live si réseau OK, sinon vidéo locale.
7. `python -m pytest -q` → 10 passed.

## Explication 1 minute (à retenir)
« Nous avons spécialisé YOLO11n sur la caméra de soutenance : c'est le fine-tuning. Les 7 tables sont calibrées par des zones, donc même si le modèle ne détecte pas les 7 tables seules, l'état est complété par les clients présents dans chaque zone. Le seuil est baissé à 0,15 pour cette vue. On passe du flux vidéo aux événements Bronze, puis au Medallion et au dashboard avec alertes. »

## Chiffres à citer
- YOLO test : mAP50 0,872 · P 0,845 · R 0,828 · mAP50-95 0,534 (1 070 images).
- Soutenance : 60 frames lues / 12 analysées · {n['detected']['client']} clients · {n['states']['table_occupee']} table_occupee · {n['events']} events · T1-T7.
- CCTV réelle : 105 clients · 110 occupés + 29 à débarrasser après calibration.
- ML : {n['ml']['n_echantillons']} échantillons · accuracy {hold['accuracy']} · F1 {hold['f1']}.
- Tests : 10/10.

## Limites à dire honnêtement
- YOLO direct ne donne pas toujours 7/7 détections table_* : zones + logique clients prennent le relais.
- Serveur peu détecté en zone sombre.
- E2E Docker Kafka/MongoDB bloquée par WSL I/O ; mode dégradé JSON fonctionnel.
- ML = nowcasting, pas prévision J+1 (historique multi-jours manquant).

## Plan B
- Live : https://webcamera24.com/camera/japan/marunuma-kogen-restaurant-plateau/
- Si DNS/YouTube échoue : `data/webcam24_soutenance.mp4`.
- Ne pas utiliser `yolo5cls_soutenance2` (régression table_occupee).
"""
    OUT_MD.write_text(text, encoding="utf-8")
    return OUT_MD


def main():
    n = load_numbers()
    img_timeline = timeline_chart(n)
    img_yolo = CHARTS / "yolo_map50.png"
    pdf = make_pdf(n)
    pptx = make_slides(n, img_yolo, img_timeline)
    md = make_notes(n)
    print("PDF  ->", pdf)
    print("PPTX ->", pptx)
    print("MD   ->", md)
    print("CHART->", img_timeline)


if __name__ == "__main__":
    main()
