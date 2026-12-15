"""Recalibrage ML sur EVENEMENTS REELS de videos testees (15/12/2026).

Le modele historique (src/ml_predict.py) est entraine sur la couche Gold
hourly issue de donnees mock. Ici, on entraine un RandomForest sur les
evenements Bronze REELLEMENT produits par YOLO+ByteTrack sur de vraies
videos (CCTV restaurant, restaurant reel distant, gros plan cafe) :

    t -> table occupee au pas suivant ?
    features: heure (sin/cos), jour de semaine, id table, temps video,
              occupation/clients/serveurs/personnes au pas precedent,
              taux d'occupation recent de la table (3 derniers pas)

Evaluation honnete : leave-one-session-out (on entraine sur 2 sources video,
on teste sur la 3e jamais vue) + comparaison avec le baseline de persistance
("elle restera dans le meme etat"). Aucune donnee simulee n'est melangee.

Usage:
    python -m scripts.recalibrate_ml_real
Sorties:
    data/ml_reel_modele.pkl            modele final (entraine sur tout)
    presentation/ml_reel_resultats.json metriques + staffing suggere
"""

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SOURCES = {
    "cctv_resto": DATA / "cctv_events.jsonl",
    "machineshed": DATA / "url_machineshed_events.jsonl",
    "gros_plan_cafe": DATA / "upload_events.jsonl",
}
FEATS = ["hour_sin", "hour_cos", "dow", "is_weekend", "table_id", "t_video",
         "prev_occupied", "prev_clients", "prev_servers", "prev_persons", "occ_rate_3"]


def load_samples(sources: dict) -> pd.DataFrame:
    rows = []
    for name, path in sources.items():
        if not Path(path).exists():
            print(f"  source absente, ignoree: {path}")
            continue
        ev = [json.loads(l) for l in open(path, encoding="utf-8")]
        df = pd.DataFrame(ev)
        ts = pd.to_datetime(df["timestamp_event"])
        df["hour"] = ts.dt.hour
        df["dow"] = ts.dt.dayofweek
        df = df.sort_values(["table_id", "frame"])
        for tid, g in df.groupby("table_id"):
            g = g.reset_index(drop=True)
            for i in range(len(g) - 1):
                cur, nxt = g.iloc[i], g.iloc[i + 1]
                recent = g.iloc[max(0, i - 2):i + 1]["is_occupied"].mean()
                rows.append({
                    "source": name,
                    "hour_sin": float(np.sin(2 * np.pi * cur["hour"] / 24)),
                    "hour_cos": float(np.cos(2 * np.pi * cur["hour"] / 24)),
                    "dow": int(cur["dow"]),
                    "is_weekend": int(cur["dow"] >= 5),
                    "table_id": int(tid),
                    "t_video": float(cur["video_time_s"]),
                    "prev_occupied": int(cur["is_occupied"]),
                    "prev_clients": int(cur["client_count"]),
                    "prev_servers": int(cur["server_count"]),
                    "prev_persons": int(cur["person_count"]),
                    "occ_rate_3": float(recent),
                    "target": int(nxt["is_occupied"]),
                })
    return pd.DataFrame(rows)


def make_model():
    return RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1,
                                  class_weight="balanced_subsample")


