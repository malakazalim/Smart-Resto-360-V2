import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from src.config import MODEL_PATH, TABLE_REF_SIZE, TABLES_PROFILES, load_saved_zones

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["client", "serveur", "table_vide", "table_occupee", "table_a_debarrasser"]


def _inside(point, poly):
    x, y = point
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _ensure_zones(name, profile):
    tables = load_saved_zones(name)
    if tables is None:
        tables = TABLES_PROFILES[profile]
        path = ROOT / "data" / f"zones_{name}.json"
        payload = {
            "reference_size": list(TABLE_REF_SIZE),
            "tables": {f"T{k}": [list(p) for p in poly] for k, poly in sorted(tables.items())},
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Zones creees -> {path}")
    return tables


def _variants(im, n):
    variants = [
        im,
        cv2.convertScaleAbs(im, alpha=1.15, beta=10),
        cv2.convertScaleAbs(im, alpha=0.85, beta=-10),
        cv2.GaussianBlur(im, (3, 3), 0),
    ]
    small = cv2.resize(im, None, fx=0.98, fy=0.98, interpolation=cv2.INTER_AREA)
    variants.append(cv2.resize(small, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR))
    return variants[:max(1, min(n, len(variants)))]


def _yolo_line(cls, box, w, h):
    x1, y1, x2, y2 = box
    xc = ((x1 + x2) / 2) / w
    yc = ((y1 + y2) / 2) / h
    bw = (x2 - x1) / w
    bh = (y2 - y1) / h
    return f"{cls} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}"


def build_parser():
    p = argparse.ArgumentParser(description="Pseudo-labels table_* depuis zones + clients")
    p.add_argument("--images", nargs="+", default=[
        str(ROOT / "data" / "image.png"),
        str(ROOT / "data" / "Capture d’écran 2026-12-17 035532.png"),
        str(ROOT / "data" / "webcam24_test.jpg.png"),
    ])
    p.add_argument("--model", default=str(MODEL_PATH))
    p.add_argument("--zones-name", default="webcam24")
    p.add_argument("--profile", default="cctv_resto", choices=sorted(TABLES_PROFILES))
    p.add_argument("--out-images", default=str(ROOT / "data" / "webcam24_images"))
    p.add_argument("--out-labels", default=str(ROOT / "data" / "webcam24_labels"))
    p.add_argument("--preview", default=str(ROOT / "data" / "webcam24_pseudo.jpg"))
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--variants", type=int, default=5)
    return p


def main():
    args = build_parser().parse_args()
    tables = _ensure_zones(args.zones_name, args.profile)
    model = YOLO(args.model)
    img_dir = Path(args.out_images)
    lab_dir = Path(args.out_labels)
    img_dir.mkdir(parents=True, exist_ok=True)
    lab_dir.mkdir(parents=True, exist_ok=True)
    preview = Path(args.preview)

    total = 0
    for img_path in [Path(p) for p in args.images]:
        im = cv2.imread(str(img_path))
        if im is None:
            print(f"image illisible: {img_path}")
            continue
        h, w = im.shape[:2]
        sx = w / TABLE_REF_SIZE[0]
        sy = h / TABLE_REF_SIZE[1]
        result = model.predict(source=str(img_path), conf=args.conf, verbose=False)[0]
        clients = []
        for box in result.boxes:
            cls = int(box.cls[0])
            if NAMES[cls] != "client":
                continue
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            clients.append((x1, y1, x2, y2))

        lines = []
        preview_im = im.copy()
        counts = {"table_vide": 0, "table_occupee": 0}
        for tid, poly in sorted(tables.items()):
            pts = [(int(round(x * sx)), int(round(y * sy))) for x, y in poly]
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            box = (min(xs), min(ys), max(xs), max(ys))
            occupied = any(_inside(((x1 + x2) / 2, y2), pts) for x1, y1, x2, y2 in clients)
            cls = 3 if occupied else 2
            counts[NAMES[cls]] += 1
            lines.append(_yolo_line(cls, box, w, h))
            cv2.polylines(preview_im, [np.array(pts, dtype="int32")],
                          True, (0, 0, 255) if occupied else (0, 255, 0), 2)
            cv2.putText(preview_im, f"T{tid} {NAMES[cls]}", (box[0], max(18, box[1] - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        for x1, y1, x2, y2 in clients:
            lines.append(_yolo_line(0, (x1, y1, x2, y2), w, h))
            cv2.rectangle(preview_im, (int(x1), int(y1)), (int(x2), int(y2)), (255, 200, 0), 1)

        preview_path = preview.parent / f"{preview.stem}_{img_path.stem}.jpg"
        cv2.imwrite(str(preview_path), preview_im)

        for i, variant in enumerate(_variants(im, args.variants)):
            stem = f"{img_path.stem}_v{i}"
            cv2.imwrite(str(img_dir / f"{stem}.jpg"), variant)
            (lab_dir / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            total += 1
        print(f"{img_path.name}: {len(lines)} labels ({counts}), clients={len(clients)} -> {args.variants} copies")

    print(f"Total images pseudo-annotees: {total}")
    print(f"Apercus -> {preview.parent / (preview.stem + '_*.jpg')}")


if __name__ == "__main__":
    main()
