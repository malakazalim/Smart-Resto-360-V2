"""Smart Resto 360 - configuration centrale (V2)."""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = os.getenv("YOLO_MODEL", str(BASE_DIR.parent / "last.pt"))

RESTAURANT_ID = os.getenv("RESTAURANT_ID", "resto_01")
CAMERA_ID = os.getenv("CAMERA_ID", "cam_01")

TABLE_REF_SIZE = (1920, 1080)

TABLES = {
    1: [(140, 300), (360, 300), (360, 480), (140, 480)],
    2: [(440, 300), (660, 300), (660, 480), (440, 480)],
    3: [(740, 300), (960, 300), (960, 480), (740, 480)],
    4: [(1040, 300), (1260, 300), (1260, 480), (1040, 480)],
    5: [(140, 620), (360, 620), (360, 800), (140, 800)],
    6: [(440, 620), (660, 620), (660, 800), (440, 800)],
    7: [(740, 620), (960, 620), (960, 800), (740, 800)],
    8: [(1040, 620), (1260, 620), (1260, 800), (1040, 800)],
}

# Polygones calibres par camera (coordonnees ref 1920x1080, mises a l'echelle
# automatiquement sur la resolution reelle de la source par scale_tables).
# - grid8      : grille generique historique (video dataset)
# - cctv_resto : tables REELLES de la camera CCTV "6th_Floor_Hall_Cam_02"
#                (vue plongeante 848x480, polygones elargis aux chaises pour
#                absorber le centre des boites des clients assis)
TABLES_PROFILES = {
    "grid8": TABLES,
    "cctv_resto": {
        1: [(340, 405), (623, 405), (623, 619), (340, 619)],    # ronde gauche
        2: [(657, 585), (974, 585), (974, 866), (657, 866)],    # grande ronde centre
        3: [(792, 338), (1008, 338), (1008, 495), (792, 495)],  # carree haut centre
        4: [(1189, 416), (1438, 416), (1438, 608), (1189, 608)],  # ronde droite
        5: [(713, 934), (1030, 934), (1030, 1080), (713, 1080)],  # bas centre
        6: [(543, 225), (770, 225), (770, 405), (543, 405)],    # haut gauche (fenetres)
        7: [(1404, 248), (1630, 248), (1630, 450), (1404, 450)],  # haut droite (pres du bar)
    },
}
DEFAULT_TABLES_PROFILE = "cctv_resto"


def load_saved_zones(name):
    path = DATA_DIR / f"zones_{name}.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    tables = data.get("tables", data)
    ref = data.get("reference_size", TABLE_REF_SIZE)
    try:
        sx = TABLE_REF_SIZE[0] / float(ref[0])
        sy = TABLE_REF_SIZE[1] / float(ref[1])
        out = {}
        for key, poly in tables.items():
            tid = int(str(key).lstrip("Tt"))
            out[tid] = [(int(round(float(x) * sx)), int(round(float(y) * sy))) for x, y in poly]
        return out or None
    except Exception:
        return None


def available_table_profiles():
    names = set(TABLES_PROFILES)
    for path in DATA_DIR.glob("zones_*.json"):
        names.add(path.stem[len("zones_"):])
    return sorted(names)


def zone_name_for_source(source):
    s = str(source).lower()
    if "webcamera24" in s or "webcam24" in s or "xd5ssxy_bva" in s:
        return "webcam24"
    name = Path(s).stem
    for suffix in ("_test", "_annotated", "_upload", "_video"):
        name = name.replace(suffix, "")
    return name


CLIENT_CLASSES = {"client", "customer"}
SERVER_CLASSES = {"serveur", "staff", "waiter"}
CLASS_ALIASES = {
    "Customer": "client",
    "Staff": "serveur",
    "waiter": "serveur",
}

TABLE_STATES = ("table_vide", "table_occupee", "table_a_debarrasser")

CONF_MIN = 0.35
SAMPLE_FPS = 1.0

MIN_DWELL_S = 30 * 60
DEBARRASSE_GRACE_S = 20

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "resto.bronze.events")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "smart_resto")
MONGO_GOLD_HOURLY = "gold_hourly"
MONGO_GOLD_TABLES = "gold_tables"

GOLD_HOURLY_FILE = DATA_DIR / "gold_hourly.json"
GOLD_TABLES_FILE = DATA_DIR / "gold_tables.json"
SAMPLE_EVENTS_FILE = DATA_DIR / "sample_events.jsonl"
