# REPRISE DEMAIN — Smart Resto 360

Date de reprise : 18/12/2026. Échéance finale : dans 6 jours.

## 1. État réel du projet

Le projet a été modifié. Ce n’est pas « rien changé » : les éléments ci-dessous existent et sont vérifiables.

### Interface Streamlit

- Lancement :
  ```powershell
  cd "D:\Bureau\PFA_S9\smart_resto_360"
  python -m streamlit run src/dashboard.py --server.headless true --server.port 8501
  ```
- URL : http://127.0.0.1:8501
- Dernier test : HTTP 200.

Boutons ajoutés dans `src/dashboard.py` :

- `Reglages SOUTENANCE (modele fine-tune · YOLO direct · confiance 0,15)` :
  - modèle : `data/yolo_tables_finetuned.pt` ;
  - profil tables : `webcam24` si `data/zones_webcam24.json` existe ;
  - confiance : `0,15` ;
  - source des états : `YOLO direct (classes table_*)` ;
  - mode : `Demo courte`.
- `Utiliser le modele fine-tune` dans l’expander `Modele YOLO`.
- Radio `Source des etats tables` :
  - `Logique (clients + zones)` ;
  - `YOLO direct (classes table_*)`.
- Le modèle fine-tuné est désormais le modèle par défaut si le fichier existe.

### Modèle fine-tuné

- Bon modèle à utiliser : `data/yolo_tables_finetuned.pt`.
- Il provient de :
  `smart_resto_runs/yolo5cls_soutenance/weights/best.pt`.
- Commande de restauration si besoin :
  ```powershell
  cd "D:\Bureau\PFA_S9\smart_resto_360"
  Copy-Item -LiteralPath "smart_resto_runs\yolo5cls_soutenance\weights\best.pt" -Destination "data\yolo_tables_finetuned.pt" -Force
  ```
- ⚠️ Ne pas reprendre `smart_resto_runs/yolo5cls_soutenance2/...` : le 2ᵉ entraînement à 480 px a fait régresser `table_occupee`. Le bon est le 1ᵉʳ à 640 px.

### Zones calibrées

- Fichier : `data/zones_webcam24.json`.
- 7 tables : `T1` à `T7`.
- Référence : `1920x1080`.
- Ces zones garantissent que les 7 cadres de tables sont toujours visibles, même si YOLO ne sort pas encore 7 détections `table_*`.

### Scripts ajoutés

- `scripts/finetune_yolo_tables.py` : fine-tuning YOLO 5 classes, avec `--repeat`, `--prepare-only`, `--device`, etc.
- `scripts/make_webcam24_table_labels.py` : génère des pseudo-labels `table_*` à partir des zones + détections clients.
- `scripts/build_mini_table_dataset.py` : construit un petit dataset (380 train + 80 valid) à partir de `dataset_v2`.

### Données générées

- `data/webcam24_images/` : 15 images pseudo-annotées (3 photos x 5 variantes).
- `data/webcam24_labels/` : labels correspondants.
- `data/webcam24_pseudo_*.jpg` : aperçus pour contrôle visuel.
- `data/webcam24_soutenance.mp4` : vidéo locale de secours, 60 frames.
- `data/webcam24_soutenance_annotee.mp4` : vidéo annotée de secours.
- `data/soutenance_events.jsonl` : events de test.

### Photos fournies

- `data/image.png` : 16 clients détectés, 0 table avec l’ancien modèle.
- `data/Capture d’écran 2026-12-17 035532.png` : 20 clients détectés, 0 table avec l’ancien modèle.
- `data/webcam24_test.jpg.png` : 10 clients détectés, 0 table avec l’ancien modèle.

Après fine-tuning, le modèle détecte des `table_occupee` sur ces images, mais pas encore 7/7. La stratégie finale doit donc rester : **zones visibles + YOLO direct quand disponible + logique clients sinon**.

### Live

- URL à coller dans `URL ou flux` :
  ```text
  https://webcamera24.com/camera/japan/marunuma-kogen-restaurant-plateau/
  ```
- Alias : `https://www.youtube.com/watch?v=Xd5ssXY_BVA`.
- Le dashboard convertit automatiquement via `yt-dlp`.
- Dernier test : `resolve_ok`, `open_ok=True`, `fps=30`.
- Le DNS a échoué une fois ; prévoir la vidéo locale de secours pour la soutenance.

### Tests

- `python -m pytest -q` → `10 passed`.
- `python -m py_compile ...` → OK.

## 2. Ce qu’il faut comprendre

Le fine-tuner s’applique à **toutes les sources** dans l’interface :

- vidéo importée ;
- image importée ;
- URL YouTube / webcamera24 ;
- webcam.

Ce qui est caméra-spécifique, ce sont les **zones** (`zones_webcam24.json`), pas le modèle. Le bouton `Reglages SOUTENANCE` force ces zones.

