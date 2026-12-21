"""Smart Resto 360 - Restaurant Live Dashboard / Operations Analytics.

Design impose par l'encadrant (spec complete: notebooks/interface.txt) :
  - Mode sombre monitoring TV : fond #0D131A, panneaux #16202C, bordures #263445.
  - Zone gauche (~45 %) : flux video camera (RESTAURANT CAM 4: MAIN DINING)
    avec bandeau horodate, sources MP4 importe / URL http-rtsp / webcam / video dataset.
  - Zone droite (~55 %) : en-tete OPERATIONS ANALYTICS | RESTAURANT LIVE DASHBOARD,
    mini-navigation verticale, grille 2x2 de blocs numerotes :
      1 TABLE STATUS - 2 REAL-TIME ALERTS - 3 WAIT TIMES - 4 ACTIVITY SUMMARY.
  - Couleurs semantiques : vert libre, rouge occupe/alerte, ambre a debarrasser, cyan accents.
Les donnees affichees viennent de la couche Gold (MongoDB ou JSON locaux) et,
pour la video, du modele YOLO en direct. Aucune valeur inventee : chaque bloc
affiche ce que le pipeline a reellement produit (repli propre si pas de Gold).

Lancer:
    streamlit run src/dashboard.py
"""

import json
import sys
from datetime import datetime
from pathlib import Path

# Streamlit ajoute le dossier du script (src/) au PYTHONPATH, pas la racine du
# projet : sans ceci, "from src.config import ..." echoue avec
# ModuleNotFoundError: No module named 'src' selon le dossier de lancement.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd

try:
    import streamlit as st
except ImportError:  # pragma: no cover
    raise SystemExit(
        "Streamlit manquant. Installe: pip install streamlit\n"
        "Puis lance: streamlit run src/dashboard.py"
    )

try:
    import plotly.graph_objects as go
except ImportError:  # pragma: no cover
    go = None

from src.config import (
    CONF_MIN,
    DATA_DIR,
    GOLD_HOURLY_FILE,
    GOLD_TABLES_FILE,
    MODEL_PATH,
    MONGO_DB,
    MONGO_GOLD_HOURLY,
    MONGO_GOLD_TABLES,
    MONGO_URI,
    SAMPLE_FPS,
    TABLES,
    available_table_profiles,
)

# --- Charte (interface.txt) -------------------------------------------------
C_FREE = "#22C55E"
C_OCC = "#EF4444"
C_CLEAR = "#F59E0B"
C_CYAN = "#38BDF8"
C_PANEL = "#16202C"
C_BORDER = "#263445"
STATE_COLOR = {
    "table_vide": C_FREE,
    "table_occupee": C_OCC,
    "table_a_debarrasser": C_CLEAR,
}
STATE_LABEL = {
    "table_vide": "LIBRE",
    "table_occupee": "OCCUPIED",
    "table_a_debarrasser": "AWAITING CLEAR",
}

_CSS = """
<style>
.stApp { background:#0D131A; }
.block-container { padding:0.6rem 0.9rem 1.2rem 0.9rem; max-width:100%; }
header[data-testid="stHeader"], #MainMenu, footer { visibility:hidden; height:0; }
[data-testid="stSidebar"] { background:#0D131A; border-right:1px solid #263445; }
[data-testid="stVerticalBlockBorderWrapper"] {
  background:#16202C !important; border:1px solid #263445 !important;
  border-radius:8px !important; padding:2px 12px 10px 12px !important;
}
[data-testid="stMetric"] {
  background:#101720; border:1px solid #263445; border-radius:8px; padding:8px 10px;
}
[data-testid="stMetricValue"] { color:#E6EDF3; font-variant-numeric:tabular-nums; }
button[kind="primary"] { background:#0EA5E9 !important; border-color:#38BDF8 !important; }
.hdr { display:flex; justify-content:space-between; align-items:center;
  padding:2px 2px 8px 2px; border-bottom:1px solid #263445; margin-bottom:8px; }
.hdr-l { color:#38BDF8; font-weight:700; letter-spacing:2px; font-size:15px; }
.hdr-r { color:#E6EDF3; font-weight:700; letter-spacing:2px; font-size:15px; }
.live { color:#EF4444; font-size:11px; letter-spacing:1px; margin-left:10px; }
.blk-h { display:flex; justify-content:space-between; align-items:center;
  color:#E6EDF3; font-weight:700; letter-spacing:1.5px; font-size:13px;
  padding:6px 0 4px 0; }
.blk-n { color:#38BDF8; border:1px solid #263445; border-radius:5px;
  padding:0 6px; margin-right:6px; background:#101720; }
.blk-r { color:#9FB3C8; font-size:11px; letter-spacing:0.5px; font-weight:600; }
.blk-sub { color:#9FB3C8; font-size:11px; margin:-2px 0 6px 0; }
.legend { display:flex; gap:16px; font-size:11px; color:#C9D4E0; margin:2px 0 8px 0; }
.dot { display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; }
.tiles { display:flex; flex-wrap:wrap; gap:7px; margin:4px 0 8px 0; }
.tile { width:52px; height:52px; border-radius:7px; display:flex; flex-direction:column;
  align-items:center; justify-content:center; color:#0B0F14; font-weight:800;
  font-size:17px; line-height:1; font-variant-numeric:tabular-nums; }
.tile small { font-size:8px; font-weight:700; margin-top:3px; letter-spacing:0.4px; }
.totals { display:flex; justify-content:space-between; background:#101720;
  border:1px solid #263445; border-radius:6px; padding:7px 12px;
  color:#C9D4E0; font-size:12px; font-variant-numeric:tabular-nums; }
.totals b { color:#FFFFFF; }
.alert-card { border-radius:7px; padding:9px 12px; margin:0 0 8px 0; }
.alert-card.high { background:#2A1215; border:1px solid #EF4444; color:#FECACA; }
.alert-card.med { background:#101720; border:1px solid #263445; color:#C9D4E0; }
.alert-card .a-t { font-weight:700; font-size:13px; letter-spacing:0.5px; }
.alert-card .a-s { font-size:11px; opacity:0.85; margin-top:2px; }
.kpis { display:flex; gap:8px; margin-top:6px; }
.kpi { flex:1; background:#101720; border:1px solid #263445; border-radius:6px;
  padding:6px 10px; text-align:center; }
.kpi .k-l { display:block; color:#9FB3C8; font-size:9px; letter-spacing:1px; }
.kpi .k-v { display:block; color:#FFFFFF; font-size:16px; font-weight:700;
  font-variant-numeric:tabular-nums; margin-top:2px; }
.cam-head { display:flex; justify-content:space-between; align-items:center;
  background:rgba(10,16,22,0.92); border:1px solid #263445; border-radius:6px 6px 0 0;
  padding:6px 12px; color:#E6EDF3; font-size:12px; font-weight:700; letter-spacing:1px; }
.cam-head .clock { color:#38BDF8; font-weight:600; font-variant-numeric:tabular-nums; }
.cam-wait { background:#101720; border:1px solid #263445; border-top:none;
  border-radius:0 0 6px 6px; color:#9FB3C8; text-align:center; padding:56px 12px;
  font-size:13px; letter-spacing:1px; }
.sec-t { color:#C9D4E0; font-size:11px; font-weight:700; letter-spacing:1.5px; margin:8px 0 2px 0; }
</style>
"""


