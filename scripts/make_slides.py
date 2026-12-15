"""Genere la mini-presentation de demo (15/12/2026) + graphiques avec chiffres reels.

Sorties:
    presentation/Smart_Resto_360_demo_15-12-2026.pptx
    presentation/charts/*.png
    presentation/recap_chiffres.md

Usage:
    python -m scripts.make_slides
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PRES = ROOT / "presentation"
CHARTS = PRES / "charts"

BG = "#0D131A"
PANEL = "#16202C"
GRID = "#263445"
TXT = "#E6EDF3"
SUB = "#9FB3C8"
CYAN = "#38BDF8"
GREEN = "#22C55E"
RED = "#EF4444"
AMBER = "#F59E0B"

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG,
    "text.color": TXT, "axes.edgecolor": GRID, "axes.labelcolor": SUB,
    "xtick.color": SUB, "ytick.color": SUB, "axes.grid": True,
    "grid.color": GRID, "grid.alpha": 0.5, "font.size": 11,
})


def _save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    path = CHARTS / name
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def chart_yolo():
    classes = ["client", "serveur", "table_vide", "table_occupee", "table_a_debarrasser"]
    map50 = [0.911, 0.899, 0.904, 0.911, 0.735]
    colors = [CYAN, "#C084FC", GREEN, RED, AMBER]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    bars = ax.barh(classes[::-1], map50[::-1], color=colors[::-1], height=0.62)
    ax.axvline(0.872, color=TXT, linestyle="--", linewidth=1.2, label="Global mAP50 = 0,872")
    for b, v in zip(bars, map50[::-1]):
        ax.text(v + 0.015, b.get_y() + b.get_height() / 2, f"{v:.3f}", va="center", color=TXT, fontweight="bold")
    ax.set_xlim(0, 1.08)
    ax.set_xlabel("mAP50 (split test: 1 070 images, 8 456 instances)")
    ax.set_title("YOLO11n v2 — mAP50 par classe", color=TXT, fontweight="bold", loc="left")
    ax.legend(frameon=False, loc="lower right")
    return _save(fig, "yolo_map50.png")


def chart_cctv_timeline():
    rows = [json.loads(l) for l in open(DATA / "cctv_events.jsonl", encoding="utf-8")]
    df = pd.DataFrame(rows)
    tl = df.groupby("video_time_s").agg(
        occ=("table_state", lambda s: int((s == "table_occupee").sum())),
        persons=("person_count", "sum"),
    ).reset_index()
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.fill_between(tl["video_time_s"], tl["occ"], color=CYAN, alpha=0.25)
    ax.plot(tl["video_time_s"], tl["occ"], color=CYAN, linewidth=2.2, marker="o", markersize=3,
            label="Tables occupees")
    ax.set_xlabel("Temps video reel (secondes)")
    ax.set_ylabel("Tables occupees")
    ax.set_ylim(0, max(3, tl["occ"].max() + 1))
    ax.set_title("Session CCTV reelle (59 s) — occupation au fil de la video", color=TXT, fontweight="bold", loc="left")
    ax.legend(frameon=False)
    return _save(fig, "cctv_timeline.png")


def chart_avant_apres():
    fig, ax = plt.subplots(figsize=(5.4, 3.4))
    cats = ["Avant\ncalibration", "Apres\ncalibration"]
    occ = [0, 110]
    deb = [0, 29]
    ax.bar(cats, occ, color=RED, width=0.55, label="Evenements table_occupee")
    ax.bar(cats, deb, bottom=occ, color=AMBER, width=0.55, label="Evenements table_a_debarrasser")
    for i, (o, d) in enumerate(zip(occ, deb)):
        ax.text(i, o + d + 3, f"{o} occupees" + (f" + {d} a debarrasser" if d else ""), ha="center", color=TXT, fontweight="bold")
    ax.set_ylim(0, 165)
    ax.set_ylabel("Evenements produits (60 frames)")
    ax.set_title("Impact de la calibration des polygones (meme video)", color=TXT, fontweight="bold", loc="left")
    ax.legend(frameon=False, fontsize=9)
    return _save(fig, "avant_apres_calibration.png")


def _rgb(hexv):
    from pptx.dml.color import RGBColor

    h = hexv.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def make_pptx(ml_res, img_yolo, img_timeline, img_avant):
    from pptx import Presentation
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    def slide(title, kicker=None):
        s = prs.slides.add_slide(blank)
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = _rgb(BG)
        tb = s.shapes.add_textbox(Inches(0.55), Inches(0.35), Inches(12.2), Inches(0.9))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(30)
        p.font.bold = True
        p.font.color.rgb = _rgb(TXT)
        if kicker:
            p2 = tf.add_paragraph()
            p2.text = kicker
            p2.font.size = Pt(15)
            p2.font.color.rgb = _rgb(CYAN)
        return s

    def bullets(s, items, x=0.7, y=1.7, w=6.2, size=17):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(5.2))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, (txt, bold) in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = txt
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = _rgb(TXT)
            p.space_after = Pt(12)
            p.level = 0
        return tb

    def notes(s, text):
        s.notes_slide.placeholders[1].text_frame.text = text

    # 1 - Titre
    s = slide("SMART RESTO 360", "Pilotage de salle en temps reel — demo flux video reel")
    bullets(s, [
        ("PFA 2026/2027 — EMSI, 5e annee Ingenierie", True),
        ("Malak AZALIM & Mouad RAJI", False),
        ("Encadrant : Nadir YOUNESS", False),
        ("", False),
        ("De la camera CCTV au plan de salle intelligent :", True),
        ("YOLO + ByteTrack → Kafka → PySpark Medallion → alertes + ML → dashboard", False),
    ], y=2.1, w=11.5, size=20)
    notes(s, "Bonjour, aujourd'hui on presente l'avancement reel: le modele tourne sur une vraie video CCTV et alimente le dashboard en direct.")

    # 2 - Architecture
    s = slide("Architecture du pipeline", "5 etapes, du flux video a la decision")
    bullets(s, [
        ("1. Source : CCTV / MP4 / URL / RTSP / webcam", True),
        ("2. Detection YOLO11n v2 + suivi ByteTrack (ID unique, duree)", True),
        ("3. Evenements Bronze JSONL (contrat TableEvent)", True),
        ("4. Kafka → PySpark Medallion Bronze/Silver/Gold → MongoDB", True),
        ("5. Alertes metier + ML predictif → Dashboard temps reel", True),
        ("", False),
        ("Point de vigilance assume : l'E2E Docker Kafka/Mongo est en cours de validation (mode degrade JSON operationnel).", False),
    ], y=1.9, w=11.8, size=19)
    notes(s, "Insister: le meme code traite fichier, URL et RTSP (cv2.VideoCapture). En production, la camera remplace le fichier sans changer le pipeline.")

    # 3 - YOLO
    s = slide("Modele YOLO11n v2 — resultats test", "mAP50 = 0,872 · Precision 0,845 · Rappel 0,828")
    bullets(s, [
        ("Entrainement : dataset v2, 5 classes, 100 epochs", True),
        ("Test : 1 070 images, 8 456 instances", False),
        ("mAP50-95 global : 0,534", False),
        ("", False),
        ("Classe la plus difficile : table_a_debarrasser (0,735)", True),
        ("(peu d'exemples : 242 instances test, etat visuel proche des autres)", False),
    ], w=5.4)
    s.shapes.add_picture(str(img_yolo), Inches(6.3), Inches(1.8), width=Inches(6.6))
    notes(s, "Si le prof demande pourquoi a_debarrasser est faible: peu d'exemples et confusion visuelle avec occupee/vide.")

    # 4 - CCTV reel
    s = slide("Test sur video CCTV reelle (59 s)", "Avant calibration : 0 table detectee occupee → Apres : 110")
    bullets(s, [
        ("Camera fixe plongeante, clients attables, personnel au bar", True),
        ("105 detections client sur 60 frames analysees", False),
        ("Inference CPU : ~5,6 fps (~179 ms/frame a 1 fps d'echantillonnage)", False),
        ("Cause du 0 initial : polygones de tables non calibres sur cette camera", True),
        ("Correction : profil cctv_resto + attribution par recouvrement", False),
    ], w=5.4)
    s.shapes.add_picture(str(img_timeline), Inches(6.3), Inches(1.7), width=Inches(6.6))
    s.shapes.add_picture(str(img_avant), Inches(8.6), Inches(4.55), width=Inches(4.2))
    notes(s, "Moment cle de la demo: montrer la timeline d'occupation en secondes (pas en heures) coherente avec la duree de la video.")

    # 5 - Interface
    s = slide("Interface temps reel (design de l'encadrant)", "Camera a gauche · Operations Analytics a droite")
    bullets(s, [
        ("Cadre CAM 4 avec horodatage + detections en direct", True),
        ("Bloc 1 Table Status : LIBRE / OCCUPIED / AWAITING CLEAR", True),
        ("Bloc 2 Alertes : rotation critique, service oublie", True),
        ("Bloc 3 Wait Times : charge au fil de la session video", True),
        ("Bloc 4 Activity : turnover + temps d'occupation par table", True),
        ("Deux modes coherents : session video (secondes) / Gold historique (heures)", False),
    ], w=11.8, size=18)
    notes(s, "Le design suit la maquette fournie (dark mode #0D131A, couleurs semantiques). Les valeurs affichees viennent du Gold et des detections reelles.")

    # 6 - ML reel
    ht = ml_res.get("holdout_temporel_cctv", {})
    gk = ml_res.get("groupkfold_session_table", {})
    s = slide("ML recalib re sur evenements reels", "565 echantillons · 3 sessions video reelles")
    bullets(s, [
        (f"Session CCTV (holdout temporel) : accuracy {ht.get('accuracy', '—')} · F1 {ht.get('f1', '—')} "
         f"(persistance seule : {ht.get('baseline_persistance', '—')})", True),
        (f"Validation croisee par groupes : accuracy {gk.get('accuracy', '—')} · F1 {gk.get('f1', '—')}", False),
        ("Modele : RandomForest sur occupation par table (nowcasting)", True),
        ("Limites assumees : une seule session avec tables occupees, pas encore d'historique multi-jours", False),
        ("Etape suivante : collecter plusieurs jours d'evenements pour le ML horaire J+1", False),
    ], w=11.8, size=18)
    notes(s, "Ne pas survendre: le modele bat la persistance sur la session CCTV en holdout temporel, pas en validation groupee. C'est une limite de volume, pas de code.")

    # 7 - Suite + demo
    s = slide("Suite et demonstration live", "Ce que vous allez voir maintenant")
    bullets(s, [
        ("1. Lancer : python -m streamlit run src/dashboard.py", True),
        ("2. Importer la video CCTV → profil cctv_resto → mode demo", True),
        ("3. Lancer l'analyse : detections + tables occupees en direct", True),
        ("", False),
        ("Reste a finaliser : E2E Docker Kafka/Mongo · historique ML multi-jours · rapport + slides", False),
        ("Merci — questions ?", True),
    ], y=1.9, w=11.8, size=19)
    notes(s, "Terminer par la demo: importer la video, cliquer reglages recommandes CCTV, lancer, montrer les detections et les tuiles qui passent en rouge.")

    out = PRES / "Smart_Resto_360_demo_15-12-2026.pptx"
    prs.save(str(out))
    return out


def recap_md(ml_res):
    ht = ml_res.get("holdout_temporel_cctv", {})
    gk = ml_res.get("groupkfold_session_table", {})
    txt = f"""# Smart Resto 360 — Recap chiffres pour la presentation (15/12/2026)