Objectif soutenance : ne pas « rater une table ». Aujourd’hui, l’interface affiche toujours les 7 zones calibrées. Même si YOLO ne détecte qu’une partie des tables, les états sont complétés par les clients dans les zones. C’est plus fiable que de compter uniquement sur les détections `table_*`.

## 3. Plan sur 6 jours

### Jour 1 — demain : vérifier et figer le scénario

1. Lancer l’interface.
2. Cliquer sur `Reglages SOUTENANCE`.
3. Tester dans cet ordre :
   - uploader `data/webcam24_soutenance.mp4` ;
   - uploader `data/image.png` ;
   - uploader `data/Capture d’écran 2026-12-17 035532.png` ;
   - tester l’URL live si le réseau fonctionne.
4. Vérifier visuellement : 7 cadres de tables toujours présents, clients détectés, états cohérents.
5. Prendre 3 captures : une photo, la vidéo locale, le live.
6. Si tout est bon, ne plus toucher au modèle.

### Jour 2 — améliorer les tables manquantes

Option A, recommandée si temps :

1. Annoter proprement 20 à 30 frames de cette caméra avec les 5 classes.
2. Les mettre dans `data/webcam24_images` / `data/webcam24_labels`.
3. Réentraîner depuis le bon modèle :
   ```powershell
   python -m scripts.finetune_yolo_tables --model data/yolo_tables_finetuned.pt --dataset data/mini_table_dataset --extra-images data/webcam24_images --extra-labels data/webcam24_labels --repeat 2 --epochs 3 --imgsz 640 --batch 8 --device cpu --name yolo5cls_jour2 --out data/yolo_tables_finetuned.pt
   ```
4. Comparer avec l’ancien modèle. Si régression, restaurer avec la commande de la section 1.

Option B, si pas de temps : garder le modèle actuel + zones. C’est déjà présentable.

### Jour 3 — finaliser analytics

1. Vérifier Table Status, Alerts, Wait times, Activity avec `data/soutenance_events.jsonl`.
2. Lancer le Medallion si besoin :
   ```powershell
   python -m src.spark_medallion --bronze data/soutenance_events.jsonl
   ```
3. Vérifier que les KPIs ne sont pas vides.
4. Corriger seulement les incohérences visibles.

### Jour 4 — présentation

1. Préparer 6 slides maximum :
   - problème ;
   - architecture ;
   - détection YOLO + tracking ;
   - zones calibrées ;
   - dashboard / KPIs ;
   - résultats + limites.
2. Utiliser les captures du Jour 1.
3. Expliquer le fine-tuning simplement : « spécialisation du modèle sur la caméra de soutenance ».

### Jour 5 — répétition

1. Répéter le scénario complet avec la vidéo locale.
2. Prévoir un plan B : vidéo locale si le live ne charge pas.
3. Vérifier que les boutons `Reglages SOUTENANCE` et `Utiliser le modele fine-tune` fonctionnent.
4. Chronométrer la démo.

### Jour 6 — gel final

1. Ne plus modifier le modèle.
2. Relancer `python -m pytest -q`.
3. Vérifier HTTP 200 sur http://127.0.0.1:8501.
4. Garder ouverts : dashboard + vidéo locale + fichier de reprise.
5. Faire une dernière sauvegarde de `data/yolo_tables_finetuned.pt` et `data/zones_webcam24.json`.

## 4. Commandes utiles

```powershell
cd "D:\Bureau\PFA_S9\smart_resto_360"

python -m streamlit run src/dashboard.py --server.headless true --server.port 8501
python -m pytest -q

python -m scripts.make_webcam24_table_labels --variants 5
python -m scripts.build_mini_table_dataset
python -m scripts.finetune_yolo_tables --prepare-only

python -m src.inference_rtsp --source data/webcam24_soutenance.mp4 --model data/yolo_tables_finetuned.pt --out data/soutenance_events.jsonl --conf 0.15 --sample-fps 1.0 --min-dwell 10 --grace 3 --tables-profile webcam24 --state-source yolo --save-video data/webcam24_soutenance_annotee.mp4
```

## 5. Risques connus

- YOLO direct ne détecte pas encore toutes les tables seules sur chaque frame.
- Les zones sont calibrées à partir du profil `cctv_resto` ; si la vue réelle diffère, il faut recalibrer avec :
  ```powershell
  python -m scripts.calibrate_zones --image data/webcam24_test.jpg.png --name webcam24
  ```
- Le live dépend du DNS/YouTube. Toujours avoir `data/webcam24_soutenance.mp4` prêt.
- Le 2ᵉ fine-tuning fait régresser les tables occupées : ne pas l’utiliser.

## 6. Priorité unique

Ne pas chercher la perfection du modèle. La priorité est une démo stable : **7 tables visibles, clients détectés, états cohérents, dashboard qui répond**. Le projet est déjà dans cet état.