def _from_mongo():
    try:
        from pymongo import MongoClient
    except ImportError:
        return None, None
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=800)
        client.admin.command("ping")
        db = client[MONGO_DB]
        h = list(db[MONGO_GOLD_HOURLY].find({}, {"_id": 0}))
        t = list(db[MONGO_GOLD_TABLES].find({}, {"_id": 0}))
        client.close()
        if h and t:
            return pd.DataFrame(h), pd.DataFrame(t)
    except Exception:
        return None, None
    return None, None


@st.cache_data(show_spinner=False)
def load_gold():
    h, t = _from_mongo()
    if h is not None and t is not None:
        return h, t, "MongoDB"
    if Path(GOLD_HOURLY_FILE).exists() and Path(GOLD_TABLES_FILE).exists():
        return (
            pd.read_json(GOLD_HOURLY_FILE),
            pd.read_json(GOLD_TABLES_FILE),
            "JSON local",
        )
    return pd.DataFrame(), pd.DataFrame(), "aucune"


def _clock() -> str:
    return datetime.now().strftime("%H:%M:%S | %d %b %Y")


def _blk_title(num: int, title: str, right: str = ""):
    st.markdown(
        f'<div class="blk-h"><span><span class="blk-n">{num}</span>{title}</span>'
        f'<span class="blk-r">{right}</span></div>',
        unsafe_allow_html=True,
    )


def _kpis(items):
    cells = "".join(
        f'<div class="kpi"><span class="k-l">{label}</span><span class="k-v">{value}</span></div>'
        for label, value in items
    )
    st.markdown(f'<div class="kpis">{cells}</div>', unsafe_allow_html=True)


def _dark(fig, height=210, y_title=None, x_title=None):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#9FB3C8", size=10), height=height,
        margin=dict(l=30, r=10, t=10, b=26),
        xaxis=dict(gridcolor="rgba(159,179,200,0.12)", title=x_title, color="#9FB3C8"),
        yaxis=dict(gridcolor="rgba(159,179,200,0.12)", title=y_title, color="#9FB3C8"),
        showlegend=False,
    )
    return fig


# ---------------------------------------------------------------------------
# Zone gauche : flux video camera (+ controles du test reel)
# ---------------------------------------------------------------------------

def _dataset_video_path() -> Path:
    return DATA_DIR / "test_restaurant.mp4"


def _ensure_dataset_video() -> Path:
    path = _dataset_video_path()
    if path.exists():
        return path
    from scripts.make_test_video import DEFAULT_DATASET, make_video, pick_images

    images = pick_images(DEFAULT_DATASET / "test" / "images", 30)
    make_video(images, path, fps=5.0, hold=5)
    return path


