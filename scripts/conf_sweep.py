"""Balayage du seuil de confiance YOLO sur le split test (verite terrain).

Pour chaque seuil candidat, on apparie predictions et annotations (IoU>=0,5,
meme classe) puis on calcule Precision / Rappel / F1 globaux.
Le seuil au F1 maximal est le "meilleur compromis" a utiliser dans l'interface.

Usage:
    python -m scripts.conf_sweep --n 250
Sortie: presentation/confiance_optimale.json
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TEST_IMG = ROOT.parent / "dataset_v2" / "test" / "images"
TEST_LAB = ROOT.parent / "dataset_v2" / "test" / "labels"
MODEL = ROOT.parent / "last.pt"


def load_gt(stem):
    p = TEST_LAB / (stem + ".txt")
    boxes = []
    if not p.exists():
        return boxes
    for line in p.read_text().splitlines():
        t = line.split()
        if len(t) < 5:
            continue
        cls = int(float(t[0]))
        cx, cy, w, h = map(float, t[1:5])
        boxes.append((cls, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)))  # normalise
    return boxes


def iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return inter / (area_a + area_b - inter) if (area_a + area_b - inter) > 0 else 0.0


def evaluate(all_preds, all_gts, thr):
    tp = fp = fn = 0
    for preds, gts in zip(all_preds, all_gts):
        preds = [p for p in preds if p[1] >= thr]
        preds.sort(key=lambda x: -x[1])
        matched = [False] * len(gts)
        for cls, conf, box in preds:
            best_j, best_iou = -1, 0.5
            for j, (gcls, gbox) in enumerate(gts):
                if matched[j] or gcls != cls:
                    continue
                v = iou(box, gbox)
                if v >= best_iou:
                    best_iou, best_j = v, j
            if best_j >= 0:
                matched[best_j] = True
                tp += 1
            else:
                fp += 1
        fn += matched.count(False)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"seuil": thr, "precision": round(precision, 4), "rappel": round(recall, 4),
            "f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=250)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    from ultralytics import YOLO

    imgs = sorted(TEST_IMG.glob("*.jpg"))
    rng = np.random.default_rng(args.seed)
    idx = rng.choice(len(imgs), size=min(args.n, len(imgs)), replace=False)
    chosen = [imgs[int(i)] for i in sorted(idx)]
    model = YOLO(str(MODEL))

    all_preds, all_gts = [], []
    for path in chosen:  # image par image : evite de charger tout le lot en RAM
        res = model.predict(str(path), conf=0.05, imgsz=640, verbose=False)[0]
        h, w = res.orig_shape
        preds = []
        if res.boxes is not None and len(res.boxes):
            for box, conf, cls in zip(res.boxes.xyxy.tolist(), res.boxes.conf.tolist(), res.boxes.cls.tolist()):
                preds.append((int(cls), float(conf), (box[0] / w, box[1] / h, box[2] / w, box[3] / h)))
        all_preds.append(preds)
        all_gts.append(load_gt(path.stem))

    seuils = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.60]
    rows = [evaluate(all_preds, all_gts, t) for t in seuils]
    for r in rows:
        print(f"seuil={r['seuil']:.2f}  precision={r['precision']:.4f}  rappel={r['rappel']:.4f}  F1={r['f1']:.4f}  (TP={r['tp']} FP={r['fp']} FN={r['fn']})")
    best = max(rows, key=lambda r: r["f1"])
    print(f"\nMEILLEUR F1: seuil={best['seuil']} precision={best['precision']} rappel={best['rappel']} F1={best['f1']}")

    out = {"n_images_test": len(chosen), "modele": str(MODEL), "balayage": rows,
           "meilleur_f1": best,
           "note": "F1 calcule sur sous-echantillon aleatoire du split test (IoU>=0,5). "
                   "Sur CCTV eloignee (personnes petites), preferer un seuil legerement plus bas (0,25)."}
    pres = ROOT / "presentation"
    pres.mkdir(parents=True, exist_ok=True)
    (pres / "confiance_optimale.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"-> {pres / 'confiance_optimale.json'}")


if __name__ == "__main__":
    main()
