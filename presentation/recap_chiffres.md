# Smart Resto 360 — Recap chiffres pour la presentation (15/12/2026)

## Modele YOLO11n v2 (test)
- Global: Precision 0,845 · Rappel 0,828 · mAP50 0,872 · mAP50-95 0,534 (1 070 images, 8 456 instances)
- Par classe (mAP50): client 0,911 · serveur 0,899 · table_vide 0,904 · table_occupee 0,911 · table_a_debarrasser 0,735

## Test video CCTV reelle (59 s, 848x480, camera fixe plongeante)
- Detections clients: 105 (60 frames echantillonnees a 1 fps)
- Avant calibration des polygones: 0 evenement "table occupee" (detections non attribuees)
- Apres profil cctv_resto: 110 evenements occupes + 29 a_debarrasser (tables 1/2/4)
- Inference CPU: ~5,6 fps (~179 ms/frame)
- Fichiers: data/cctv_annotee.mp4 · data/cctv_events.jsonl

## ML recalib re sur evenements reels
- Source: 565 echantillons de 3 sessions video reelles (CCTV 59 s, restaurant distant, gros plan cafe)
- Holdout temporel session CCTV: accuracy 0.8992 · F1 0.8 (baseline persistance 0.8739)
- Validation croisee groupes (session,table): accuracy 0.8796 · F1 0.4848
- Limites: 1 seule session avec tables occupees ; pas encore d'historique multi-jours pour prediction J+1
- Resultats complets: presentation/ml_reel_resultats.json

## Commandes de demo
```
cd D:\Bureau\PFA_S9\smart_resto_360
python -m streamlit run src/dashboard.py --server.port 8501
```
Interface: source "Fichier MP4 importe" → video CCTV → bouton "Reglages recommandes CCTV" → Lancer l'analyse video.

## Reste a finaliser (a dire honnetement)
- E2E reel Kafka + MongoDB (Docker WSL en reparation ; mode degrade JSON/Mongo-mock fonctionnel)
- Historique multi-jours pour ML horaire J+1 (src/ml_predict.py entraine aujourd'hui sur Gold mock)
- Rapport PFA + slides finales (cette mini-presentation sert de base)