def _resolve_video_source(kind: str):
    """Retourne (source_pour_OpenCV, etiquette) selon le choix de l'utilisateur."""
    if kind == "Fichier video/image importe":
        uploaded = st.file_uploader("Choisir une video ou une image (mp4, avi, mov, mkv, jpg, png)",
                                    type=["mp4", "avi", "mov", "mkv", "jpg", "jpeg", "png"])
        if uploaded is None:
            return None, None
        suffix = Path(uploaded.name).suffix or ".mp4"
        dest = DATA_DIR / ("upload_test" + suffix)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(uploaded.getvalue())
        st.caption(f"Fichier recu: {uploaded.name} ({len(dest.read_bytes())/1024:.0f} Ko)")
        return str(dest), uploaded.name
    if kind == "URL ou flux (http / rtsp)":
        url = st.text_input(
            "URL de la video ou du flux",
            placeholder="webcamera24.com/...  ou  youtube.com/watch?v=...  ou  rtsp://192.168.x.x:554/stream",
        )
        url = (url or "").strip() or None
        if url and ("youtube.com" in url.lower() or "youtu.be" in url.lower()
                    or "webcamera24.com" in url.lower()):
            st.caption("YouTube / webcamera24 : flux converti automatiquement via yt-dlp.")
        return url, url
    if kind == "Webcam":
        cam = st.number_input("Index webcam", min_value=0, max_value=5, value=0, step=1)
        st.caption("Pense a limiter le nombre de frames analysees (flux continu).")
        return int(cam), f"webcam {int(cam)}"
    path = _dataset_video_path()
    if path.exists():
        st.caption(f"Video de demonstration (dataset_v2) : {path.name} "
                   f"({path.stat().st_size/1024:.0f} Ko)")
    else:
        st.caption("Aucune video de demonstration : genere-la depuis les vraies images du dataset.")
        if st.button("Generer la video de test depuis le dataset"):
            with st.spinner("Generation depuis dataset_v2/test/..."):
                _ensure_dataset_video()
            st.rerun()
        return None, None
    return str(path), "video dataset_v2 (test)"


