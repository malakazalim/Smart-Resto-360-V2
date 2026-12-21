"""Sem.4 - Inference RTSP + ByteTrack + generateur JSONL (couche Bronze).

Usage CLI:
    python -m src.inference_rtsp --source "rtsp://ip:554/stream" --out data/events.jsonl
    python -m src.inference_rtsp --source video.mp4 --model last.pt --min-dwell 300
    python -m src.inference_rtsp --source 0 --show

Usage programme (dashboard Streamlit):
    from src.inference_rtsp import process_source
    events, stats = process_source("video.mp4", on_frame=lambda f, e, i: afficher(f))

Sortie: un enregistrement JSON par table et par frame echantillonnee (JSONL),
directement ingestible par Kafka puis PySpark (Medallion).
"""

import argparse
import json
import re
import subprocess
import tempfile
import time
import urllib.request
from collections import Counter, deque
from pathlib import Path

import numpy as np

from src.config import (
    CAMERA_ID,
    CLASS_ALIASES,
    CLIENT_CLASSES,
    CONF_MIN,
    DATA_DIR,
    DEFAULT_TABLES_PROFILE,
    MODEL_PATH,
    RESTAURANT_ID,
    SAMPLE_FPS,
    SERVER_CLASSES,
    TABLE_REF_SIZE,
    TABLES,
    TABLES_PROFILES,
    MIN_DWELL_S,
    DEBARRASSE_GRACE_S,
    available_table_profiles,
    load_saved_zones,
    zone_name_for_source,
)
from src.schema import build_event, now_iso

# Ultralytics cree par defaut son dossier de suivi dans "runs/detect/track"
# (relatif au dossier courant) : si ce dossier est sur un lecteur qui
# decroche, on obtient [WinError 433] "Un peripherique qui n'existe pas...".
# On force donc un dossier de runs absolu dans le temp local (C:), stable.
_TRACK_RUNS_DIR = Path(tempfile.gettempdir()) / "smart_resto360_runs"


def norm_name(name: str) -> str:
    name = CLASS_ALIASES.get(name, name)
    return name.strip().lower()


def scale_tables(tables, ref_size, frame_size):
    rw, rh = ref_size
    fw, fh = frame_size
    sx, sy = fw / rw, fh / rh
    scaled = {}
    for tid, poly in tables.items():
        scaled[tid] = [(int(x * sx), int(y * sy)) for x, y in poly]
    return scaled


def point_in_polygon(px, py, poly) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


class TableStateMachine:
    """Logique spatio-temporelle V2: occupee -> a_debarrasser -> vide (serveur)."""

    def __init__(self, tables, min_dwell_s=MIN_DWELL_S, grace_s=DEBARRASSE_GRACE_S):
        self.state = {tid: "table_vide" for tid in tables}
        self.occupied_since = {tid: None for tid in tables}
        self.empty_since = {tid: None for tid in tables}
        self.last_client_t = {tid: None for tid in tables}
        self.had_client = {tid: False for tid in tables}
        self.min_dwell_s = min_dwell_s
        self.grace_s = grace_s
        self.hold_s = max(grace_s, 10.0)

    def update(self, tid, client_count, server_count, t, table_evidence=True):
        prev = self.state[tid]

        if server_count > 0 and prev == "table_a_debarrasser":
            self.state[tid] = "table_vide"
            self.occupied_since[tid] = None
            self.empty_since[tid] = None
            self.last_client_t[tid] = None
            self.had_client[tid] = False
            return self.state[tid]

        if client_count > 0:
            if self.occupied_since[tid] is None:
                self.occupied_since[tid] = t
            self.empty_since[tid] = None
            self.last_client_t[tid] = t
            self.had_client[tid] = True
            self.state[tid] = "table_occupee"
            return self.state[tid]

        if prev == "table_occupee":
            last_seen = self.last_client_t[tid]
            if last_seen is not None and (t - last_seen) < self.hold_s:
                self.empty_since[tid] = None
                self.state[tid] = "table_occupee"
                return self.state[tid]
            if self.empty_since[tid] is None:
                self.empty_since[tid] = t
            dwell = t - (self.occupied_since[tid] if self.occupied_since[tid] is not None else t)
            empty_for = t - self.empty_since[tid]
            if dwell >= self.min_dwell_s and empty_for >= self.grace_s:
                if self.had_client[tid] and table_evidence:
                    self.state[tid] = "table_a_debarrasser"
                else:
                    self.state[tid] = "table_vide"
                    self.occupied_since[tid] = None
                    self.empty_since[tid] = None
                    self.last_client_t[tid] = None
                    self.had_client[tid] = False
        elif prev == "table_a_debarrasser":
            if not table_evidence:
                self.state[tid] = "table_vide"
                self.occupied_since[tid] = None
                self.empty_since[tid] = None
                self.last_client_t[tid] = None
                self.had_client[tid] = False
        elif prev == "table_vide":
            self.state[tid] = "table_vide"
            self.occupied_since[tid] = None

        return self.state[tid]