## Modele YOLO11n v2 (test)
- Global: Precision 0,845 · Rappel 0,828 · mAP50 0,872 · mAP50-95 0,534 (1 070 images, 8 456 instances)
- Par classe (mAP50): client 0,911 · serveur 0,899 · table_vide 0,904 · table_occupee 0,911 · table_a_debarrasser 0,735

## Test video CCTV reelle (59 s, 848x480, camera fixe plongeante)
- Detections clients: 105 (60 frames echantillonnees a 1 fps)
- Avant calibration des polygones: 0 evenement "table occupee" (detections non attribuees)
- Apres profil cctv_resto: 110 evenements occupes + 29 a_debarrasser (tables 1/2/4)
- Inference CPU: ~5,6 fps (~179 ms/frame)
- Fichiers: data/cctv_annotee.mp4 · data/cctv_events.jsonl

## ML recalib re sur evenements reels
- Source: {ml_res.get('n_echantillons')} echantillons de 3 sessions video reelles (CCTV 59 s, restaurant distant, gros plan cafe)
- Holdout temporel session CCTV: accuracy {ht.get('accuracy')} · F1 {ht.get('f1')} (baseline persistance {ht.get('baseline_persistance')})
- Validation croisee groupes (session,table): accuracy {gk.get('accuracy')} · F1 {gk.get('f1')}
- Limites: 1 seule session avec tables occupees ; pas encore d'historique multi-jours pour prediction J+1
- Resultats complets: presentation/ml_reel_resultats.json