def _estimate_analyzed(source, sample_fps) -> int:
    """Estimation du nombre de frames qui seront analysees (pour la barre de progression)."""
    try:
        import cv2

        cap = cv2.VideoCapture(parse_source(source))
        if not cap.isOpened():
            return 0
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        cap.release()
        if count <= 0:
            return 0
        step = max(1, int(round(fps / max(float(sample_fps), 0.1))))
        return max(1, int(count // step))
    except Exception:
        return 0


def video_zone():
    """Zone gauche complete. Retourne les stats de la derniere analyse (ou None)."""
    import cv2

    from src.inference_rtsp import parse_source, process_source

    kind_early = st.session_state.get("vt_source_kind", "Video de demonstration (dataset)")
    with st.container(border=True):
        st.markdown(
            f'<div class="cam-head"><span>RESTAURANT CAM 4: MAIN DINING</span>'
            f'<span class="clock">{_clock()}</span></div>',
            unsafe_allow_html=True,
        )
        frame_ph = st.empty()
        last_frame = st.session_state.get("vt_frame")
        if last_frame is not None:
            frame_ph.image(last_frame, channels="RGB", use_container_width=True,
                           caption="Derniere frame annotee (YOLO + ByteTrack)")
        elif kind_early.startswith("Video de demonstration") and _dataset_video_path().exists():
            try:
                frame_ph.video(str(_dataset_video_path()))
            except Exception:
                frame_ph.markdown(
                    '<div class="cam-wait">FLUX VIDEO — choisis une source puis lance l\'analyse</div>',
                    unsafe_allow_html=True,
                )
        else:
            frame_ph.markdown(
                '<div class="cam-wait">SOURCE PRETE — clique sur « Lancer l\'analyse video » '
                'pour voir les detections en direct</div>',
                unsafe_allow_html=True,
            )
        info_ph = st.empty()
        if st.session_state.get("vt_stats"):
            s = st.session_state["vt_stats"]
            info_ph.caption(
                f"Dernier test : {s['frames_analyzed']} frames analysees · "
                f"{s['inference_fps']} fps · {s['mean_ms_per_frame']} ms/frame · "
                f"{sum(s['detections_by_class'].values())} detections"
            )

    st.markdown('<div class="sec-t">SOURCE DU FLUX</div>', unsafe_allow_html=True)
    kind = st.radio(
        "Source video",
        ["Video de demonstration (dataset)", "Fichier video/image importe", "URL ou flux (http / rtsp)", "Webcam"],
        horizontal=True, label_visibility="collapsed", key="vt_source_kind",
    )
    source, label = _resolve_video_source(kind)

    if st.button("Reglages recommandes pour cette CCTV (confiance 0,25 · profil cctv_resto · demo)",
                 use_container_width=True):
        st.session_state["vt_conf"] = 0.25
        st.session_state["vt_sample"] = 1.0
        st.session_state["vt_profile"] = "cctv_resto"
        st.session_state["vt_mode"] = "Demo courte"
        st.rerun()
    if st.button("Reglages SOUTENANCE (modele fine-tune · YOLO direct · confiance 0,15)",
                 use_container_width=True):
        finetuned = DATA_DIR / "yolo_tables_finetuned.pt"
        st.session_state["vt_conf"] = 0.15
        st.session_state["vt_sample"] = 1.0
        st.session_state["vt_profile"] = "webcam24" if (DATA_DIR / "zones_webcam24.json").exists() else "auto"
        st.session_state["vt_mode"] = "Demo courte"
        st.session_state["vt_state_source"] = "YOLO direct (classes table_*)"
        if finetuned.exists():
            st.session_state["vt_model_path"] = str(finetuned)
        st.rerun()

    c1, c2 = st.columns(2)
    conf = c1.slider("Seuil de confiance YOLO", 0.10, 0.90, 0.25, 0.05, key="vt_conf",
                     help="Les clients lointains d'une CCTV sont detectes entre ~0,35 et 0,75 : "
                          "au-dela de 0,75, on ne voit plus rien. 0,25 est le bon compromis ici.")
    sample_fps = c2.slider("Frames analysees / seconde", 0.5, 5.0, SAMPLE_FPS, 0.5, key="vt_sample")
    c3, c4 = st.columns(2)
    max_frames = c3.number_input("Frames max (0 = toute la video)", min_value=0, value=0, step=10,
                                 key="vt_maxframes")
    mode = c4.radio(
        "Durees metier",
        ["Demo courte", "Reelles (30 min)"],
        index=0, key="vt_mode", help="Demo : sejour > 10 s, debarrassage 3 s. Reel : 30 min / 20 s.",
    )
    min_dwell, grace = (10, 3) if mode == "Demo courte" else (1800, 20)
    profile_options = ["auto"] + available_table_profiles()
    tables_profile = st.selectbox(
        "Profil tables (calibration camera)",
        profile_options,
        index=0, key="vt_profile",
        help="auto : charge zones_<nom_video>.json, sinon cctv_resto. "
             "Les profils calibr webcam24 apparaissent apres creation du fichier zones.",
    )
    validate_zones = st.checkbox(
        "Valider les zones (ignorer celles sans table detectee)",
        value=False, key="vt_validate_zones",
        help="A activer seulement si le profil tables correspond a cette video. "
             "Desactive par defaut: sinon des vraies tables peuvent etre ignorees."
    )
    state_source = st.radio(
        "Source des etats tables",
        ["Logique (clients + zones)", "YOLO direct (classes table_*)"],
        index=0, key="vt_state_source",
        help="YOLO direct utilise les detections table_vide / table_occupee / "
             "table_a_debarrasser. Revient a la logique si aucune table n'est detectee.",
    )
    st.caption(f"Parametres actuels — confiance : **{conf}** · profil tables : **{tables_profile}** · "
               f"mode : **{mode}** · etats : **{state_source}** · frames/s analysees : **{sample_fps}**")
    st.caption("Modele YOLO11n v2 (test officiel) : **Precision 84,5 % · Rappel 82,8 % · mAP50 87,2 %** — "
               "seuil optimal mesure (balayage F1) : **0,30** ; camera CCTV lointaine : **0,25** (bouton ci-dessus).")
    with st.expander("Modele YOLO"):
        default_model = DATA_DIR / "yolo_tables_finetuned.pt"
        if not default_model.exists():
            default_model = Path(MODEL_PATH)
        model_path = st.text_input("Chemin du modele", value=str(default_model), key="vt_model_path")
        st.caption("Fine-tuner = re-entrainer le modele sur des images de cette camera "
                   "avec les 5 classes, pour qu'il detecte enfin les tables et leurs etats.")
        st.code(
            "python -m scripts.finetune_yolo_tables "
            f'--model "{model_path}" '
            "--extra-images data/webcam24_images "
            "--extra-labels data/webcam24_labels "
            "--repeat 5 "
            "--out data/yolo_tables_finetuned.pt",
            language="powershell",
        )
        st.caption("Images + labels .txt attendus dans data/webcam24_images et data/webcam24_labels "
                   "(classes : 0 client, 1 serveur, 2 table_vide, 3 table_occupee, 4 table_a_debarrasser). "
                   "--repeat 5 duplique tes 5 images dans le train ; avec 30 a 50 images uniques, "
                   "laisse --repeat 1.")
        finetuned_path = DATA_DIR / "yolo_tables_finetuned.pt"
        if finetuned_path.exists() and st.button("Utiliser le modele fine-tune", key="vt_use_finetuned"):
            st.session_state["vt_model_path"] = str(finetuned_path)
            st.rerun()

    if st.button("Lancer l'analyse video", type="primary", disabled=source is None,
                 use_container_width=True):
        annotated_path = DATA_DIR / "test_annotee.mp4"
        writer = {"w": None}
        last_info = {"rgb": None}
        progress = st.progress(0, text="Analyse en cours...")
        total_target = int(max_frames) or _estimate_analyzed(source, sample_fps)

        def on_frame(frame_bgr, _events, info):
            if writer["w"] is None:
                fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                writer["w"] = cv2.VideoWriter(str(annotated_path), fourcc,
                                              info["video_fps"],
                                              (info["width"], info["height"]))
            if writer["w"] is not None:
                writer["w"].write(frame_bgr)
            rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            st.session_state["vt_frame"] = rgb
            last_info["rgb"] = rgb
            last_info["frame_id"] = info["frame_id"]
            last_info["video_time_s"] = info["video_time_s"]
            last_info["n_det"] = len(info["detections"])
            last_info["top"] = ", ".join(f"{d['name']} #{d['track_id']} ({d['conf']:.2f})"
                                         for d in info["detections"][:6])
            if total_target:
                progress.progress(min(info["analyzed"] / total_target, 1.0),
                                  text=f"Frame {info['analyzed']}/{total_target} — "
                                       f"{len(info['detections'])} detection(s) sur cette frame")
            else:
                progress.progress(min(info["analyzed"] / 200, 0.95),
                                  text=f"Frame {info['analyzed']} — "
                                       f"{len(info['detections'])} detection(s) sur cette frame")
            return True

        try:
            with st.spinner("Chargement du modele puis analyse frame par frame..."):
                events, stats = process_source(
                    source, model_path=model_path, conf=conf, sample_fps=sample_fps,
                    min_dwell=min_dwell, grace=grace, max_frames=int(max_frames),
                    on_frame=on_frame, tables_profile=tables_profile,
                    validate_zones=validate_zones,
                    state_source="yolo" if state_source.startswith("YOLO") else "logic",
                )
        except SystemExit as exc:
            progress.empty()
            st.error(str(exc))
            return st.session_state.get("vt_stats")
        except Exception as exc:
            progress.empty()
            st.error(f"Echec de l'analyse: {exc}")
            return st.session_state.get("vt_stats")
        finally:
            if writer["w"] is not None:
                writer["w"].release()

        events_path = DATA_DIR / "events.jsonl"
        with open(events_path, "w", encoding="utf-8") as f:
            for ev in events:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        st.session_state["vt_stats"] = stats
        st.session_state["vt_events"] = events
        progress.progress(1.0, text="Analyse terminee")
        if last_info["rgb"] is not None:
            frame_ph.image(last_info["rgb"], channels="RGB", use_container_width=True,
                           caption=f"Frame {last_info['frame_id']} - t={last_info['video_time_s']} s - "
                                   f"{last_info['n_det']} detections")
            info_ph.caption(f"Detections: {last_info['top'] or 'aucune'}")
        st.success(f"Analyse terminee : {label}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Frames analysees", stats["frames_analyzed"])
        m2.metric("Inference", f"{stats['inference_fps']} fps")
        m3.metric("Temps/frame", f"{stats['mean_ms_per_frame']} ms")
        m4.metric("Detections", sum(stats["detections_by_class"].values()))
        if stats.get("state_source") == "yolo" and not any(
            k in {"table_vide", "table_occupee", "table_a_debarrasser"}
            for k in stats["detections_by_class"]
        ):
            st.warning(
                "Mode YOLO direct actif mais aucune classe table_* détectée : l'app utilise la logique "
                "clients/zones. Entraîne/fine-tune le modèle sur cette caméra pour que YOLO voie les tables."
            )
        if sum(stats["detections_by_class"].values()) == 0:
            st.warning(
                f"0 detection avec un seuil de confiance de {conf} : sur cette CCTV, les clients "
                "lointains sont detectes entre ~0,35 et ~0,74 — au-dela de 0,75 on ne voit plus rien. "
                "Clique sur « Reglages recommandes pour cette CCTV » (confiance 0,25) ci-dessus, "
                "puis relance l'analyse."
            )
        st.caption("Detections par classe : " +
                   (" · ".join(f"{k}={v}" for k, v in stats["detections_by_class"].items()) or "aucune"))
        st.caption("Etats tables produits : " +
                   (" · ".join(f"{k}={v}" for k, v in stats["events_by_state"].items()) or "0"))
        ignored = stats.get("ignored_table_ids") or []
        if ignored:
            st.caption("Zones ignorées (pas de table détectée) : " + ", ".join(f"T{t}" for t in ignored))
        d1, d2 = st.columns(2)
        d1.download_button("Video annotee", data=annotated_path.read_bytes() if annotated_path.exists() else b"",
                           file_name="test_annotee.mp4", mime="video/mp4",
                           disabled=not annotated_path.exists(), use_container_width=True)
        d2.download_button("Events Bronze JSONL", data=events_path.read_bytes(),
                           file_name="events.jsonl", mime="application/json", use_container_width=True)
        st.caption("Suite : `python -m src.spark_medallion --bronze data/events.jsonl` "
                   "alimente le Gold affiche a droite.")
        return stats
    if st.session_state.get("vt_events"):
        st.caption("Mode session video actif : les blocs a droite utilisent la duree reelle "
                   "de cette video (axe en secondes), pas la journee Gold par heures.")
        if st.button("Revenir aux donnees Gold (effacer la session video)", use_container_width=True):
            for k in ("vt_events", "vt_stats", "vt_frame"):
                st.session_state.pop(k, None)
            st.rerun()
    return st.session_state.get("vt_stats")


# ---------------------------------------------------------------------------
# Zone droite : Operations Analytics (blocs 1 a 4)
# ---------------------------------------------------------------------------

def _table_grid(tables_r: pd.DataFrame) -> dict:
    """Etat par table sur la grille des tables reellement detectees/actives."""
    states = {}
    if tables_r is not None and len(tables_r):
        for _, row in tables_r.iterrows():
            states[int(row["table_id"])] = row.get("last_state", "table_vide")
        return {tid: states[tid] for tid in sorted(states)}
    max_id = max(TABLES.keys()) if TABLES else 0
    return {tid: "table_vide" for tid in range(1, max_id + 1)}


def block_table_status(tables_r):
    grid = _table_grid(tables_r)
    n_free = sum(1 for s in grid.values() if s == "table_vide")
    n_occ = sum(1 for s in grid.values() if s == "table_occupee")
    n_clear = sum(1 for s in grid.values() if s == "table_a_debarrasser")
    with st.container(border=True):
        _blk_title(1, "TABLE STATUS", f"{len(grid)} TABLES")
        st.markdown(
            f'<div class="legend">'
            f'<span><span class="dot" style="background:{C_FREE}"></span>{n_free} LIBRE</span>'
            f'<span><span class="dot" style="background:{C_OCC}"></span>{n_occ} OCCUPIED</span>'
            f'<span><span class="dot" style="background:{C_CLEAR}"></span>{n_clear} AWAITING CLEAR</span>'
            f'</div>', unsafe_allow_html=True)
        tiles = "".join(
            f'<div class="tile" style="background:{STATE_COLOR.get(s, "#64748B")}" '
            f'title="Table {tid} - {STATE_LABEL.get(s, s)}">{tid}'
            f'<small>{STATE_LABEL.get(s, s)}</small></div>'
            for tid, s in grid.items()
        )
        st.markdown(f'<div class="tiles">{tiles}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="totals"><span>Total Tables: <b>{len(grid)}</b></span>'
            f'<span>Occupied: <b>{n_occ}</b></span><span>Libre: <b>{n_free}</b></span>'
            f'<span>Awaiting Clear: <b>{n_clear}</b></span></div>',
            unsafe_allow_html=True)


def block_alerts(tables_r):
    from src.alerts import compute_alerts

    alerts = compute_alerts(tables_r) if tables_r is not None and len(tables_r) else []
    with st.container(border=True):
        _blk_title(2, "REAL-TIME ALERTS", f"{len(alerts)} ACTIVE")
        if not alerts:
            st.markdown(
                '<div class="alert-card med"><div class="a-t">✓ ALL CLEAR</div>'
                '<div class="a-s">No active alerts — service nominal</div></div>',
                unsafe_allow_html=True)
            return
        for a in alerts[:4]:
            high = a["severity"] == "high"
            title = ("Clear Required" if a["type"] == "rotation_critique" else "Service Overdue")
            mins = a.get("minutes_since_server")
            sub = "High Priority" if high else "Medium Priority"
            if mins is not None:
                sub += f" · {mins} min without server"
            st.markdown(
                f'<div class="alert-card {"high" if high else "med"}">'
                f'<div class="a-t">{"⚠" if high else "▣"} TABLE {int(a["table_id"]):02d}: {title}</div>'
                f'<div class="a-s">{sub} — {a["message"]}</div></div>',
                unsafe_allow_html=True)
        if len(alerts) > 4:
            st.caption(f"+ {len(alerts) - 4} autre(s) alerte(s)")


def _video_tables_df(events, table_ids=None) -> pd.DataFrame:
    """Resume les events d'UNE session video en equivalent Gold (par table).

    La duree d'occupation d'une table = dernier passage occupe - premier
    passage occupe dans la video (secondes reelles du flux), jamais des heures.
    """
    cols = ["restaurant_id", "table_id", "last_state", "occupied_seconds",
            "peak_person_count", "last_seen_ts", "last_server_ts"]
    base_ids = list(table_ids) if table_ids else []
    if not events:
        return pd.DataFrame([{"restaurant_id": "resto_01", "table_id": int(t), "last_state": "table_vide",
                              "occupied_seconds": 0.0, "peak_person_count": 0, "last_seen_ts": None,
                              "last_server_ts": None} for t in base_ids], columns=cols)
    df = pd.DataFrame(events)
    rows = []
    for tid, g in df.groupby("table_id"):
        occ = g[g["table_state"] == "table_occupee"]
        occ_s = float(occ["video_time_s"].max() - occ["video_time_s"].min()) if len(occ) >= 2 else 0.0
        srv = g[g["server_count"] > 0] if "server_count" in g else g.iloc[0:0]
        rows.append({
            "restaurant_id": g.iloc[0].get("restaurant_id", "resto_01"),
            "table_id": int(tid),
            "last_state": g.iloc[-1]["table_state"],
            "occupied_seconds": occ_s,
            "peak_person_count": int(g["person_count"].max()) if "person_count" in g else 0,
            "last_seen_ts": g.iloc[-1].get("timestamp_event"),
            "last_server_ts": srv.iloc[-1]["timestamp_event"] if len(srv) else None,
        })
    out = pd.DataFrame(rows, columns=cols)
    if base_ids:
        known = set(out["table_id"].astype(int)) if len(out) else set()
        for tid in base_ids:
            if int(tid) not in known:
                out = pd.concat([out, pd.DataFrame([{"restaurant_id": "resto_01", "table_id": int(tid),
                    "last_state": "table_vide", "occupied_seconds": 0.0, "peak_person_count": 0,
                    "last_seen_ts": None, "last_server_ts": None}])], ignore_index=True)
    return out.sort_values("table_id").reset_index(drop=True) if len(out) else out


def _video_timeline(events) -> pd.DataFrame:
    """Occupation par instant de la video : x = secondes reelles du flux."""
    if not events:
        return pd.DataFrame(columns=["video_time_s", "occupied_tables", "persons", "clients"])
    df = pd.DataFrame(events)
    tl = df.groupby("video_time_s").agg(
        occupied_tables=("table_state", lambda s: int((s == "table_occupee").sum())),
        persons=("person_count", "sum"),
        clients=("client_count", "sum"),
    ).reset_index()
    return tl


def block_wait(day: pd.DataFrame, tables_r, vt_events=None, vt_stats=None):
    with st.container(border=True):
        if vt_events:
            tl = _video_timeline(vt_events)
            peak = int(tl["occupied_tables"].max()) if len(tl) else 0
            dur = float(tl["video_time_s"].max()) if len(tl) else 0.0
            _blk_title(3, "WAIT TIMES · SESSION VIDEO", f"Peak: {peak} tables")
            st.markdown(
                f'<div class="blk-sub">Occupied tables over video time — real duration {dur:.0f}s '
                '(seconds axis, not hours)</div>', unsafe_allow_html=True)
            if go is not None and len(tl):
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=tl["video_time_s"], y=tl["occupied_tables"], mode="lines+markers",
                    line=dict(color=C_CYAN, width=2.5), marker=dict(size=4, color=C_CYAN),
                    fill="tozeroy", fillcolor="rgba(56,189,248,0.16)",
                    hovertemplate="t=%{x}s : %{y} tables<extra></extra>"))
                ipk = int(tl["occupied_tables"].idxmax())
                fig.add_annotation(x=float(tl.loc[ipk, "video_time_s"]), y=peak,
                                   text=f"Peak {peak}", showarrow=True, arrowcolor=C_CLEAR,
                                   font=dict(color=C_CLEAR, size=11))
                _dark(fig, height=185, y_title="Tables occupees", x_title="Video time (s)")
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                st.caption("Aucun event exploitable dans cette session video.")
            n_dets = int((vt_stats or {}).get("detections_by_class", {}).get("client", 0))
            _kpis([
                ("VIDEO DURATION", f"{dur:.0f}s"),
                ("PEAK OCCUPIED", str(peak)),
                ("CLIENT DETECTIONS", str(n_dets)),
            ])
            return
        hours = day["hour"] if day is not None and len(day) and "hour" in day else pd.Series(dtype=float)
        occ = (day["occupancy_rate"] * 100) if len(hours) else pd.Series(dtype=float)
        peak = float(occ.max()) if len(occ) else 0.0
        _blk_title(3, "WAIT TIMES", f"Peak: {peak:.0f}%")
        st.markdown('<div class="blk-sub">Historical Gold day (not the live video) — occupancy load</div>',
                    unsafe_allow_html=True)
        if go is not None and len(occ):
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=hours, y=occ, mode="lines+markers", line=dict(color=C_CYAN, width=2.5),
                marker=dict(size=4, color=C_CYAN), fill="tozeroy",
                fillcolor="rgba(56,189,248,0.16)", hovertemplate="%{x}h : %{y:.0f}%<extra></extra>"))
            ipk = int(occ.idxmax())
            fig.add_annotation(x=day.loc[ipk, "hour"], y=peak, text=f"Peak {peak:.0f}%",
                               showarrow=True, arrowcolor=C_CLEAR,
                               font=dict(color=C_CLEAR, size=11))
            _dark(fig, height=185, y_title="Occupation %", x_title="Heure")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        elif len(occ):
            st.line_chart(day.set_index("hour")["occupancy_rate"] * 100)
        else:
            st.caption("Aucune donnee horaire Gold pour la selection.")
        n_occ_now = int((tables_r["last_state"] == "table_occupee").sum()) if tables_r is not None and len(tables_r) else 0
        _kpis([
            ("AVG OCCUPANCY", f"{occ.mean():.0f}%" if len(occ) else "—"),
            ("PEAK", f"{peak:.0f}%" if len(occ) else "—"),
            ("OCCUPIED NOW", str(n_occ_now)),
        ])


