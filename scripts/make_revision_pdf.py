from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".pkgs"))

from fpdf import FPDF

OUT = ROOT / "Smart_Resto_360_V2_Revision_Finale.pdf"

# palette girly calme
BG = (255, 247, 251)
ROSE = (232, 180, 200)
ROSE_DARK = (176, 98, 128)
LILAC = (222, 210, 242)
MINT = (210, 236, 226)
PEACH = (255, 235, 242)
TEXT = (55, 48, 60)
MUTED = (110, 96, 115)
WHITE = (255, 255, 255)


def sanitize(text):
    repl = {
        "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
        "\u00e9": "e", "\u00e8": "e", "\u00ea": "e", "\u00eb": "e",
        "\u00e0": "a", "\u00e2": "a", "\u00f4": "o", "\u00f9": "u",
        "\u00fb": "u", "\u00ee": "i", "\u00ef": "i", "\u00e7": "c",
        "\u00c9": "E", "\u00c8": "E", "\u00c0": "A", "\u00c7": "C",
        "\u00b0": "deg", "\u2192": "->", "\u2022": "-", "\u00ab": '"',
        "\u00bb": '"', "\u00a0": " ", "\u2013": "-", "\u2014": "-",
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


class PDF(FPDF):
    def header(self):
        self.set_fill_color(*BG)
        self.rect(0, 0, 210, 297, "F")
        self.set_fill_color(*ROSE)
        self.rect(0, 0, 210, 18, "F")
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*WHITE)
        self.set_xy(10, 5)
        self.cell(95, 8, sanitize("Smart Resto 360 V2 - Fiche revision finale"), align="L")
        self.set_font("Helvetica", "", 9)
        self.cell(93, 8, sanitize("Malak AZALIM & Mouad RAJI"), align="R")
        self.ln(18)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 10, sanitize(f"Page {self.page_no()}/{{nb}} - Preparation soutenance PFA"), align="C")


pdf = PDF()
pdf.alias_nb_pages()
pdf.set_auto_page_break(auto=True, margin=18)
pdf.set_margins(12, 20, 12)
pdf.add_page()


def title(text):
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*ROSE_DARK)
    pdf.multi_cell(0, 10, sanitize(text), align="C")
    pdf.ln(1)


def subtitle(text):
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(0, 5, sanitize(text), align="C")
    pdf.ln(4)


def section(text, color=ROSE):
    pdf.ln(1)
    x, y = pdf.get_x(), pdf.get_y()
    if y > 265:
        pdf.add_page()
        x, y = pdf.get_x(), pdf.get_y()
    pdf.set_fill_color(*color)
    pdf.rect(x, y, 186, 8, "F")
    pdf.set_xy(x + 2, y + 1.5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(60, 40, 55)
    pdf.cell(0, 5, sanitize(text))
    pdf.ln(10)


def box(text, fill=LILAC):
    pdf.set_fill_color(*fill)
    pdf.set_text_color(*TEXT)
    pdf.set_font("Helvetica", "", 9.3)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 5.3, sanitize(text), border=0, fill=True)
    pdf.ln(2)


def bullet(items):
    pdf.set_font("Helvetica", "", 9.3)
    pdf.set_text_color(*TEXT)
    for it in items:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5.3, sanitize("- " + it))
    pdf.ln(1)


