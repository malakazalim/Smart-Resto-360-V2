"""Sem.7 - ML predictif: prevision d'affluence (Random Forest) sur la couche Gold.

Lit l'historique Gold (MongoDB si dispo, sinon data/gold_hourly.json), entraine
un RandomForestRegressor pour predire l'occupation (occupancy_rate) par heure
et suggere le staffing (nombre de serveurs) du lendemain.

Usage:
    python -m src.ml_predict
    python -m src.ml_predict --target peak_person_count --out data/predictions.json
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    GOLD_HOURLY_FILE,
    MONGO_DB,
    MONGO_GOLD_HOURLY,
    MONGO_URI,
)


def load_hourly(args):
    if not args.no_mongo:
        try:
            from pymongo import MongoClient

            client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=800)
            client.admin.command("ping")
            rows = list(client[args.mongo_db][MONGO_GOLD_HOURLY].find({}, {"_id": 0}))
            client.close()
            if rows:
                return pd.DataFrame(rows), "MongoDB"
        except Exception:
            pass
    if Path(GOLD_HOURLY_FILE).exists():
        return pd.read_json(GOLD_HOURLY_FILE), "JSON local"
    raise SystemExit("Aucune donnee Gold: lance d'abord src.spark_medallion.")


def build_features(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["dow"] = df["date"].dt.dayofweek
    df["hour"] = df["hour"].astype(int)
    df["is_weekend"] = (df["dow"] >= 5).astype(int)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    return df


def staffing_level(occ_rate):
    if occ_rate < 0.35:
        return 1
    if occ_rate < 0.6:
        return 2
    if occ_rate < 0.8:
        return 3
    return 4


def run(args):
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, r2_score

    df, source = load_hourly(args)
    if "restaurant_id" in df.columns and df["restaurant_id"].nunique() > 1:
        df = df[df["restaurant_id"] == df["restaurant_id"].iloc[0]]

    df = build_features(df)
    feats = ["hour", "dow", "is_weekend", "hour_sin", "hour_cos"]
    target = args.target
    df = df.dropna(subset=[target])

    dates = sorted(df["date"].unique())
    if len(dates) < 2:
        raise SystemExit("Pas assez d'historique pour entrainer (il faut >= 2 jours).")

    def make_model():
        return RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1)

    oof_true, oof_pred = [], []
    for held in dates:
        tr = df[df["date"] != held]
        te = df[df["date"] == held]
        if tr.empty or te.empty:
            continue
        m = make_model().fit(tr[feats], tr[target])
        oof_true.extend(te[target].tolist())
        oof_pred.extend(m.predict(te[feats]).tolist())

    mae = mean_absolute_error(oof_true, oof_pred)
    r2 = r2_score(oof_true, oof_pred) if len(oof_true) > 1 else float("nan")
    print(f"Source: {source} | jours: {len(dates)} | cible: {target}")
    print(f"Validation (leave-one-day-out) : MAE {mae:.4f} | R2 {r2:.3f}")

    model = make_model().fit(df[feats], df[target])

    tomorrow_dow = (int(pd.Timestamp(dates[-1]).dayofweek) + 1) % 7
    hours = sorted(df["hour"].unique())
    future = pd.DataFrame(
        {
            "hour": hours,
            "dow": tomorrow_dow,
            "is_weekend": int(tomorrow_dow >= 5),
        }
    )
    future["hour_sin"] = np.sin(2 * np.pi * future["hour"] / 24)
    future["hour_cos"] = np.cos(2 * np.pi * future["hour"] / 24)
    preds = model.predict(future[feats])
    future["prediction"] = np.clip(preds, 0, None)
    future["serveurs_suggeres"] = [staffing_level(v) for v in future["prediction"]]

    print("\nPrevision du lendemain:")
    print(future[["hour", "prediction", "serveurs_suggeres"]].to_string(index=False))

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(
            json.dumps(future.to_dict("records"), indent=2), encoding="utf-8"
        )
        print(f"\nPredictions -> {Path(args.out).resolve()}")


def build_parser():
    p = argparse.ArgumentParser(description="Random Forest affluence (Gold -> prevision)")
    p.add_argument("--target", default="occupancy_rate", choices=["occupancy_rate", "peak_person_count", "avg_person_count"])
    p.add_argument("--out", default=str(Path(GOLD_HOURLY_FILE).parent / "predictions.json"))
    p.add_argument("--mongo-uri", default=MONGO_URI)
    p.add_argument("--mongo-db", default=MONGO_DB)
    p.add_argument("--no-mongo", action="store_true")
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
