"""Sem.4 - Inference RTSP + ByteTrack + generateur JSONL (couche Bronze).

Usage:
    python -m src.inference_rtsp --source "rtsp://ip:554/stream" --out data/events.jsonl
    python -m src.inference_rtsp --source video.mp4 --model last.pt --min-dwell 300
    python -m src.inference_rtsp --source 0 --show

Sortie: un enregistrement JSON par table et par frame echantillonnee (JSONL),
directement ingestible par Kafka puis PySpark (Medallion).
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from src.config import (
    CAMERA_ID,
    CLASS_ALIASES,
    CLIENT_CLASSES,
    CONF_MIN,
    DATA_DIR,
    MODEL_PATH,
    RESTAURANT_ID,
    SAMPLE_FPS,
    SERVER_CLASSES,
    TABLE_REF_SIZE,
    TABLES,
    MIN_DWELL_S,
    DEBARRASSE_GRACE_S,
)
from src.schema import build_event, now_iso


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
        self.min_dwell_s = min_dwell_s
        self.grace_s = grace_s

    def update(self, tid, client_count, server_count, t):
        prev = self.state[tid]

        if server_count > 0 and prev == "table_a_debarrasser":
            self.state[tid] = "table_vide"
            self.occupied_since[tid] = None
            self.empty_since[tid] = None
            return self.state[tid]

        if client_count > 0:
            if self.occupied_since[tid] is None:
                self.occupied_since[tid] = t
            self.empty_since[tid] = None
            self.state[tid] = "table_occupee"
            return self.state[tid]

        if prev == "table_occupee":
            if self.empty_since[tid] is None:
                self.empty_since[tid] = t
            dwell = t - (self.occupied_since[tid] if self.occupied_since[tid] is not None else t)
            empty_for = t - self.empty_since[tid]
            if dwell >= self.min_dwell_s and empty_for >= self.grace_s:
                self.state[tid] = "table_a_debarrasser"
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
                "conf": float(c),
                "name": norm_name(names[k]),
                "track_id": int(tid) if tid is not None else None,
            }
        )
    return out


def parse_source(src: str):
    if src.isdigit():
        return int(src)
    return src


def run(args):
    try:
        import cv2
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Dependances manquantes (opencv-python, ultralytics). "
            "Installe: pip install -r requirements.txt"
        ) from exc

    model = YOLO(args.model)
    cap = cv2.VideoCapture(parse_source(args.source))
    if not cap.isOpened():
        raise SystemExit(f"Impossible d'ouvrir la source: {args.source}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(1, int(round(fps / args.sample_fps)))
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or TABLE_REF_SIZE[0]
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or TABLE_REF_SIZE[1]
    tables = scale_tables(TABLES, TABLE_REF_SIZE, (fw, fh))

    sm = TableStateMachine(tables, min_dwell_s=args.min_dwell, grace_s=args.grace)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    frame_id = 0
    analyzed = 0
    writer = None
    if args.save_video:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(args.save_video), fourcc, fps, (fw, fh))

    t0 = time.time()
    with open(out_path, "w", encoding="utf-8") as f:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_id % step == 0:
                t = round(frame_id / fps, 2)
                result = model.track(
                    frame,
                    persist=True,
                    conf=args.conf,
                    tracker="bytetrack.yaml",
                    verbose=False,
                )[0]
                dets = detections(result, args.conf)

                per_table = {tid: {"clients": [], "servers": []} for tid in tables}
                for d in dets:
                    if d["name"] not in CLIENT_CLASSES and d["name"] not in SERVER_CLASSES:
                        continue
                    for tid, poly in tables.items():
                        if point_in_polygon(d["cx"], d["cy"], poly):
                            key = "clients" if d["name"] in CLIENT_CLASSES else "servers"
                            per_table[tid][key].append(d)

                for tid in tables:
                    clients = per_table[tid]["clients"]
                    servers = per_table[tid]["servers"]
                    state = sm.update(tid, len(clients), len(servers), t)
                    conf = max((c["conf"] for c in clients), default=0.0)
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
                        is_occupied=int(len(clients) > 0),
                        confidence_score=round(conf, 3),
                        table_state=state,
                        tracker_ids=[c["track_id"] for c in clients if c["track_id"] is not None],
                        source=args.source if not str(args.source).isdigit() else "webcam",
                    )
                    f.write(json.dumps(event, ensure_ascii=False) + "\n")

                analyzed += 1
                if args.show or writer is not None:
                    drawn = frame.copy()
                    for tid, poly in tables.items():
                        color = (0, 200, 0) if sm.state[tid] == "table_vide" else (
                            (0, 165, 255) if sm.state[tid] == "table_occupee" else (0, 0, 255)
                        )
                        cv2.polylines(drawn, [np.array(poly, np.int32)], True, color, 2)
                        cv2.putText(drawn, f"T{tid}:{sm.state[tid]}", (poly[0][0], poly[0][1] - 6),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
                    if writer is not None:
                        writer.write(drawn)
                    if args.show:
                        cv2.imshow("Smart Resto 360", drawn)
                        if cv2.waitKey(1) & 0xFF == ord("q"):
                            cap.release()
                            break

                if args.max_frames and analyzed >= args.max_frames:
                    break

            frame_id += 1

    cap.release()
    if writer is not None:
        writer.release()
    if args.show:
        cv2.destroyAllWindows()

    dt = time.time() - t0
    print(f"Frames lues: {frame_id} | analyses: {analyzed} | duree: {dt:.1f}s")
    print(f"Bronze JSONL -> {out_path.resolve()}")


def build_parser():
    p = argparse.ArgumentParser(description="Inference RTSP + ByteTrack -> JSONL (Bronze)")
    p.add_argument("--source", default="0", help="rtsp://..., chemin video, ou 0 (webcam)")
    p.add_argument("--model", default=MODEL_PATH, help="chemin best.pt / last.pt")
    p.add_argument("--out", default=str(DATA_DIR / "events.jsonl"))
    p.add_argument("--conf", type=float, default=CONF_MIN)
    p.add_argument("--sample-fps", type=float, default=SAMPLE_FPS, help="inferences par seconde")
    p.add_argument("--min-dwell", type=float, default=MIN_DWELL_S, help="sejour min avant debarrassage (s)")
    p.add_argument("--grace", type=float, default=DEBARRASSE_GRACE_S, help="delai client parti (s)")
    p.add_argument("--max-frames", type=int, default=0)
    p.add_argument("--show", action="store_true")
    p.add_argument("--save-video", default=None)
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