def table(headers, rows, col_widths):
    # header
    if pdf.get_y() > 250:
        pdf.add_page()
    pdf.set_font("Helvetica", "B", 8.3)
    pdf.set_fill_color(*ROSE)
    pdf.set_text_color(60, 40, 55)
    for i, h in enumerate(headers):
        pdf.cell(col_widths[i], 7, sanitize(h), border=0, fill=True, align="C")
    pdf.ln()
    pdf.set_font("Helvetica", "", 8.1)
    for r_idx, row in enumerate(rows):
        fill = (252, 242, 246) if r_idx % 2 == 0 else WHITE
        y = pdf.get_y()
        x = pdf.l_margin
        max_h = 6
        for i, cell in enumerate(row):
            lines = pdf.multi_cell(col_widths[i] - 2, 4.8, sanitize(str(cell)), dry_run=True, output="LINES")
            max_h = max(max_h, len(lines) * 4.8 + 2)
        if y + max_h > 280:
            pdf.add_page()
            # repeat header on new page
            pdf.set_font("Helvetica", "B", 8.3)
            pdf.set_fill_color(*ROSE)
            pdf.set_text_color(60, 40, 55)
            for i, h in enumerate(headers):
                pdf.cell(col_widths[i], 7, sanitize(h), border=0, fill=True, align="C")
            pdf.ln()
            pdf.set_font("Helvetica", "", 8.1)
            y = pdf.get_y()
            x = pdf.l_margin
        for i, cell in enumerate(row):
            cx = x + sum(col_widths[:i])
            pdf.set_xy(cx, y)
            pdf.set_fill_color(*fill)
            pdf.rect(cx, y, col_widths[i], max_h, "F")
            pdf.set_xy(cx + 1, y + 1)
            pdf.set_text_color(*TEXT)
            pdf.multi_cell(col_widths[i] - 2, 4.8, sanitize(str(cell)), border=0)
        pdf.set_y(y + max_h)
    pdf.ln(2)


# ---------------- CONTENT ----------------
title("Smart Resto 360 - Version 2")
subtitle(
    "Fiche de revision finale - du debut du projet jusqu'a maintenant\n"
    "PFA 2026/2027 | EMSI 5eme annee Ingenierie\n"
    "Encadrant: Nadir YOUNESS | Equipe: Malak AZALIM & Mouad RAJI"
)

section("1. Resume du projet (depuis le debut)", MINT)
box(
    "Smart Resto 360 est un systeme intelligent pour la gestion de salle de restaurant. "
    "V1 (prototype) : detection sur videos MP4 preenregistrees, sans flux continu ni tracking temporel. "
    "V2 (cible actuelle) : pipeline Big Data temps reel de bout en bout - CCTV/RTSP, YOLO + tracking, "
    "Kafka, PySpark Medallion, MongoDB, alertes metier, ML predictif et dashboard.",
    WHITE
)
bullet([
    "Probleme metier : optimiser rotation des tables, service, attente client et staffing.",
    "Classes cibles : client, serveur, table_vide, table_occupee, table_a_debarrasser.",
    "Valeur ROI : alerte rotation critique, alerte table oubliee, plan de salle temps reel, prediction affluence.",
])

section("2. Ce que le prof attend (Cahier V2)")
table(
    ["Pilier V2", "Attendu", "Preuve dans le Git"],
    [
        ["Input RTSP/CCTV", "Flux camera continu (RTSP/webcam/video)", "src/inference_rtsp.py"],
        ["Tracking", "YOLO + ByteTrack, ID unique, duree presence", "src/inference_rtsp.py (model.track)"],
        ["Logique table", "Polygones, sejour > 30 min, table_a_debarrasser", "TableStateMachine, config.py"],
        ["Kafka + MongoDB", "Ingestion continue + historisation NoSQL", "kafka_producer/consumer.py, docker-compose.yml"],
        ["Medallion PySpark", "Bronze brut -> Silver filtre -> Gold agrege", "src/spark_medallion.py"],
        ["ML predictif", "Historique Gold/Mongo, prediction affluence, staffing", "src/ml_predict.py"],
        ["Metier/ROI", "Rotation critique, table inactive/oubliee, plan salle", "src/alerts.py, src/dashboard.py"],
    ],
    [36, 78, 72],
)