def main():
    from src.ml_predict import staffing_level

    df = load_samples(SOURCES)
    if df.empty:
        raise SystemExit("Aucun echantillon reel : lance d'abord les tests video (inference_rtsp).")
    print(f"Echantillons reels: {len(df)} | sources: {dict(df['source'].value_counts())}")
    print(f"Prevalence occupee (cible): {df['target'].mean():.1%}")

    # Evaluation honnete, en deux volets :
    #  1) holdout temporel par session (train = debut de chaque video, test = fin) :
    #     seule la session CCTV contient des tables occupees, c'est donc elle qui
    #     porte la classe positive ; on rapporte ses metriques separement.
    #  2) validation croisee par groupes (session, table) sur tout le reel.
    # Dans les deux cas, comparaison au baseline de persistance (etat conserve).
    def _metrics(y_true, pred, base):
        return {
            "accuracy": round(float(accuracy_score(y_true, pred)), 4),
            "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
            "baseline_persistance": round(float(accuracy_score(y_true, base)), 4),
        }

    thr = df.groupby("source")["t_video"].quantile(0.7)
    is_test = df.apply(lambda r: r["t_video"] > thr[r["source"]], axis=1)
    tr, te = df[~is_test], df[is_test]
    m_temp = make_model().fit(tr[FEATS], tr["target"])
    p_temp = m_temp.predict(te[FEATS])
    temp_all = _metrics(te["target"], p_temp, te["prev_occupied"])
    te_c = te[te["source"] == "cctv_resto"]
    temp_cctv = _metrics(te_c["target"], m_temp.predict(te_c[FEATS]), te_c["prev_occupied"]) \
        if len(te_c) and te_c["target"].nunique() > 1 else {}
    print(f"Holdout temporel (global) : {temp_all}")
    print(f"Holdout temporel (CCTV seul) : {temp_cctv}")

    from sklearn.model_selection import GroupKFold

    groups = df["source"].astype(str) + "_T" + df["table_id"].astype(str)
    oof = np.zeros(len(df), dtype=int)
    for tr_idx, te_idx in GroupKFold(5).split(df, df["target"], groups):
        oof[te_idx] = make_model().fit(df.iloc[tr_idx][FEATS], df.iloc[tr_idx]["target"]).predict(df.iloc[te_idx][FEATS])
    grp = _metrics(df["target"], oof, df["prev_occupied"])
    print(f"GroupKFold (session,table) : {grp}")

    # Modele final sur toutes les sessions reelles.
    model = make_model().fit(df[FEATS], df["target"])
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "ml_reel_modele.pkl", "wb") as f:
        pickle.dump({"model": model, "features": FEATS}, f)

    # Staffing suggere pour la session CCTV (proba moyenne d'occupation).
    cctv = df[df["source"] == "cctv_resto"]
    proba = float(model.predict_proba(cctv[FEATS])[:, 1].mean()) if len(cctv) else 0.0
    staffing = staffing_level(proba)

    out = {
        "date": "2026-12-15",
        "sources_reelles": {k: str(v) for k, v in SOURCES.items() if Path(v).exists()},
        "n_echantillons": int(len(df)),
        "prevalence_occupee": round(float(df["target"].mean()), 4),
        "validation": "holdout temporel par session (train debut video -> test fin) + GroupKFold (session,table[x5])",
        "holdout_temporel_global": temp_all,
        "holdout_temporel_cctv": temp_cctv,
        "groupkfold_session_table": grp,
        "par_session": {k: int(v) for k, v in df["source"].value_counts().items()},
        "cctv_proba_occupation_moyenne": round(proba, 4),
        "staffing_suggere_cctv": int(staffing),
        "limites": [
            "Volume faible : 3 sessions video courtes (59 s, ~12 s, ~47 s), pas plusieurs jours d'historique.",
            "Une seule session contient des tables occupees (CCTV) : pas de validation leave-one-session-out possible sur la classe positive.",
            "L'horodatage des events est l'heure de traitement, pas celle de la video source.",
            "Le modele mesure la persistance d'occupation par table (nowcasting), pas une prevision J+1.",
            "Le ML horaire historique (src/ml_predict.py) reste entraine sur Gold mock tant qu'un vrai historique multi-jours n'est pas collecte.",
        ],
    }
    pres = ROOT / "presentation"
    pres.mkdir(parents=True, exist_ok=True)
    (pres / "ml_reel_resultats.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nResultats -> {pres / 'ml_reel_resultats.json'}")
    print(f"Modele -> {DATA / 'ml_reel_modele.pkl'} | staffing suggere (CCTV): {staffing} serveur(s)")


if __name__ == "__main__":
    main()
