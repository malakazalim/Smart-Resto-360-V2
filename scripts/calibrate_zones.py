import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main():
    parser = argparse.ArgumentParser(description="Calibration des zones par clics souris")
    parser.add_argument("--image", required=True, help="image de reference")
    parser.add_argument("--name", required=True, help="nom du profil, ex: webcam24")
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.exists():
        raise SystemExit(f"Image introuvable: {image_path}")
    img = cv2.imread(str(image_path))
    if img is None:
        raise SystemExit(f"Image illisible: {image_path}")

    h, w = img.shape[:2]
    scale = min(1.0, 1400.0 / w, 800.0 / h)
    view = cv2.resize(img, (int(w * scale), int(h * scale))) if scale < 1 else img.copy()
    state = {"current": [], "items": [], "tid": 1, "view": view}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(state["current"]) < 4:
            state["current"].append((int(x / scale), int(y / scale)))

    def render():
        out = state["view"].copy()
        for tid, poly in state["items"]:
            cv2.polylines(out, [np.array(poly, np.int32)], True, (0, 200, 0), 2)
            cv2.putText(out, f"T{tid}", (poly[0][0], max(14, poly[0][1] - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1)
        cur = state["current"]
        if cur:
            cv2.polylines(out, [np.array(cur, np.int32)], len(cur) == 4, (0, 165, 255), 2)
            for px, py in cur:
                cv2.circle(out, (px, py), 4, (0, 165, 255), -1)
        msg = f"T{state['tid']}: 4 clics, Entree=valider, u=annuler, q=quitter et sauvegarder"
        cv2.putText(out, msg, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
        cv2.putText(out, msg, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
        return out

    cv2.namedWindow("calibration")
    cv2.setMouseCallback("calibration", on_mouse)
    while True:
        cv2.imshow("calibration", render())
        key = cv2.waitKey(30) & 0xFF
        if key == 13:
            if len(state["current"]) == 4:
                state["items"].append((state["tid"], list(state["current"])))
                state["tid"] += 1
            state["current"] = []
        elif key == ord("u"):
            if state["current"]:
                state["current"].pop()
            elif state["items"]:
                tid, poly = state["items"].pop()
                state["tid"] = tid
                state["current"] = poly
        elif key == ord("q"):
            break
    cv2.destroyAllWindows()

    tables = {}
    for tid, poly in state["items"]:
        tables[f"T{tid}"] = [
            [int(round(x * 1920.0 / w)), int(round(y * 1080.0 / h))]
            for x, y in poly
        ]
    out_path = DATA / f"zones_{args.name}.json"
    out_path.write_text(
        json.dumps({"reference_size": [1920, 1080], "tables": tables},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Zones sauvegardees: {out_path} ({len(tables)} tables)")


if __name__ == "__main__":
    main()