section("3. Etapes realisees (debut -> maintenant)", LILAC)
box(
    "Depot GitHub: https://github.com/malakazalim/Smart-Resto-360-V2.git\n"
    "Depose: .gitignore, docker-compose.yml, requirements.txt, src/, scripts/, tests/, notebooks/.\n"
    "Non depose (volumineux/genere): data/, .pt, datasets zip, .pkgs, .tmp, __pycache__.",
    WHITE,
)
table(
    ["Etape", "Ce qui a ete fait", "Statut"],
    [
        ["Contrat/data", "5 classes + schema JSON TableEvent + config 8 tables/polygones", "Fait"],
        ["YOLO v2", "YOLO11n, reprise 86->100, eval test finale livree (zip livrables)", "100% livre"],
        ["Sem.4 Inference", "RTSP/video, ByteTrack, mapping bbox->table, machine d'etats, JSONL Bronze", "Code+tests logique OK"],
        ["Sem.5 Kafka", "Producer/consumer, docker-compose Kafka KRaft + Mongo + mongo-express", "Code OK, E2E Docker a refaire"],
        ["Sem.6 Medallion", "Bronze->Silver->Gold, Spark+pandas, last_seen/last_server, push Mongo", "100% valide"],
        ["Sem.7 Alertes", "rotation_critique + table_inactive (>20 min sans serveur)", "100% valide"],
        ["Sem.7 ML", "RandomForest, features temps, leave-one-day-out, prediction J+1, staffing", "Valide sur mock"],
        ["Sem.7 Dashboard", "Plan salle, KPIs, affluence horaire, alertes, detail tables", "Code pret"],
        ["Tests", "Tests unittest: schema, Sem4, Sem6, mongomock, alertes, ML", "10/10 OK"],
    ],
    [33, 112, 41],
)

section("4. Resultats YOLO v2 (test final)", MINT)
box(
    "Run: /content/drive/MyDrive/smart_resto_runs/yolo11n_v2_5cls\n"
    "Evaluation: split=test, 1070 images, 8456 instances, imgsz 640.\n"
    "Global test: P=0.845 | R=0.828 | mAP50=0.872 | mAP50-95=0.534\n"
    "Livrable: yolo11n_v2_5cls_livrables.zip (best.pt, last.pt, results, courbes, test_eval, predictions.json).",
    WHITE,
)
table(
    ["Classe", "P", "R", "mAP50", "mAP50-95", "Instances"],
    [
        ["all", "0.845", "0.828", "0.872", "0.534", "8456"],
        ["client", "0.840", "0.929", "0.911", "0.474", "2223"],
        ["serveur", "0.859", "0.900", "0.899", "0.572", "249"],
        ["table_vide", "0.877", "0.817", "0.904", "0.661", "3467"],
        ["table_occupee", "0.891", "0.826", "0.911", "0.655", "2275"],
        ["table_a_debarrasser", "0.756", "0.667", "0.735", "0.307", "242"],
    ],
    [46, 24, 24, 24, 28, 40],
)
box("Point a expliquer au prof: table_a_debarrasser est la classe la plus difficile (peu d'exemples, etat visuel proche des autres).", PEACH)

section("5. Interface / demo", ROSE)
box(
    "Oui, une interface existe: src/dashboard.py (Streamlit).\n"
    "Affiche: plan de salle, KPIs, affluence horaire, alertes metier, detail tables.\n"
    "Source donnees: MongoDB ou fallback JSON Gold. Mongo Express: http://localhost:8081 (quand Docker OK).",
    WHITE,
)
pdf.set_font("Helvetica", "B", 9)
pdf.set_text_color(*ROSE_DARK)
pdf.set_x(pdf.l_margin)
pdf.cell(0, 6, sanitize("Commandes demo locale (mock):"))
pdf.ln(6)
pdf.set_font("Courier", "", 8.4)
pdf.set_fill_color(250, 244, 248)
pdf.set_text_color(*TEXT)
cmd = """cd D:\\Bureau\\PFA_S9\\smart_resto_360
pip install streamlit plotly pandas
python -m scripts.make_mock_data
python -m src.spark_medallion --engine pandas
streamlit run src/dashboard.py"""
pdf.set_x(pdf.l_margin)
pdf.multi_cell(0, 4.8, cmd, fill=True)
pdf.ln(2)

