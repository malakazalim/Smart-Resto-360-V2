# Reprise entraînement YOLO11n v2 5 classes (Kaggle)

## Contexte
- **Projet** : Smart Resto 360 (PFA).
- **Baseline v1 (terminée)** : `yolo11n_v1`, dataset `restaurant.v1i.yolov11`, 2 classes (`client`, `serveur`). Métriques test: mAP50 0.865, mAP50-95 0.392, P 0.864, R 0.852. Livrable: `yolo11n_v1_baseline_livrables`.
- **En cours (v2)** : `yolo11n_v2_5cls`, dataset `dataset_v2_kaggle.zip`, 5 classes: `client, serveur, table_vide, table_occupee, table_a_debarrasser`.
- **Raison migration** : quota GPU Colab atteint; CPU trop lent. Reprise sur Kaggle.

## Données / fichiers
- `dataset_v2.zip` local (673 Mo) contient des backslashes `\` interdits par Kaggle. **Ne pas utiliser pour Kaggle**.
- Utiliser `dataset_v2_kaggle.zip` (712 Mo, 24791 entrées, 0 backslash, `data.yaml` présent).
- Checkpoint reprise: `last.pt` + `args.yaml` depuis `MyDrive/smart_resto_runs/yolo11n_v2_5cls/weights/` (et `args.yaml` du run).

## Inputs Kaggle à attacher (Add Input)
1. Dataset avec `dataset_v2_kaggle.zip` (nom suggéré: `smart-resto-360-dataset-v2-5cls-kaggle`).
2. Dataset avec `last.pt` + `args.yaml` (nom suggéré: `smart-resto-360-yolo11n-v2-5cls-resume-checkpoint`).

**Important** : uploader un dataset sur Kaggle ne suffit pas; il faut l’ajouter au notebook. Vérifier avec `!ls -R /kaggle/input`.

## Exécution recommandée
- Éviter l’interactif si la page lag: **Save Version > Save & Run All (Commit)**, Accelerator **GPU T4**.
- `/kaggle/working` est perdu si non sauvegardé: récupérer `best.pt`/zip dans l’onglet Output ou sauvegarder version.

## Cellule 1 — Vérifier GPU
```python
!nvidia-smi
```

## Cellule 2 — Installation / imports
```python
!pip install -q ultralytics
import glob, json, shutil, yaml
from pathlib import Path
from datetime import datetime
from ultralytics import YOLO
import ultralytics
ultralytics.checks()
```

## Cellule 3 — Détecter les fichiers Kaggle
```python
import glob
from pathlib import Path

def find_one(patterns, label):
    for pattern in patterns:
        matches = sorted(glob.glob(pattern, recursive=True))
        if matches:
            return Path(matches[0])
    raise FileNotFoundError(
        f"{label} introuvable. Vérifie Add Input.\n"
        f"Contenu /kaggle/input:\n" + "\n".join(sorted(glob.glob('/kaggle/input/**/*', recursive=True))[:40])
    )

DATASET_ZIP = find_one(
    ['/kaggle/input/**/dataset_v2_kaggle.zip', '/kaggle/input/**/*dataset_v2*.zip', '/kaggle/input/**/*.zip'],
    'dataset_v2_kaggle.zip'
)
LAST_SRC = find_one(['/kaggle/input/**/last.pt'], 'last.pt')

args_near = list(LAST_SRC.parent.glob('args.yaml')) + list(LAST_SRC.parent.parent.glob('args.yaml'))
ARGS_SRC = args_near[0] if args_near else None
if ARGS_SRC is None:
    args_matches = sorted(glob.glob('/kaggle/input/**/args.yaml', recursive=True))
    ARGS_SRC = Path(args_matches[0]) if args_matches else None

RUN_DIR = Path('/kaggle/working/smart_resto_runs')
RUN_NAME = 'yolo11n_v2_5cls'
RUN_PATH = RUN_DIR / RUN_NAME

print('DATASET_ZIP:', DATASET_ZIP)
print('LAST_SRC   :', LAST_SRC)
print('ARGS_SRC   :', ARGS_SRC)
print('RUN_PATH   :', RUN_PATH)
```

## Cellule 4 — Dézipper dataset + corriger data.yaml
```python
import glob, yaml
from pathlib import Path

!rm -rf /kaggle/working/dataset && mkdir -p /kaggle/working/dataset
!unzip -q "{DATASET_ZIP}" -d /kaggle/working/dataset

candidates = glob.glob('/kaggle/working/dataset/**/data.yaml', recursive=True)
assert candidates, f"data.yaml introuvable. Contenu: {glob.glob('/kaggle/working/dataset/*')[:20]}"
DATA_YAML = Path(candidates[0])
ROOT = DATA_YAML.parent

cfg = yaml.safe_load(DATA_YAML.read_text(encoding='utf-8'))
cfg['path'] = str(ROOT)
cfg['train'] = 'train/images'
cfg['val'] = 'valid/images'
cfg['test'] = 'test/images'
DATA_YAML.write_text(yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True), encoding='utf-8')

