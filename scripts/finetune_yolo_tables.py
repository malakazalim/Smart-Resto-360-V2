import argparse
import os
import random
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = ROOT.parent / "dataset_v2"
DEFAULT_MODEL = Path(os.getenv("YOLO_MODEL", str(ROOT.parent / "last.pt")))
NAMES = ["client", "serveur", "table_vide", "table_occupee", "table_a_debarrasser"]
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _read_labels(path):
    counts = Counter()
    if not path.exists():
        return counts
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if not parts:
            continue
        try:
            cls = int(parts[0])
        except ValueError:
            continue
        if 0 <= cls < len(NAMES):
            counts[cls] += 1
    return counts


def _prepare_extra(args):
    images_dir = Path(args.extra_images).resolve()
    labels_dir = Path(args.extra_labels).resolve() if args.extra_labels else images_dir
    if not images_dir.exists():
        raise SystemExit(f"Dossier images introuvable: {images_dir}")

    images = sorted(
        p for p in images_dir.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXT
    )
    pairs = []
    counts = Counter()
    for img in images:
        lab = labels_dir / f"{img.stem}.txt"
        if not lab.exists():
            print(f"  sans label, ignoree: {img.name}")
            continue
        label_counts = _read_labels(lab)
        if not label_counts:
            print(f"  label vide, ignoree: {img.name}")
            continue
        counts.update(label_counts)
        pairs.append((img, lab))

    if not pairs:
        raise SystemExit(f"Aucune image annote trouvee dans {images_dir} / {labels_dir}")

    random.Random(args.seed).shuffle(pairs)
    n_val = max(1, int(len(pairs) * args.val_ratio)) if len(pairs) > 1 else 0
    unique_train = pairs[n_val:]
    train_items = [pair for pair in unique_train for _ in range(max(1, args.repeat))]
    splits = {"train": train_items, "valid": pairs[:n_val]}
    out = Path(args.work_dir).resolve()

    for split, items in splits.items():
        img_dir = out / split / "images"
        lab_dir = out / split / "labels"
        img_dir.mkdir(parents=True, exist_ok=True)
        lab_dir.mkdir(parents=True, exist_ok=True)
        for i, (img, lab) in enumerate(items):
            stem = f"webcam24_{i:05d}"
            shutil.copy2(img, img_dir / f"{stem}{img.suffix.lower()}")
            shutil.copy2(lab, lab_dir / f"{stem}.txt")

    print(f"Images webcam24 ajoutees: {len(pairs)} uniques "
          f"(train {len(splits['train'])} apres repetition x{max(1, args.repeat)}, "
          f"val {len(splits['valid'])})")
    print("Annot webcam24: " + ", ".join(f"{NAMES[k]}={v}" for k, v in sorted(counts.items())))
    return out / "train" / "images", out / "valid" / "images"


def _write_dataset_yaml(path, train_dirs, val_dirs):
    def block(dirs):
        return "\n".join(f"  - {d.as_posix()}" for d in dirs)

    content = (
        f"path: {ROOT.as_posix()}\n"
        f"train:\n{block(train_dirs)}\n"
        f"val:\n{block(val_dirs)}\n"
        f"nc: {len(NAMES)}\n"
        f"names: {NAMES}\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build_parser():
    p = argparse.ArgumentParser(description="Fine-tuning YOLO pour detecter tables et etats")
    p.add_argument("--dataset", default=str(DEFAULT_DATASET), help="racine dataset_v2")
    p.add_argument("--model", default=str(DEFAULT_MODEL), help="modele de depart (.pt)")
    p.add_argument("--extra-images", default=None,
                   help="dossier d'images annotees de la camera cible")
    p.add_argument("--extra-labels", default=None,
                   help="dossier des labels .txt (defaut: meme dossier que les images)")
    p.add_argument("--work-dir", default=str(ROOT / "data" / "webcam24_dataset"),
                   help="ou copier les images camera cible")
    p.add_argument("--yaml-out", default=str(ROOT / "data" / "finetune_dataset.yaml"))
    p.add_argument("--out", default=str(ROOT / "data" / "yolo_tables_finetuned.pt"))
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", default="", help="ex: 0, cpu ; vide = auto")
    p.add_argument("--name", default="yolo_tables_finetuned")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--val-ratio", type=float, default=0.2)
    p.add_argument("--repeat", type=int, default=1,
                   help="dupliquer chaque image annote N fois dans le train (utile si tu n'en as que 5)")
    p.add_argument("--patience", type=int, default=10)
    p.add_argument("--prepare-only", action="store_true",
                   help="preparer le dataset sans lancer l'entrainement")
    return p


def main():
    args = build_parser().parse_args()
    dataset = Path(args.dataset).resolve()
    model_path = Path(args.model).resolve()
    if not dataset.exists():
        raise SystemExit(f"Dataset introuvable: {dataset}")
    if not model_path.exists():
        raise SystemExit(f"Modele introuvable: {model_path}")

    train_dirs = [dataset / "train" / "images"]
    val_dirs = [dataset / "valid" / "images"]
    if args.extra_images:
        extra_train, extra_val = _prepare_extra(args)
        train_dirs.append(extra_train)
        val_dirs.append(extra_val)

    yaml_path = Path(args.yaml_out).resolve()
    _write_dataset_yaml(yaml_path, train_dirs, val_dirs)
    print(f"Dataset fine-tuning -> {yaml_path}")
    if args.prepare_only:
        return

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("ultralytics non installe: pip install -r requirements.txt") from exc

    model = YOLO(str(model_path))
    kwargs = {
        "data": str(yaml_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "name": args.name,
        "project": str(ROOT / "smart_resto_runs"),
        "exist_ok": True,
        "seed": args.seed,
        "patience": args.patience,
        "cos_lr": True,
    }
    if args.device:
        kwargs["device"] = args.device

    model.train(**kwargs)
    best = Path(getattr(getattr(model, "trainer", None), "best", "") or "")
    if not best.exists():
        best = ROOT / "smart_resto_runs" / args.name / "weights" / "best.pt"
    if best.exists():
        out = Path(args.out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best, out)
        print(f"Modele fine-tune -> {out}")
    else:
        print(f"Entrainement termine mais best.pt introuvable (cherche sous {ROOT / 'smart_resto_runs' / args.name})")


if __name__ == "__main__":
    main()
