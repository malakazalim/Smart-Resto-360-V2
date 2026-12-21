# Notes de soutenance — 22/12/2026

## Scénario (8 min)
1. Ouvrir http://127.0.0.1:8501.
2. « Test flux vidéo réel » → « Reglages SOUTENANCE (modele fine-tune · YOLO direct · confiance 0,15) ».
3. Importer `data/webcam24_soutenance.mp4` → Lancer l'analyse (~33 s CPU).
4. Montrer : 7 cadres T1-T7, boîtes client + ID ByteTrack, états, alertes, timeline en secondes.
5. Télécharger vidéo annotée + events.jsonl.
6. Refaire avec `data/image.png`. URL live si réseau OK, sinon vidéo locale.
7. `python -m pytest -q` → 10 passed.

## Explication 1 minute (à retenir)
« Nous avons spécialisé YOLO11n sur la caméra de soutenance : c'est le fine-tuning. Les 7 tables sont calibrées par des zones, donc même si le modèle ne détecte pas les 7 tables seules, l'état est complété par les clients présents dans chaque zone. Le seuil est baissé à 0,15 pour cette vue. On passe du flux vidéo aux événements Bronze, puis au Medallion et au dashboard avec alertes. »

## Chiffres à citer
- YOLO test : mAP50 0,872 · P 0,845 · R 0,828 · mAP50-95 0,534 (1 070 images).
- Soutenance : 60 frames lues / 12 analysées · 207 clients · 74 table_occupee · 84 events · T1-T7.
- CCTV réelle : 105 clients · 110 occupés + 29 à débarrasser après calibration.
- ML : 565 échantillons · accuracy 0.8992 · F1 0.8.
- Tests : 10/10.

## Limites à dire honnêtement
- YOLO direct ne donne pas toujours 7/7 détections table_* : zones + logique clients prennent le relais.
- Serveur peu détecté en zone sombre.
- E2E Docker Kafka/MongoDB bloquée par WSL I/O ; mode dégradé JSON fonctionnel.
- ML = nowcasting, pas prévision J+1 (historique multi-jours manquant).

## Plan B
- Live : https://webcamera24.com/camera/japan/marunuma-kogen-restaurant-plateau/
- Si DNS/YouTube échoue : `data/webcam24_soutenance.mp4`.
- Ne pas utiliser `yolo5cls_soutenance2` (régression table_occupee).
