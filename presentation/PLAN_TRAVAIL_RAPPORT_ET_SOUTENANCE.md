# Plan de travail — Rapport PFA (≥ 50 p.) et soutenance — Smart Resto 360 V2

Date : 21/12/2026 · PFA IADB 5e année 2026/2027 · Malak AZALIM & Mouad RAJI · Encadrant : Nadir YOUNESS

## 0. Point important sur ta vidéo `sample video.mp4`

Test réel effectué ce soir avec `data/yolo_tables_finetuned.pt`, confiance 0,15, profil `webcam24`, 30 frames analysées :

| Fichier | Frames lues / analysées | Temps | Détections | Événements | États |
|---|---|---|---|---|---|
| `sample video.mp4` (Téléchargements) | 725 / 30 | 14,4 s (~334 ms/frame) | 130 clients, **0 `table_*`** | 210 | 78 occupés, 132 vides, T1–T7 |
| `data/webcam24_soutenance.mp4` | 60 / 12 | 32,8 s (~2 434 ms/frame) | 258 clients, 31 `table_occupee` | 84 | 74 occupés, 10 vides, T1–T7 |

Ce que ça veut dire pour l’encadrant :
- `sample video.mp4` **prouve la flexibilité de la source** (n'importe quel MP4 entre dans le pipeline) et le débit, mais **pas la validité de la logique table** : les polygones `webcam24` ont été calibrés sur la webcam de soutenance, pas sur cette vidéo. Présentée comme preuve principale, elle serait un artefact de calibration.
- **Décision recommandée** : démo principale = `data/webcam24_soutenance.mp4` (source et zones appariées). `sample video.mp4` = deuxième démo, présentée explicitement comme « test de généricité de la source, zones non recalibrées ».
- Si tu veux absolument en faire la preuve principale, recalibre d’abord les zones sur une image de cette vidéo :
  `python -m scripts.calibrate_zones --image <image_extraite> --name sample` puis sélectionne le profil `sample`.
- Ne passe **jamais** cette vidéo sous le profil `webcam24` en disant que les tables sont « détectées » : les tables viennent de la logique clients + zones, pas de YOLO.

---

## 1. Les 5 preuves exigées → où les trouver dans le projet

| Preuve demandée | Ce qu’il faut écrire / montrer | Fichiers ou commandes |
|---|---|---|
| **1. Provenance des données** | Origine des 7 datasets sources (Roboflow/Kaggle), fusion dans `dataset_v2`, effectifs 8 935 / 2 390 / 1 070 ; photos et vidéos fournies ; URLs publiques testées ; **licences et droits à vérifier et à documenter** (ne pas inventer) | `build_dataset_v2.py`, zips à la racine, `dataset_v2/data.yaml`, `data/webcam24_images/`, `REPRISE_DEMAIN.md` §1 |
| **2. Protocole de test sans fuite** | Split train/val/test figé ; YOLO évalué sur `test` jamais vu à l’entraînement ; ML : holdout temporel (début → fin de vidéo) + GroupKFold par `(session, table)` ; sessions vidéo distinctes ; préciser que les pseudo-labels webcam24 sont générés à partir des zones, pas du split test | `args.yaml`, `notebooks/01_train_yolo_colab.ipynb`, `scripts/recalibrate_ml_real.py`, `presentation/ml_reel_resultats.json` |
| **3. Baseline claire** | V1 (MP4, sans tracking) vs V2 (flux + tracking) ; YOLO11n v2 = baseline détection ; persistance = baseline ML ; comparaison avant/après calibration des polygones (0 → 110 tables occupées) | `presentation/recap_chiffres.md`, `scripts/avancement.txt` §12 et §15 |
| **4. Métriques pertinentes** | Détection : précision, rappel, mAP50, mAP50-95 **par classe** ; streaming : événements/s, ms/frame, fps ; ML : accuracy/F1 contre persistance ; dashboard : KPIs métier | `smart_resto_runs/yolo5cls_soutenance2/results.csv`, `presentation/charts/*.png`, `data/*_events.jsonl`, mesures du §0 ci-dessus |
| **5. Analyse des erreurs** | `table_a_debarrasser` = 0,735 mAP50 (242 instances) ; serveur peu détecté en zone sombre ; seuil > 0,75 → 0 détection ; polygones non calibrés → 0 occupé ; GroupKFold F1 = 0,485 ; E2E Docker/Kafka bloquée ; bug DOM React corrigé | `scripts/avancement.txt` §12/§14, `presentation/confiance_optimale.json`, commit `b56ebe9` |

Règle à respecter partout : **distinguer « réalisé » / « en cours » / « envisagé »**. Aucun chiffre inventé, aucun remplissage artificiel pour atteindre 50 pages.

---

## 2. Plan du rapport, chapitre par chapitre (objectif ≥ 50 pages de contenu)

Légende : **PT** = points à traiter · **FIG/TAB** = figures et tableaux à insérer · **PREUVE** = fichier source.

### Pages préliminaires — 5 à 8 pages (hors décompte)
- Page de garde institutionnelle (EMSI, 5e année IADB, 2026/2027, binôme, encadrant).
- Résumé français + mots-clés (150–200 mots) ; abstract anglais + keywords.
- Table des matières, liste des figures, liste des tableaux, liste des abréviations (YOLO, ByteTrack, RTSP, Kafka, Spark, MongoDB, Medallion, mAP, F1, EDA, CRISP-DM).
- **PT** : le résumé doit annoncer le résultat vérifiable, pas le concept : « pipeline V2 livré, YOLO mAP50 0,872, 10 tests, démo sur source vidéo réelle ».

### Introduction générale — 2 à 3 pages
- **PT** : contexte restauration & rotation des tables ; problématique (`Comment transformer un flux CCTV en décisions métier vérifiables ?`) ; objectifs (5 classes, tracking, Bronze→Gold, alertes, ML, dashboard) ; démarche (S1→S8) ; contributions réelles ; annonce du plan.
- **PREUVE** : `Cahier des Charges PFA V2.pdf`, `nouveau.cahiercharges.txt`.

### Chapitre 1 — Contexte, problématique et cahier des charges — 4 à 5 p.
- **1.1** Contexte et domaine : salle de restaurant, acteurs (gérant, hôtesse, service, client), flux CCTV déjà présents.
- **1.2** Problématique : V1 = détection batch sans temps ; perte de revenu par table mal débarrassée, attente à l’entrée, staffing approximatif.
- **1.3** Objectifs et **critères de réussite mesurables** : 5 classes, mAP50 ≥ 0,85 sur test, 7 tables suivies, alertes déclenchées, latence mesurée, dashboard opérationnel.
- **1.4** Besoins fonctionnels (flux continu, tracking ID, états table, alertes, prédiction, plan de salle) et non fonctionnels (latence, robustesse, reproductibilité, honnêteté des métriques).
- **1.5** Périmètre : inclus (CCTV/MP4/URL/webcam, Kafka, Spark, Mongo, ML, Streamlit) / exclu (déploiement production 24/7, paiement, Réservation) / hypothèses / limites.
- **FIG/TAB** : tableau comparatif V1 vs V2 ; tableau des besoins F1…F8 / NF1…NF5 ; figure de la chaîne de valeur métier.

### Chapitre 2 — Gestion et conduite du projet — 6 à 7 p.
- **2.1** Organisation et responsabilités : **tableau à compléter par vous** (qui a fait quoi : données/YOLO, pipeline/Kafka/Spark, dashboard/ML, rapport). Ne pas inventer : indiquer explicitement les responsabilités réelles.
- **2.2** Méthode de conduite : cadrage S1–S2, itérations S3–S7, gel S8 ; Kanban + CRISP-DM (business understanding → data understanding → preparation → modeling → evaluation → deployment) ; suivi hebdomadaire 15 min au format du prof (2 min bilan / 4 min preuve / 4 min questions / 3 min arbitrage / 2 min décision).
- **2.3** Planning : Gantt prévisionnel (S1–S8) et **Gantt réel** (glissement sur Docker/calibration).
- **2.4** Suivi d’avancement : tableau S1→S8 avec livrable et preuve (fiche V1, dataset v2, baseline YOLO, Kafka code, Medallion, alertes/ML, slides, gel).
- **2.5** Risques : Docker WSL I/O, unicité des sessions positives pour le ML, seuil de confiance, live DNS, droits des données, volume de texte du rapport.
- **2.6** Versions et qualité : Git (commits réels `7fb9289`, `932c6d7`, `14f13ce`, `9df2a90`, `51bb0ec`, `b56ebe9`), `.gitignore`, `python -m pytest -q` → 10/10, AppTest 0 exception.
- **2.7** Bilan individuel et collectif : ce que chacun sait défendre (données, code, arbitrages, résultats) — exigence explicite du prof.
- **FIG/TAB** : Gantt, registre des risques, tableau S1–S8, tableau des commits.

### Chapitre 3 — État de l’art et étude de l’existant — 6 à 7 p.
- **3.1** Concepts : détection, tracking, IoU/AP, séries temporelles, streaming, architecture Medallion.
- **3.2** Approches existantes : YOLOv8 → YOLO11n ; DeepSORT vs ByteTrack ; Kafka vs file JSON ; Spark vs pandas ; MongoDB vs SQL ; RandomForest vs persistance.
- **3.3** Étude comparative : tableau performance / coût / complexité / limites pour chaque choix.
- **3.4** Choix et positionnement : justifier YOLO11n (légèreté CPU), ByteTrack (ID sans re-id lourd), pandas en repli de Spark, MongoDB (schéma d’événements variable), RandomForest (faible volume).
- **FIG/TAB** : tableau comparatif des détecteurs ; tableau comparatif des trackers ; tableau des choix retenus avec raison.
- **PREUVE** : `notebooks/`, `src/config.py`, `docker-compose.yml`.

### Chapitre 4 — Données, exploration et préparation — 6 à 7 p.
- **4.1** Origine et acquisition : 7 sources Roboflow/Kaggle + dataset_v2 ; photos webcam24 fournies ; URLs publiques testées ; **droits/licences à documenter explicitement**.
- **4.2** Description du corpus : 8 935 / 2 390 / 1 070 ; 5 classes ; déséquilibre (`table_a_debarrasser` 242 instances test, `serveur` 249).
- **4.3** EDA : distribution des classes, tailles de boîtes, luminosité/flou simulant la CCTV, exemples annotés.
- **4.4** Prétraitement : augmentation, fusion, normalisation, pseudo-labels `table_*` (zones + détections clients), `--repeat`.
- **4.5** Partitionnement sans fuite : split figé, sessions vidéo distinctes pour le ML, importance de ne pas réentraîner sur le test.
- **4.6** Traçabilité et confidentialité : version du dataset, empreinte du modèle (MD5 `8069592F…`), pas de données personnelles non autorisées.
- **FIG/TAB** : tableau des sources, histogramme des classes, schéma du pipeline de données, tableau de traçabilité.

### Chapitre 5 — Méthodologie et conception — 7 à 9 p.
- **5.1** Formalisation : détection + suivi + logique spatio-temporelle (séjour > 30 min réel / 10 s en démo, puis départ → `table_a_debarrasser`, retour serveur → libération).
- **5.2** Architecture générale : CCTV → YOLO+ByteTrack → TableEvent → Kafka → Bronze/Silver/Gold → MongoDB → alertes + ML → dashboard.
- **5.3** Méthodes et modèles : YOLO11n, ByteTrack, machine d’états, RandomForest.
- **5.4** Baseline et variantes : V1 vs V2 ; `grid8` vs `cctv_resto` vs `webcam24` ; YOLO direct vs logique clients/zones ; confiance 0,25 / 0,15 / 0,30 ; persistance vs RandomForest.
- **5.5** Protocole expérimental : split test, holdout temporel, GroupKFold, métriques, seuils, nombre de frames.
- **5.6** Conception logicielle : schéma `TableEvent`, `config.py` (zones, classes, profils), diagrammes de séquence et de composants, API Streamlit.
- **5.7** Sécurité et limites de conception : pas de secrets, dégradation JSON si Kafka absent, live dépendant du DNS.
- **FIG/TAB** : diagramme d’architecture, schéma TableEvent, machine d’états, tableau des variantes.

### Chapitre 6 — Implémentation et réalisation — 5 à 6 p.
- **6.1** Environnement : Python 3.13, ultralytics, OpenCV, Streamlit, Spark/pandas, Kafka KRaft, MongoDB, MLflow, pytest.
- **6.2** Organisation du code : `src/` (8 modules), `scripts/`, `tests/`, `notebooks/`, `data/`, `presentation/`.
- **6.3** Réalisation du pipeline : tableau **code maison / code réutilisé / service externe** (ex. `inference_rtsp.py` = maison, YOLO = réutilisé, Kafka/Mongo = services).
- **6.4** Configuration et optimisation : profils de tables, seuils, échantillonnage 1 fps, fallback de source.
- **6.5** Tests et difficultés : 10 tests unittest ; AppTest ; bug DOM React corrigé en une seule image envoyée ; Docker WSL I/O ; seuil > 0,75 → 0 détection.
- **6.6** Reproductibilité : commandes exactes, `.gitignore`, modèle livré `data/yolo_tables_finetuned.pt`, sauvegarde `best.pt`, `REPRISE_DEMAIN.md`.
- **FIG/TAB** : arborescence du dépôt, tableau des modules, capture des tests.

### Chapitre 7 — Évaluation expérimentale et analyse des résultats — 8 à 11 p. **(obligatoire, le plus important)**
- **7.1** Objectifs de l’évaluation : validation détection, validation fonctionnelle, validation ML.
- **7.2** Configuration expérimentale : CPU, 640 px, split test, 1 070 images, 8 456 instances, matériel et versions.
- **7.3** Méthodes comparées : YOLO v2, avant/après calibration, seuils, YOLO direct vs logique, persistance vs RandomForest.
- **7.4** Résultats quantitatifs : tableau mAP50/P/R par classe ; tableau CCTV (105 clients, 110 occupés, 29 à débarrasser) ; tableau webcam24 (84 events, T1–T7) ; tableau `sample video.mp4` (210 events) ; tableau ML (accuracy/F1).
- **7.5** Analyse des erreurs : `table_a_debarrasser` 0,735 ; serveur en zone sombre ; 0 détection à conf 0,75/0,90 ; polygones non calibrés ; GroupKFold F1 0,485 ; faux positifs.
- **7.6** Analyses complémentaires : ablation de la calibration (0 → 110) ; balayage de seuils (0,35 → 22 ; 0,60 → 12 ; 0,75 → 0 ; 0,90 → 0) ; robustesse multi-sources.
- **7.7** Efficacité et ressources : latence p50/p95 (334 ms/frame sur sample, 2 434 ms/frame sur webcam24 CPU), débit événements/s, RAM/VRAM **à mesurer** sur la machine de soutenance.
- **7.8** Discussion : ce qui est démontré, ce qui ne l’est pas, cohérence avec les 5 preuves.
- **FIG/TAB** : `presentation/charts/yolo_map50.png`, `cctv_timeline.png`, `avant_apres_calibration.png`, `soutenance_timeline.png`, courbes `smart_resto_runs/yolo5cls_soutenance2/`, matrice de confusion.

### Chapitre 8 — Intégration, déploiement et validation fonctionnelle — 4 à 6 p.
- **8.1** Architecture d’intégration : `docker-compose.yml` (Kafka KRaft + Mongo + mongo-express), modes dégradés.
- **8.2** Déploiement / exécution : commandes de lancement, URL `http://127.0.0.1:8501`.
- **8.3** Scénarios d’utilisation : (A) photo importée, (B) vidéo locale webcam24, (C) URL live/RTSP, (D) webcam.
- **8.4** Recette fonctionnelle : tableau **test → procédure → résultat attendu → preuve** (10 tests, AppTest 0 exception, HTTP 200, 7 tables, 84 events, vidéo annotée téléchargeable).
- **8.5** Limites opérationnelles : E2E Docker non validée, live DNS, ML nowcasting, faible volume de sessions.
- **FIG/TAB** : captures d’écran (3 minimum), tableau de recette, schéma de déploiement.

### Conclusion générale et perspectives — 2 à 3 p.
- Réponse aux objectifs, contributions, limites assumées, perspectives : historique multi-jours pour le ML J+1, annotation propre de 20–30 frames, validation Kafka/Mongo réelle, GPU pour le temps réel, DeepSORT complet.

### Bibliographie et annexes (hors décompte des 50 pages)
- Bibliographie **homogène** (IEEE ou APA) : papiers YOLO, ByteTrack/DeepSORT, Kafka, Spark Medallion, MongoDB, RandomForest, Roboflow/Kaggle (avec URLs et dates d’accès).
- Annexes : Gantt réel, registre des risques, tableau des contributions individuelles, dictionnaire de données `TableEvent`, scénarios de test, commandes de reproduction, **sans secrets ni code brut exhaustif**.

**Astuce pour atteindre 50 pages sans remplissage** : les chapitres 3, 4, 5 et 7 sont ceux qui peuvent légitiment s’étendre avec des figures, des tableaux de résultats et des interprétations. Ne jamais répéter le même paragraphe pour gonfler : chaque page doit apporter une information ou une preuve nouvelle.

---

## 3. Plan de la présentation orale (10 slides, 10–12 min)

La presentation déposée contient 6 slides ; ce plan en propose 10, alignés sur la grille du prof (problème précis / méthode justifiée / preuve fonctionnelle + 5 preuves).

| # | Titre | Points à mettre sur la slide | À dire (notes orateur) |
|---|---|---|---|
| 1 | Couverture | Titre, binôme, encadrant, date, « PFA IADB 5e année » | « On présente un système vérifiable, pas une vidéo de démo. » |
| 2 | Problème précis et cadrage | Acteurs, perte liée à la rotation, question de recherche, 3 objectifs mesurables | Reformuler le thème vague en tâche testable : 5 classes, sortie = TableEvent, critère = mAP50 et events réels. |
| 3 | Méthode en 5 étapes | Données → Préparation → Baseline → Comparaison → Démo | « Chaque étape a un livrable et une preuve. » |
| 4 | Les 5 preuves exigées | Tableau provenance / protocole / baseline / métriques / erreurs | Montrer que rien n’est affirmé sans fichier. |
| 5 | Architecture V2 | Schéma CCTV → YOLO+ByteTrack → Kafka → Medallion → Mongo → alertes/ML → dashboard | Insister sur le remplacement du MP4 par le flux continu. |
| 6 | Données et protocole | 8 935/2 390/1 070, 5 classes, split sans fuite, holdout + GroupKFold | « Le test n’a jamais servi à l’entraînement. » |
| 7 | Baseline et résultats | mAP50 0,872 ; P 0,845 ; R 0,828 ; mAP50-95 0,534 ; graphe par classe | Citer la classe faible `table_a_debarrasser` (0,735). |
| 8 | Comparaisons et erreurs | Avant/après calibration 0 → 110 ; balayage de seuils ; GroupKFold F1 0,485 | « La limite est le volume de données, pas le code. » |
| 9 | Démo fonctionnelle | webcam24 : 7 tables, 84 events, 258 clients ; sample video : 210 events | Expliquer que la 2e vidéo teste la généricité de la source, pas la calibration. |
| 10 | Bilan, limites, perspectives | Livré / en cours / envisagé ; 10 tests ; E2E Docker, ML J+1 ; questions | Distinguer nettement réalisé et envisagé, comme demandé. |

Format du suivi oral (si l’encadrant applique le créneau de 15 min) : 2 min bilan depuis la dernière séance, 4 min preuve (code/résultats), 4 min questions (maîtrise du binôme), 3 min arbitrage, 2 min décision et livrable suivant.

---

## 4. Checklist avant remise

- [ ] Contenu principal **≥ 50 pages** de l’introduction à la conclusion (hors préliminaires, biblio, annexes).
- [ ] Figures et tableaux **numérotés et cités** dans le texte.
- [ ] Bibliographie homogène (IEEE ou APA), URLs et dates d’accès vérifiées.
- [ ] Tableau S1–S8 et contributions individuelles détaillées (au-delà des seuls commits).
- [ ] Split train/val/test explicite, baseline explicite, **aucune fuite de données**.
- [ ] Aucun secret, aucune donnée personnelle non autorisée, licences des sources documentées.
- [ ] Formulaire + e-mail à l’encadrant **≤ 48 h avant la soutenance** (à faire maintenant si ce n’est pas déjà fait).
- [ ] **2 exemplaires imprimés** le jour J.
- [ ] Démo rejouée avec le dashboard corrigé (commit `b56ebe9`) et plan B vidéo locale prêt.
- [ ] Chaque membre du binôme sait expliquer données, code, arbitrages et résultats — y compris ceux de l’autre.