## Commandes de demo
```
cd D:\\Bureau\\PFA_S9\\smart_resto_360
python -m streamlit run src/dashboard.py --server.port 8501
```
Interface: source "Fichier MP4 importe" → video CCTV → bouton "Reglages recommandes CCTV" → Lancer l'analyse video.

## Reste a finaliser (a dire honnetement)
- E2E reel Kafka + MongoDB (Docker WSL en reparation ; mode degrade JSON/Mongo-mock fonctionnel)
- Historique multi-jours pour ML horaire J+1 (src/ml_predict.py entraine aujourd'hui sur Gold mock)
- Rapport PFA + slides finales (cette mini-presentation sert de base)
"""
    path = PRES / "recap_chiffres.md"
    path.write_text(txt, encoding="utf-8")
    return path


def main():
    PRES.mkdir(parents=True, exist_ok=True)
    ml_res = {}
    p = PRES / "ml_reel_resultats.json"
    if p.exists():
        ml_res = json.loads(p.read_text(encoding="utf-8"))
    img_yolo = chart_yolo()
    img_timeline = chart_cctv_timeline()
    img_avant = chart_avant_apres()
    pptx_path = make_pptx(ml_res, img_yolo, img_timeline, img_avant)
    recap = recap_md(ml_res)
    print(f"Slides -> {pptx_path}")
    print(f"Recap -> {recap}")
    print(f"Charts -> {CHARTS}")


if __name__ == "__main__":
    main()
