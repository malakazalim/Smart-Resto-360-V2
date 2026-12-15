"""Genere une vraie video MP4 de demonstration a partir des images du dataset_v2.

Usage:
    python -m scripts.make_test_video                 # data/test_restaurant.mp4 (30 images)
    python -m scripts.make_test_video --n 60 --fps 5 --split test
    python -m scripts.make_test_video --out data/ma_video.mp4 --hold 10

Chaque image du dataset (mini-photos reelles de restaurant) est affichee
`hold` frames a `fps` images/seconde : on obtient un flux video lisible
par OpenCV/YOLO exactement comme un MP4 filme par une camera.
"""

import argparse
import random
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = ROOT.parent / "dataset_v2"


def pick_images(split_dir: Path, n: int, seed: int = 42) -> list[Path]:
    files = sorted(p for p in split_dir.glob("*.jpg")) + sorted(p for p in split_dir.glob("*.png"))
    if not files:
        raise SystemExit(f"Aucune image trouvee dans {split_dir}")
    # Preference demo: images contenant au moins un 'client' annote (classe 0)
    # dans ../labels -> le modele aura reellement des personnes a detecter/tracker.
    labels_dir = split_dir.parent / "labels"
    with_client = []
    if labels_dir.exists():
        for p in files:
            lab = labels_dir / (p.stem + ".txt")
            if lab.exists() and any(l.split()[:1] == ["0"] for l in lab.read_text().splitlines() if l.strip()):
                with_client.append(p)
    pool = with_client if len(with_client) >= min(n, 5) else files
    if n >= len(pool):
        return pool
    stride = len(pool) / n
    picked = [pool[int(i * stride)] for i in range(n)]
    random.Random(seed).shuffle(picked)  # ordre varie, melange deterministe
    return picked


def make_video(images, out: Path, fps: float = 5.0, hold: int = 5, size=(1280, 720)) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, fps, size)
    if not writer.isOpened():
        raise SystemExit(f"Impossible de creer la video: {out} (codec mp4v indisponible ?)")
    written = 0
    for img_path in images:
        img = cv2.imread(str(img_path))
        if img is None:
            print(f"  image illisible, ignoree: {img_path.name}")
            continue
        img = cv2.resize(img, size)
        for _ in range(max(1, hold)):
            writer.write(img)
            written += 1
    writer.release()
    return written


def build_parser():
    p = argparse.ArgumentParser(description="Video de test reelle depuis dataset_v2")
    p.add_argument("--dataset", default=str(DEFAULT_DATASET), help="racine dataset_v2")
    p.add_argument("--split", default="test", choices=["train", "valid", "test"])
    p.add_argument("--n", type=int, default=30, help="nombre d'images retenues")
    p.add_argument("--fps", type=float, default=5.0)
    p.add_argument("--hold", type=int, default=5, help="frames affichees par image")
    p.add_argument("--out", default=str(ROOT / "data" / "test_restaurant.mp4"))
    return p


def main():
    args = build_parser().parse_args()
    split_dir = Path(args.dataset) / args.split / "images"
    images = pick_images(split_dir, args.n)
    out = Path(args.out)
    frames = make_video(images, out, fps=args.fps, hold=args.hold)
    dur = frames / args.fps if args.fps else 0
    print(f"Video creee: {out.resolve()}")
    print(f"  {len(images)} images reelles ({args.split}) x {args.hold} frames @ {args.fps} fps")
    print(f"  {frames} frames, {dur:.1f} s, {out.stat().st_size/1024:.0f} Ko")
    print("  Sources:", ", ".join(p.name for p in images[:5]), "...")


if __name__ == "__main__":
    main()