def detections(result, conf_min):
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return []
    names = result.names
    xyxy = boxes.xyxy.cpu().numpy()
    conf = boxes.conf.cpu().numpy()
    cls = boxes.cls.cpu().numpy().astype(int)
    ids = boxes.id.cpu().numpy().astype(int) if boxes.id is not None else [None] * len(xyxy)
    out = []
    for (x1, y1, x2, y2), c, k, tid in zip(xyxy, conf, cls, ids):
        if c < conf_min:
            continue
        out.append(
            {
                "cx": float((x1 + x2) / 2.0),
                "cy": float((y1 + y2) / 2.0),
                "fx": float((x1 + x2) / 2.0),
                "fy": float(y2),
                "x1": int(x1), "y1": int(y1), "x2": int(x2), "y2": int(y2),
                "conf": float(c),
                "name": norm_name(names[k]),
                "track_id": int(tid) if tid is not None else None,
            }
        )
    return out


_YT_ID_RE = re.compile(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})")


def _find_youtube_id(text):
    match = _YT_ID_RE.search(str(text))
    return match.group(1) if match else None


def _page_youtube_id(url):
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=8) as response:
            html = response.read(800000).decode("utf-8", "ignore")
        return _find_youtube_id(html)
    except Exception:
        return None


def _resolve_youtube_url(url):
    video_id = _find_youtube_id(url) or _page_youtube_id(url)
    if not video_id:
        return url
    watch = f"https://www.youtube.com/watch?v={video_id}"
    try:
        result = subprocess.run(
            ["yt-dlp", "-g", "--no-playlist", "-f", "93", watch],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SystemExit("yt-dlp manquant. Installe: pip install yt-dlp") from exc
    except Exception:
        return url
    for line in result.stdout.splitlines():
        line = line.strip()
        if line.startswith(("http://", "https://")):
            return line
    return url


def parse_source(src: str):
    s = str(src).strip()
    if s.isdigit():
        return int(s)
    low = s.lower()
    if "youtube.com" in low or "youtu.be" in low or "webcamera24.com" in low:
        return _resolve_youtube_url(s)
    return s


# Couleurs BGR par classe detectee
BOX_COLORS = {
    "client": (255, 140, 0),                 # bleu-orange
    "serveur": (200, 0, 200),                # magenta
    "table_vide": (0, 200, 0),               # vert
    "table_occupee": (0, 165, 255),          # orange
    "table_a_debarrasser": (0, 0, 255),      # rouge
}
STATE_COLORS = {
    "table_vide": (0, 200, 0),
    "table_occupee": (0, 165, 255),
    "table_a_debarrasser": (0, 0, 255),
}


def draw_annotations(frame, tables, states, dets, ignored_tables=None):
    """Dessine boites de detection (label + conf + track_id) et polygones de tables."""
    import cv2

    ignored_tables = ignored_tables or {}
    drawn = frame.copy()
    for d in dets:
        color = BOX_COLORS.get(d["name"], (255, 255, 255))
        thickness = 1 if d.get("sticky") else 2
        cv2.rectangle(drawn, (d["x1"], d["y1"]), (d["x2"], d["y2"]), color, thickness)
        track = f" #{d['track_id']}" if d.get("track_id") is not None else ""
        suffix = " suivi" if d.get("sticky") else ""
        label = f"{d['name']}{track} {d['conf']:.2f}{suffix}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        y1 = max(0, d["y1"] - th - 6)
        cv2.rectangle(drawn, (d["x1"], y1), (d["x1"] + tw + 4, y1 + th + 6), color, -1)
        cv2.putText(drawn, label, (d["x1"] + 2, y1 + th + 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    for tid, poly in ignored_tables.items():
        cv2.polylines(drawn, [np.array(poly, np.int32)], True, (120, 120, 120), 1)
        cv2.putText(drawn, f"T{tid}:hors zone", (poly[0][0], max(14, poly[0][1] - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (160, 160, 160), 1)
    for tid, poly in tables.items():
        state = states.get(tid, "table_vide")
        color = STATE_COLORS.get(state, (255, 255, 255))
        cv2.polylines(drawn, [np.array(poly, np.int32)], True, color, 2)
        short = {"table_vide": "Libre", "table_occupee": "Occupee",
                 "table_a_debarrasser": "A debarrasser"}.get(state, state)
        cv2.putText(drawn, f"T{tid}:{short}", (poly[0][0], max(14, poly[0][1] - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
    return drawn


def _bbox_overlap_area(det, poly) -> float:
    """Aire d'intersection entre la boite de detection et le rectangle englobant du polygone."""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    ix1, iy1 = max(det["x1"], min(xs)), max(det["y1"], min(ys))
    ix2, iy2 = min(det["x2"], max(xs)), min(det["y2"], max(ys))
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0
    return float((ix2 - ix1) * (iy2 - iy1))


def assign_table(det, tables):
    """Table d'une detection : point bas-centre (pieds/chaise) prioritaire, puis centre.
    Pas de fallback par recouvrement bbox (source de faux positifs hors table)."""
    fx, fy = det.get("fx", det["cx"]), det.get("fy", det["cy"])
    for tid, poly in tables.items():
        if point_in_polygon(fx, fy, poly):
            return tid
    for tid, poly in tables.items():
        if point_in_polygon(det["cx"], det["cy"], poly):
            return tid
    return None


TABLE_STATE_CLASSES = {"table_vide", "table_occupee", "table_a_debarrasser"}


def _table_zone_evidence(dets, tables):
    evidence = {tid: False for tid in tables}
    for d in dets:
        if d["name"] not in TABLE_STATE_CLASSES:
            continue
        xs = [d["x1"], d["x2"], d["cx"]]
        ys = [d["y1"], d["y2"], d["cy"]]
        for tid, poly in tables.items():
            if evidence[tid]:
                continue
            if any(point_in_polygon(x, y, poly) for x, y in zip(xs, ys)) or _bbox_overlap_area(d, poly) > 0:
                evidence[tid] = True
    return evidence


def _validate_zones(votes, analyzed, min_ratio=0.15, min_hits=2):
    if analyzed <= 0:
        return set(votes.keys())
    valid = set()
    for tid, hits in votes.items():
        if hits >= min_hits and (hits / analyzed) >= min_ratio:
            valid.add(tid)
    return valid


def _zone_for_table_detection(det, tables):
    tid = assign_table(det, tables)
    if tid is not None:
        return tid
    best_tid, best_ov = None, 0.0
    for tid, poly in tables.items():
        ov = _bbox_overlap_area(det, poly)
        if ov > best_ov:
            best_tid, best_ov = tid, ov
    return best_tid if best_ov > 0 else None


def _majority_state(history):
    return Counter(history).most_common(1)[0][0] if history else None


def process_source(source, model_path=MODEL_PATH, conf=CONF_MIN, sample_fps=SAMPLE_FPS,
                   min_dwell=MIN_DWELL_S, grace=DEBARRASSE_GRACE_S, max_frames=0,
                   on_frame=None, tables_profile=DEFAULT_TABLES_PROFILE, validate_zones=False,
                   state_source="logic"):
    """Traite une source video (fichier, URL http/rtsp, webcam) de bout en bout.

    Args:
        source: chemin mp4, URL "http(s)://..." / "rtsp://...", ou int (webcam).
        on_frame: callback optionnel (frame_annotee_bgr, events_frame, info) appele
                  a chaque frame analysee -> affichage live dans Streamlit / --show.
    Returns:
        (events, stats): events = liste d'evenements Bronze (schema TableEvent);
                         stats = metriques de performance pour prouver la valeur reelle.
    """
    try:
        import cv2
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Dependances manquantes (opencv-python, ultralytics). "
            "Installe: pip install -r requirements.txt"
        ) from exc

    model = YOLO(str(model_path))
    cap = cv2.VideoCapture(parse_source(source))
    if not cap.isOpened():
        raise SystemExit(
            f"Impossible d'ouvrir la source video: {source!r}. "
            "Verifie le chemin/URL, ou importe un fichier MP4."
        )

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    if fps <= 0 or fps > 240:
        fps = 25.0
    step = max(1, int(round(fps / sample_fps)))
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or TABLE_REF_SIZE[0]
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or TABLE_REF_SIZE[1]
    if tables_profile == "auto":
        zone_name = zone_name_for_source(source)
        saved = load_saved_zones(zone_name)
        profile_tables = saved or TABLES_PROFILES.get(DEFAULT_TABLES_PROFILE, TABLES)
        tables_profile = zone_name if saved else DEFAULT_TABLES_PROFILE
    elif tables_profile in TABLES_PROFILES:
        profile_tables = TABLES_PROFILES[tables_profile]
    else:
        profile_tables = load_saved_zones(tables_profile) or TABLES_PROFILES.get(DEFAULT_TABLES_PROFILE, TABLES)
    tables = scale_tables(profile_tables, TABLE_REF_SIZE, (fw, fh))
    sm = TableStateMachine(tables, min_dwell_s=min_dwell, grace_s=grace)

    events = []
    det_counter = Counter()
    state_counter = Counter()
    frame_id = 0
    analyzed = 0
    infer_s = 0.0
    t0 = time.time()
    source_label = source if not str(source).isdigit() else "webcam"
    zone_votes = {tid: 0 for tid in tables}
    warmup_frames = 12
    track_mem = {}
    track_table = {}
    track_hold_s = max(float(grace), 15.0)
    yolo_history = {tid: deque(maxlen=5) for tid in tables}
    yolo_last_det = {}

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if frame_id % step == 0:
            t = round(frame_id / fps, 2)
            ti = time.time()
            result = model.track(
                frame,
                persist=True,
                conf=conf,
                tracker="bytetrack.yaml",
                verbose=False,
                save=False,
                project=str(_TRACK_RUNS_DIR),
                name="track",
                exist_ok=True,
            )[0]
            infer_s += time.time() - ti
            dets = detections(result, conf)
            for d in dets:
                det_counter[d["name"]] += 1

            per_table = {tid: {"clients": [], "servers": []} for tid in tables}
            table_evidence = _table_zone_evidence(dets, tables)
            if state_source == "yolo":
                for d in dets:
                    if d["name"] not in TABLE_STATE_CLASSES:
                        continue
                    tid = _zone_for_table_detection(d, tables)
                    if tid is None:
                        continue
                    yolo_history[tid].append(d["name"])
                    yolo_last_det[tid] = d
                    table_evidence[tid] = True
            active_track_ids = set()
            for d in dets:
                if d["name"] not in CLIENT_CLASSES and d["name"] not in SERVER_CLASSES:
                    continue
                tid = assign_table(d, tables)
                trk = d.get("track_id")
                if tid is not None and trk is not None:
                    track_table[(d["name"], int(trk))] = tid
                if tid is None and trk is not None:
                    tid = track_table.get((d["name"], int(trk)))
                if tid is not None and tid in tables:
                    key = "clients" if d["name"] in CLIENT_CLASSES else "servers"
                    d = dict(d)
                    d["table_id"] = tid
                    d["sticky"] = False
                    per_table[tid][key].append(d)
                    table_evidence[tid] = True
                    if trk is not None:
                        active_track_ids.add((d["name"], int(trk)))
                        track_mem[(d["name"], int(trk))] = {"det": d, "table_id": tid, "last_t": t}

            for key, mem in list(track_mem.items()):
                if key in active_track_ids:
                    continue
                if (t - float(mem["last_t"])) > track_hold_s:
                    continue
                tid = mem.get("table_id")
                if tid not in tables:
                    continue
                d = dict(mem["det"])
                d["sticky"] = True
                d["conf"] = float(d.get("conf", 0.0))
                name = d.get("name")
                if name in CLIENT_CLASSES:
                    per_table[tid]["clients"].append(d)
                    table_evidence[tid] = True
                elif name in SERVER_CLASSES:
                    per_table[tid]["servers"].append(d)
                    table_evidence[tid] = True

            for tid in tables:
                if table_evidence[tid] or per_table[tid]["clients"] or per_table[tid]["servers"]:
                    zone_votes[tid] += 1

            analyzed += 1
            active_tables = tables
            if validate_zones and analyzed >= warmup_frames:
                valid_ids = _validate_zones(zone_votes, analyzed)
                if valid_ids:
                    active_tables = {tid: poly for tid, poly in tables.items() if tid in valid_ids}
                else:
                    active_tables = tables

            frame_events = []
            for tid in active_tables:
                clients = per_table[tid]["clients"]
                servers = per_table[tid]["servers"]
                yolo_state = _majority_state(yolo_history.get(tid, ())) if state_source == "yolo" else None
                if yolo_state:
                    state = yolo_state
                    sm.state[tid] = state
                    det = yolo_last_det.get(tid)
                    conf_max = float(det["conf"]) if det else 0.0
                    tracker_ids = [det["track_id"]] if det and det.get("track_id") is not None else []
                    occupied = int(state == "table_occupee")
                else:
                    state = sm.update(tid, len(clients), len(servers), t,
                                      table_evidence=table_evidence.get(tid, False))
                    conf_max = max((c["conf"] for c in clients), default=0.0)
                    tracker_ids = [c["track_id"] for c in clients if c["track_id"] is not None]
                    occupied = int(len(clients) > 0)
                state_counter[state] += 1
                event = build_event(
                    restaurant_id=RESTAURANT_ID,
                    camera_id=CAMERA_ID,
                    table_id=int(tid),
                    timestamp_event=now_iso(),
                    frame=frame_id,
                    video_time_s=t,
                    person_count=len(clients) + len(servers),
                    client_count=len(clients),
                    server_count=len(servers),
                    is_occupied=occupied,
                    confidence_score=round(conf_max, 3),
                    table_state=state,
                    tracker_ids=tracker_ids,
                    source=source_label,
                )
                events.append(event)
                frame_events.append(event)

            if on_frame is not None:
                active_states = {tid: sm.state[tid] for tid in active_tables}
                ignored = {tid: poly for tid, poly in tables.items() if tid not in active_tables}
                display_dets = list(dets)
                for tid, bucket in per_table.items():
                    for d in bucket["clients"] + bucket["servers"]:
                        if d.get("sticky"):
                            display_dets.append(d)
                annotated = draw_annotations(frame, active_tables, active_states, display_dets, ignored_tables=ignored)
                info = {
                    "frame_id": frame_id, "analyzed": analyzed, "video_time_s": t,
                    "video_fps": fps, "width": fw, "height": fh,
                    "detections": dets, "states": dict(active_states),
                    "active_table_ids": list(active_tables.keys()),
                    "ignored_table_ids": [tid for tid in tables if tid not in active_tables],
                }
                if on_frame(annotated, frame_events, info) is False:
                    break

            if max_frames and analyzed >= max_frames:
                break

        frame_id += 1

    cap.release()
    wall_s = max(time.time() - t0, 1e-9)
    valid_ids = _validate_zones(zone_votes, analyzed) if validate_zones else set(tables.keys())
    if not valid_ids:
        valid_ids = set(tables.keys())
    stats = {
        "source": str(source_label),
        "tables_profile": tables_profile,
        "frames_read": frame_id,
        "frames_analyzed": analyzed,
        "video_fps": round(fps, 2),
        "width": fw,
        "height": fh,
        "wall_time_s": round(wall_s, 2),
        "inference_time_s": round(infer_s, 2),
        "inference_fps": round(analyzed / infer_s, 2) if infer_s > 0 else 0.0,
        "real_time_factor": round(analyzed / (frame_id / fps), 2) if frame_id else 0.0,
        "mean_ms_per_frame": round(1000 * infer_s / analyzed, 1) if analyzed else 0.0,
        "detections_by_class": dict(det_counter),
        "events_by_state": dict(state_counter),
        "n_events": len(events),
        "active_table_ids": sorted(valid_ids),
        "ignored_table_ids": sorted([tid for tid in tables if tid not in valid_ids]),
        "zone_validation": bool(validate_zones),
        "state_source": state_source,
    }
    return events, stats


def run(args):
    import cv2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer = {"w": None}

    def on_frame(frame, _events, info):
        if args.save_video and writer["w"] is None:
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer["w"] = cv2.VideoWriter(str(args.save_video), fourcc,
                                          info["video_fps"], (info["width"], info["height"]))
        if writer["w"] is not None:
            writer["w"].write(frame)
        if args.show:
            cv2.imshow("Smart Resto 360", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                return False
        return True

    events, stats = process_source(
        args.source,
        model_path=args.model,
        conf=args.conf,
        sample_fps=args.sample_fps,
        min_dwell=args.min_dwell,
        grace=args.grace,
        max_frames=args.max_frames,
        on_frame=on_frame if (args.show or args.save_video) else None,
        tables_profile=args.tables_profile,
        validate_zones=args.validate_zones,
        state_source=args.state_source,
    )

    with open(out_path, "w", encoding="utf-8") as f:
        for ev in events:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    if writer["w"] is not None:
        writer["w"].release()
    if args.show:
        cv2.destroyAllWindows()

    print(f"Frames lues: {stats['frames_read']} | analysees: {stats['frames_analyzed']} "
          f"| duree mur: {stats['wall_time_s']}s")
    print(f"Inference: {stats['inference_fps']} fps | {stats['mean_ms_per_frame']} ms/frame "
          f"| detections: {stats['detections_by_class']}")
    print(f"Bronze JSONL -> {out_path.resolve()} ({stats['n_events']} events)")


def build_parser():
    p = argparse.ArgumentParser(description="Inference RTSP + ByteTrack -> JSONL (Bronze)")
    p.add_argument("--source", default="0", help="rtsp://..., URL http, chemin video, ou 0 (webcam)")
    p.add_argument("--model", default=MODEL_PATH, help="chemin best.pt / last.pt")
    p.add_argument("--out", default=str(DATA_DIR / "events.jsonl"))
    p.add_argument("--conf", type=float, default=CONF_MIN)
    p.add_argument("--sample-fps", type=float, default=SAMPLE_FPS, help="inferences par seconde")
    p.add_argument("--min-dwell", type=float, default=MIN_DWELL_S, help="sejour min avant debarrassage (s)")
    p.add_argument("--grace", type=float, default=DEBARRASSE_GRACE_S, help="delai client parti (s)")
    p.add_argument("--max-frames", type=int, default=0)
    p.add_argument("--tables-profile", default="auto",
                   choices=["auto"] + available_table_profiles(),
                   help="calibration des tables (auto = zones_<source>.json si disponible)")
    p.add_argument("--validate-zones", action="store_true",
                   help="ignore les zones sans evidence de table (utile seulement si profil calibre pour cette video)")
    p.add_argument("--state-source", choices=["logic", "yolo"], default="logic",
                   help="yolo = etats pris directement des classes table_* detectees")
    p.add_argument("--show", action="store_true")
    p.add_argument("--save-video", default=None)
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