print('DATA_YAML:', DATA_YAML)
print(DATA_YAML.read_text(encoding='utf-8'))
```

## Cellule 5 — Préparer la reprise
```python
import shutil, yaml
from pathlib import Path

WEIGHTS_DIR = RUN_PATH / 'weights'
WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(LAST_SRC, WEIGHTS_DIR / 'last.pt')
print('copied last.pt ->', WEIGHTS_DIR / 'last.pt')

RESUME_READY = False
if ARGS_SRC and Path(ARGS_SRC).exists():
    args = yaml.safe_load(Path(ARGS_SRC).read_text(encoding='utf-8'))
    args['data'] = str(DATA_YAML)
    args['project'] = str(RUN_DIR)
    args['name'] = RUN_NAME
    args['model'] = str(WEIGHTS_DIR / 'last.pt')
    args['save_dir'] = str(RUN_PATH)
    args['resume'] = True
    (RUN_PATH / 'args.yaml').write_text(
        yaml.safe_dump(args, sort_keys=False, allow_unicode=True), encoding='utf-8'
    )
    RESUME_READY = True
    print('args.yaml prêt pour resume=True')
else:
    print('WARNING: args.yaml absent -> reprise exacte impossible, fallback depuis last.pt')
```

## Cellule 6 — Reprendre l’entraînement
```python
from ultralytics import YOLO

if RESUME_READY:
    model = YOLO(str(RUN_PATH / 'weights' / 'last.pt'))
    model.train(resume=True)
else:
    RUN_NAME = 'yolo11n_v2_5cls_resume'
    RUN_PATH = RUN_DIR / RUN_NAME
    model = YOLO(str(LAST_SRC))
    model.train(
        data=str(DATA_YAML),
        epochs=100,
        imgsz=640,
        batch=16,
        patience=30,
        project=str(RUN_DIR),
        name=RUN_NAME,
        exist_ok=True,
    )
print('RUN_PATH:', RUN_PATH)
```

## Cellule 7 — Évaluation test
```python
import json, glob
from pathlib import Path
from datetime import datetime
from ultralytics import YOLO

BEST = RUN_PATH / 'weights' / 'best.pt'
EXPORT_DIR = RUN_DIR / f'{RUN_NAME}_baseline_livrables'
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
assert BEST.exists(), f"best.pt introuvable: {BEST}"

if 'DATA_YAML' not in globals():
    DATA_YAML = Path(glob.glob('/kaggle/working/dataset/**/data.yaml', recursive=True)[0])

model = YOLO(str(BEST))
metrics = model.val(
    data=str(DATA_YAML),
    split='test',
    imgsz=640,
    batch=16,
    project=str(EXPORT_DIR),
    name='test_eval',
    exist_ok=True,
    plots=True,
    save_json=True,
)

test_summary = {
    'run': str(RUN_PATH),
    'best_pt': str(BEST),
    'data_yaml': str(DATA_YAML),
    'split': 'test',
    'map50': float(metrics.box.map50),
    'map50_95': float(metrics.box.map),
    'precision': float(metrics.box.mp),
    'recall': float(metrics.box.mr),
    'timestamp': datetime.now().isoformat(),
}
print(json.dumps(test_summary, indent=2))
(Path(EXPORT_DIR) / 'test_metrics_summary.json').write_text(
    json.dumps(test_summary, indent=2), encoding='utf-8'
)
```

## Cellule 8 — Packaging livrables
```python
import shutil, glob
from pathlib import Path

dest_train = EXPORT_DIR / 'training_artifacts'
dest_train.mkdir(parents=True, exist_ok=True)

train_artifacts = [
    'weights/best.pt', 'weights/last.pt', 'results.csv', 'args.yaml',
    'results.png', 'confusion_matrix.png', 'confusion_matrix_normalized.png',
    'BoxF1_curve.png', 'BoxP_curve.png', 'BoxR_curve.png', 'BoxPR_curve.png',
    'labels.jpg', 'labels_correlogram.jpg', 'train_batch0.jpg', 'val_batch0_pred.jpg'
]
for rel in train_artifacts:
    src = RUN_PATH / rel
    if src.exists():
        shutil.copy2(src, dest_train / src.name)
        print('copied', src.name)

if 'DATA_YAML' in globals() and Path(DATA_YAML).exists():
    shutil.copy2(DATA_YAML, EXPORT_DIR / 'data_used.yaml')

zip_path = shutil.make_archive(str(RUN_DIR / f'{RUN_NAME}_baseline_livrables'), 'zip', root_dir=str(EXPORT_DIR))
print('ZIP LIVRABLE:', zip_path)
```

## Cellule 9 — Vérification finale
```python
from pathlib import Path

print('=== Livrables ===')
for p in sorted(EXPORT_DIR.rglob('*')):
    if p.is_file():
        print(f'{p.stat().st_size/(1024*1024):8.2f} MB  {p.relative_to(EXPORT_DIR)}')

required = [EXPORT_DIR / 'training_artifacts' / 'best.pt', EXPORT_DIR / 'test_metrics_summary.json']
missing = [str(p) for p in required if not p.exists()]
assert not missing, f'Manquants: {missing}'
print('\nOK - baseline v2 prête:', EXPORT_DIR)
```