def block_activity(day: pd.DataFrame, tables_r, vt_stats, vt_events=None):
    video_mode = bool(vt_events)
    class_colors = {"client": C_CYAN, "serveur": "#C084FC", "table_vide": C_FREE,
                    "table_occupee": C_OCC, "table_a_debarrasser": C_CLEAR}
    with st.container(border=True):
        _blk_title(4, "ACTIVITY SUMMARY", "SESSION VIDEO" if video_mode else "LIVE GOLD")
        st.markdown(
            '<div class="blk-sub">Detections by class (session) · Occupied time per table in video (s)</div>'
            if video_mode else
            '<div class="blk-sub">Activity per hour (events) · Dining time per occupied table</div>',
            unsafe_allow_html=True)
        has_day = day is not None and len(day) and "hour" in day
        if video_mode and go is not None and vt_stats:
            dets = vt_stats.get("detections_by_class", {})
            if dets:
                fig1 = go.Figure(go.Bar(
                    x=list(dets.keys()), y=list(dets.values()),
                    marker_color=[class_colors.get(k, C_CYAN) for k in dets.keys()],
                    hovertemplate="%{x} : %{y} detections<extra></extra>"))
                _dark(fig1, height=135, y_title="Detections", x_title="Session video")
                st.plotly_chart(fig1, use_container_width=True, config={"displayModeBar": False})
            else:
                st.caption("Aucune detection sur cette session video.")
        elif go is not None and has_day:
            ev = day["events"] if "events" in day else day["avg_person_count"]
            colors = [C_CLEAR if v == ev.max() else C_FREE for v in ev]
            fig1 = go.Figure(go.Bar(x=day["hour"], y=ev, marker_color=colors,
                                    hovertemplate="%{x}h : %{y} events<extra></extra>"))
            _dark(fig1, height=135, y_title="Events/h", x_title="Heure")
            st.plotly_chart(fig1, use_container_width=True, config={"displayModeBar": False})
        elif has_day:
            st.bar_chart(day.set_index("hour")["events"] if "events" in day else day.set_index("hour")["avg_person_count"])
        elif not video_mode:
            st.caption("Aucune donnee d'activite pour la selection.")

        # Temps d'occupation par table : secondes reelles en mode session video,
        # minutes en mode Gold historique.
        occ_t = tables_r[tables_r["last_state"] == "table_occupee"].copy() \
            if tables_r is not None and len(tables_r) else pd.DataFrame()
        if go is not None and len(occ_t) and "occupied_seconds" in occ_t:
            occ_t["vals"] = occ_t["occupied_seconds"] if video_mode else occ_t["occupied_seconds"] / 60.0
            occ_t = occ_t.sort_values("vals", ascending=True).tail(6)
            cols = [C_OCC if v == occ_t["vals"].max() else C_CYAN for v in occ_t["vals"]]
            unit = "s" if video_mode else "min"
            fig2 = go.Figure(go.Bar(
                y=[f"T{int(t)}" for t in occ_t["table_id"]], x=occ_t["vals"],
                orientation="h", marker_color=cols,
                hovertemplate=f"Table %{{y}} : %{{x:.1f}} {unit}<extra></extra>"))
            _dark(fig2, height=135,
                  x_title="Occupied time in video (s)" if video_mode else "Dining time (min)")
            st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})
        elif video_mode:
            st.caption("Aucune table detectee occupee pendant cette session video "
                       "(verifie les polygones des tables sur cette vue camera).")
        else:
            st.caption("Aucune table occupee dans le Gold selectionne.")

        avg_dining, guests, staff = "—", "—", "—"
        guests_label = "CLIENT DETECTIONS" if video_mode else "GUEST COUNT"
        if tables_r is not None and len(tables_r):
            if "occupied_seconds" in tables_r:
                occ_only = tables_r[tables_r["last_state"] == "table_occupee"]
                if len(occ_only):
                    mean_s = occ_only["occupied_seconds"].mean()
                    avg_dining = f"{mean_s:.0f}s" if video_mode else f"{mean_s/60:.1f} min"
            if video_mode and vt_stats:
                guests = str(int(vt_stats.get("detections_by_class", {}).get("client", 0)))
            elif "peak_person_count" in tables_r:
                guests = str(int(tables_r["peak_person_count"].sum()))
            if vt_stats:
                staff = str(int(vt_stats.get("detections_by_class", {}).get("serveur", 0)))
            elif "last_server_ts" in tables_r:
                staff = str(int(pd.to_datetime(tables_r["last_server_ts"], errors="coerce").notna().sum()))
        _kpis([
            ("AVG DINING TIME", avg_dining),
            (guests_label, guests),
            ("STAFF ACTIVE", staff),
        ])