section("6. Ou on est dans l'architecture", LILAC)
arch = [
    ("RTSP/CCTV/Video", "Code OK - run reel a faire", (255, 235, 242)),
    ("YOLO11n v2 + ByteTrack", "YOLO livre (test mAP50 0.872) - tracking code OK", (232, 246, 239)),
    ("JSONL Bronze / contrat", "OK - valide par tests", (232, 246, 239)),
    ("Kafka Producer/Consumer", "Code OK - E2E reel bloque par Docker WSL I/O", (255, 243, 224)),
    ("PySpark Medallion B->S->G", "VALIDE (Spark + pandas + mongomock)", (232, 246, 239)),
    ("MongoDB Gold / Alertes / ML", "Alertes+ML valides; Mongo E2E a refaire", (232, 246, 239)),
    ("Dashboard Streamlit", "Code pret - demo live a lancer", (255, 235, 242)),
]
for i, (name, status, col) in enumerate(arch):
    pdf.set_fill_color(*col)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(*TEXT)
    pdf.set_x(pdf.l_margin)
    pdf.cell(65, 7.5, sanitize(name), border=0, fill=True)
    pdf.set_font("Helvetica", "", 8.8)
    pdf.cell(121, 7.5, sanitize(status), border=0, fill=True)
    pdf.ln(7.5)
    if i < len(arch) - 1:
        pdf.set_x(pdf.l_margin + 90)
        pdf.set_text_color(*MUTED)
        pdf.cell(6, 4, sanitize("v"), align="C")
        pdf.ln(4)

section("7. Points restants (clair et concret)", MINT)
bullet([
    "Reparer Docker Desktop WSL, puis valider E2E reel: producer -> Kafka -> consumer -> Spark -> MongoDB.",
    "Executer inference_rtsp.py sur vraie source RTSP/webcam/video (validation terrain).",
    "Calibrer le ML sur vrai historique (pas seulement mock synthetique).",
    "Lancer demo live dashboard + Mongo Express.",
    "Sem.8: rapport PFA, slides, soutenance (inclure metriques test YOLO et demo pipeline).",
])

section("8. Tableau d'avancement global", ROSE)
table(
    ["#", "Sem.", "Tache V2", "Statut", "%", "Preuve / blocage"],
    [
        ["1", "1-2", "Dataset v2 + contrat 5 classes", "Valide", "100", "config.py, schema.py"],
        ["2", "3", "Entrainement YOLO11n v2 + eval test", "Livre", "100", "test mAP50 0.872 / mAP50-95 0.534"],
        ["3", "4", "RTSP + ByteTrack + JSONL + logique table", "Code+tests logique", "75", "run reel manquant"],
        ["4", "5", "Kafka ingestion continue", "Code pret", "60", "Docker WSL I/O corrompu"],
        ["5", "6", "PySpark Medallion + MongoDB", "Valide", "100", "spark_medallion.py, tests OK"],
        ["6", "7", "Alertes metier", "Valide", "100", "alerts.py, tests OK"],
        ["7", "7", "ML predictif", "Valide sur mock", "65", "MAE 0.1086 / R2 0.189"],
        ["8", "7", "Dashboard interactif", "Code pret", "60", "demo live a lancer"],
        ["9", "8", "Rapport + slides + soutenance", "Non demarre", "0", "-"],
    ],
    [7, 10, 48, 32, 10, 79],
)

pdf.set_fill_color(*ROSE_DARK)
pdf.set_text_color(*WHITE)
pdf.set_font("Helvetica", "B", 11)
pdf.set_x(pdf.l_margin)
pdf.cell(0, 9, sanitize("Avancement global: ~73%   |   Tests pipeline: 10/10 OK   |   YOLO test: mAP50 0.872"), align="C", fill=True)
pdf.ln(12)

pdf.set_font("Helvetica", "I", 9)
pdf.set_text_color(*MUTED)
pdf.set_x(pdf.l_margin)
pdf.multi_cell(0, 5, sanitize("Note: les resultats ML actuels sont sur donnees mock; il faudra recalibrer sur historique reel pour la soutenance."), align="C")

pdf.output(str(OUT))
print(OUT)
