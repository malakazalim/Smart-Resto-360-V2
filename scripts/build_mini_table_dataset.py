import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT.parent / "dataset_v2"
OUT = ROOT / "data" / "mini_table_dataset"
EXTS = {".jpg", ".jpeg", ".png"}


def collect(split):
    table = []
    client = []
    for img in sorted((SOURCE / split / "images").iterdir()):
        if not img.is_file() or img.suffix.lower() not in EXTS:
            continue
        label = SOURCE / split / "labels" / f"{img.stem}.txt"
        if not label.exists():
            continue
        ids = []
        for line in label.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = line.split()
            if parts:
                try:
                    ids.append(int(parts[0]))
                except ValueError:
                    pass
        if any(cls in (2, 3, 4) for cls in ids):
            table.append((img, label))
        elif 0 in ids:
            client.append((img, label))
    return table, client


def main():
    rng = random.Random(42)
    for split, n_table, n_client in [("train", 300, 80), ("valid", 60, 20)]:
        table, client = collect(split)
        rng.shuffle(table)
        rng.shuffle(client)
        picked = table[:n_table] + client[:n_client]
        image_dir = OUT / split / "images"
        label_dir = OUT / split / "labels"
        image_dir.mkdir(parents=True, exist_ok=True)
        label_dir.mkdir(parents=True, exist_ok=True)
        for i, (img, label) in enumerate(picked):
            stem = f"{split}_{i:05d}"
            shutil.copy2(img, image_dir / f"{stem}{img.suffix.lower()}")
            shutil.copy2(label, label_dir / f"{stem}.txt")
        print(f"{split}: table_dispo={len(table)} client_dispo={len(client)} copies={len(picked)}")


if __name__ == "__main__":
    main()