def analytics_zone(day, tables_r, vt_stats, has_gold: bool, vt_events=None):
    video_mode = bool(vt_events)
    if video_mode:
        # Les blocs refletent la session video testee (duree reelle en secondes),
        # pas la journee Gold par heures : coherence temporelle garantie.
        tables_r = _video_tables_df(vt_events, table_ids=(vt_stats or {}).get("active_table_ids"))
        day = pd.DataFrame()
    nav_col, main_col = st.columns([0.055, 0.945], gap="small")
    with nav_col:
        st.markdown('<div class="sec-t" style="text-align:center">MENU</div>', unsafe_allow_html=True)
        for i, glyph in enumerate(["▦", "◷", "⚠", "▣", "≋", "⚙", "?"]):
            if st.button(glyph, key=f"nav{i}", help=["Table status", "Wait times", "Alerts",
                                                      "Floor plan / cameras", "Activity",
                                                      "Settings", "Help"][i],
                         use_container_width=True):
                st.session_state["nav_section"] = i
        st.caption("⚙ bas · ? aide")
    with main_col:
        st.markdown(
            '<div class="hdr"><span class="hdr-l">◉ OPERATIONS ANALYTICS</span>'
            '<span class="hdr-r">RESTAURANT LIVE DASHBOARD<span class="live">● LIVE</span></span></div>',
            unsafe_allow_html=True)
        if video_mode:
            st.caption("Mode SESSION VIDEO : Table Status, Alertes et graphiques viennent des events "
                       "de la video testee (duree reelle). Bouton sous la video pour revenir au Gold.")
        elif not has_gold:
            st.warning("Aucune donnee Gold : genere-la avec `python -m scripts.make_mock_data` "
                       "puis `python -m src.spark_medallion`, ou lance le test video a gauche "
                       "puis le Medallion sur les events produits.")
        r1c1, r1c2 = st.columns([0.52, 0.48], gap="medium")
        with r1c1:
            block_table_status(tables_r)
        with r1c2:
            block_alerts(tables_r)
        r2c1, r2c2 = st.columns([0.52, 0.48], gap="medium")
        with r2c1:
            block_wait(day, tables_r, vt_events=vt_events, vt_stats=vt_stats)
        with r2c2:
            block_activity(day, tables_r, vt_stats, vt_events=vt_events)


# ---------------------------------------------------------------------------
# Page principale
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Smart Resto 360 — Live Dashboard", layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)

    hourly, tables, source = load_gold()
    has_gold = not (hourly.empty or tables.empty)

    day = pd.DataFrame()
    tables_r = tables if has_gold else pd.DataFrame()
    if has_gold:
        restaurants = sorted(hourly["restaurant_id"].unique())
        date_default = len(sorted(hourly["date"].unique())) - 1
        restaurant = st.sidebar.selectbox("Restaurant", restaurants)
        dates = sorted(hourly["date"].unique())
        date = st.sidebar.selectbox("Date", dates, index=date_default)
        day = hourly[(hourly["restaurant_id"] == restaurant) & (hourly["date"] == date)].sort_values("hour")
        tables_r = tables[tables["restaurant_id"] == restaurant].copy()
    st.sidebar.markdown(
        f"**SMART RESTO 360**\n\nSource Gold : `{source}`\n\n"
        "Demo : mock → `python -m scripts.make_mock_data` + `python -m src.spark_medallion` · "
        "reel → test video (gauche) → `python -m src.spark_medallion --bronze data/events.jsonl`",
        unsafe_allow_html=False)

    left, right = st.columns([0.45, 0.55], gap="medium")
    with left:
        vt_stats = video_zone()
    with right:
        analytics_zone(day, tables_r, vt_stats, has_gold,
                       vt_events=st.session_state.get("vt_events"))


if __name__ == "__main__":
    main()
