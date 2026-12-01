"""Sem.6 - Pipeline Medallion PySpark: Bronze (JSONL) -> Silver -> Gold.

Bronze : evenements bruts (JSONL issu de Kafka/inference).
Silver : filtre du bruit (confiance < seuil), typage, recalcul des durees.
Gold   : KPIs metier (occupation par heure, rotation par table) -> JSON + MongoDB.

Usage:
    python -m src.spark_medallion --bronze data/sample_events.jsonl
    python -m src.spark_medallion --bronze data/sample_events.jsonl --write-mongo
    python -m src.spark_medallion --bronze data/sample_events.jsonl --engine pandas
"""

import argparse
import json
from pathlib import Path

from src.config import (
    GOLD_HOURLY_FILE,
    GOLD_TABLES_FILE,
    MONGO_DB,
    MONGO_GOLD_HOURLY,
    MONGO_GOLD_TABLES,
    MONGO_URI,
    SAMPLE_EVENTS_FILE,
)


def _write_json(df_pandas, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    df_pandas.to_json(path, orient="records", indent=2, force_ascii=False)
    print(f"Gold -> {Path(path).resolve()} ({len(df_pandas)} lignes)")


def _push_mongo(hourly_df, tables_df, uri, db, client=None):
    if client is None:
        try:
            from pymongo import MongoClient
        except ImportError as exc:
            raise SystemExit("pymongo manquant. Installe: pip install pymongo") from exc
        client = MongoClient(uri)
    db_ = client[db]
    h = json.loads(hourly_df.to_json(orient="records", force_ascii=False))
    t = json.loads(tables_df.to_json(orient="records", force_ascii=False))
    db_[MONGO_GOLD_HOURLY].delete_many({})
    db_[MONGO_GOLD_TABLES].delete_many({})
    if h:
        db_[MONGO_GOLD_HOURLY].insert_many(h)
    if t:
        db_[MONGO_GOLD_TABLES].insert_many(t)
    print(f"MongoDB {uri}/{db}: {len(h)} hourly + {len(t)} tables inseres")
    return h, t


def run_spark(args):
    from pyspark.sql import SparkSession, functions as F, Window

    spark = (
        SparkSession.builder.appName("smart_resto_medallion")
        .master(args.master)
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    bronze = spark.read.json(str(args.bronze))
    silver = (
        bronze.withColumn("event_ts", F.to_timestamp("timestamp_event"))
        .withColumn("date", F.to_date("event_ts"))
        .withColumn("hour", F.hour("event_ts"))
        .filter(F.col("confidence_score") >= args.conf_min)
    )

    gold_hourly = silver.groupBy("restaurant_id", "date", "hour").agg(
        F.count("*").alias("events"),
        F.round(F.avg("is_occupied"), 3).alias("occupancy_rate"),
        F.round(F.avg("person_count"), 2).alias("avg_person_count"),
        F.max("person_count").alias("peak_person_count"),
        F.round(F.avg("confidence_score"), 3).alias("avg_confidence"),
        F.sum(F.when(F.col("table_state") == "table_a_debarrasser", 1).otherwise(0)).alias(
            "debarrasser_events"
        ),
    )

    w = Window.partitionBy("restaurant_id", "table_id").orderBy("event_ts", "frame")
    silver_t = silver.withColumn("prev_state", F.lag("table_state").over(w)).withColumn(
        "turnover",
        F.when(
            (F.col("table_state") == "table_a_debarrasser")
            & (F.coalesce(F.col("prev_state"), F.lit("")) != "table_a_debarrasser"),
            1,
        ).otherwise(0),
    )

    w_last = Window.partitionBy("restaurant_id", "table_id").orderBy(
        F.col("event_ts").desc(), F.col("frame").desc()
    )
    last_state = (
        silver_t.withColumn("rn", F.row_number().over(w_last))
        .filter(F.col("rn") == 1)
        .select("restaurant_id", "table_id", F.col("table_state").alias("last_state"))
    )

    last_seen = silver.groupBy("restaurant_id", "table_id").agg(
        F.max("event_ts").alias("last_seen_ts")
    )
    last_server = (
        silver.filter(F.col("server_count") > 0)
        .groupBy("restaurant_id", "table_id")
        .agg(F.max("event_ts").alias("last_server_ts"))
    )

    gold_tables = (
        silver_t.groupBy("restaurant_id", "table_id")
        .agg(
            F.count("*").alias("events"),
            F.sum("is_occupied").alias("occupied_events"),
            F.round(F.avg("is_occupied"), 3).alias("occupancy_rate"),
            F.round(F.avg("person_count"), 2).alias("avg_person_count"),
            F.max("person_count").alias("peak_person_count"),
            F.sum("turnover").alias("turnover_count"),
            F.round(F.sum("is_occupied") * args.sample_interval, 1).alias("occupied_seconds"),
        )
        .join(last_state, ["restaurant_id", "table_id"], "left")
        .join(last_seen, ["restaurant_id", "table_id"], "left")
        .join(last_server, ["restaurant_id", "table_id"], "left")
    )

    gold_hourly = gold_hourly.withColumn("date", F.col("date").cast("string"))
    gold_tables = (
        gold_tables.withColumn("last_seen_ts", F.col("last_seen_ts").cast("string"))
        .withColumn("last_server_ts", F.col("last_server_ts").cast("string"))
    )
    hpdf = gold_hourly.toPandas().sort_values(["date", "hour"]).reset_index(drop=True)
    tpdf = gold_tables.toPandas().sort_values(["table_id"]).reset_index(drop=True)

    spark.stop()
    return hpdf, tpdf


def run_pandas(args):
    import pandas as pd

    df = pd.read_json(args.bronze, lines=True)
    df["event_ts"] = pd.to_datetime(df["timestamp_event"])
    df["date"] = df["event_ts"].dt.strftime("%Y-%m-%d")
    df["hour"] = df["event_ts"].dt.hour
    silver = df[df["confidence_score"] >= args.conf_min].copy()

    gh = (
        silver.groupby(["restaurant_id", "date", "hour"])
        .agg(
            events=("table_id", "count"),
            occupancy_rate=("is_occupied", lambda s: round(s.mean(), 3)),
            avg_person_count=("person_count", lambda s: round(s.mean(), 2)),
            peak_person_count=("person_count", "max"),
            avg_confidence=("confidence_score", lambda s: round(s.mean(), 3)),
            debarrasser_events=("table_state", lambda s: int((s == "table_a_debarrasser").sum())),
        )
        .reset_index()
    )

    silver = silver.sort_values(["restaurant_id", "table_id", "event_ts", "frame"])
    silver["prev_state"] = silver.groupby(["restaurant_id", "table_id"])["table_state"].shift(1)
    silver["turnover"] = (
        (silver["table_state"] == "table_a_debarrasser")
        & (silver["prev_state"].fillna("") != "table_a_debarrasser")
    ).astype(int)

    gt = (
        silver.groupby(["restaurant_id", "table_id"])
        .agg(
            events=("table_id", "count"),
            occupied_events=("is_occupied", "sum"),
            occupancy_rate=("is_occupied", lambda s: round(s.mean(), 3)),
            avg_person_count=("person_count", lambda s: round(s.mean(), 2)),
            peak_person_count=("person_count", "max"),
            turnover_count=("turnover", "sum"),
        )
        .reset_index()
    )
    gt["occupied_seconds"] = (gt["occupied_events"] * args.sample_interval).round(1)
    last_state = silver.groupby(["restaurant_id", "table_id"]).tail(1)[
        ["restaurant_id", "table_id", "table_state"]
    ].rename(columns={"table_state": "last_state"})
    last_seen = silver.groupby(["restaurant_id", "table_id"]).agg(
        last_seen_ts=("event_ts", "max")
    )
    last_server = (
        silver[silver["server_count"] > 0]
        .groupby(["restaurant_id", "table_id"])
        .agg(last_server_ts=("event_ts", "max"))
    )
    gt = gt.merge(last_state, on=["restaurant_id", "table_id"], how="left")
    gt = gt.merge(last_seen, on=["restaurant_id", "table_id"], how="left")
    gt = gt.merge(last_server, on=["restaurant_id", "table_id"], how="left")
    gt["last_seen_ts"] = gt["last_seen_ts"].dt.strftime("%Y-%m-%dT%H:%M:%S")
    gt["last_server_ts"] = gt["last_server_ts"].dt.strftime("%Y-%m-%dT%H:%M:%S")
    return gh, gt


def run(args):
    if args.engine == "pandas":
        hourly_df, tables_df = run_pandas(args)
    else:
        try:
            hourly_df, tables_df = run_spark(args)
        except Exception as exc:
            print(f"[warn] PySpark indisponible ({type(exc).__name__}: {exc}). Fallback pandas.")
            hourly_df, tables_df = run_pandas(args)

    _write_json(hourly_df, args.out_hourly)
    _write_json(tables_df, args.out_tables)

    if args.write_mongo:
        _push_mongo(hourly_df, tables_df, args.mongo_uri, args.mongo_db)


def build_parser():
    p = argparse.ArgumentParser(description="Medallion PySpark Bronze -> Silver -> Gold")
    p.add_argument("--bronze", default=str(SAMPLE_EVENTS_FILE))
    p.add_argument("--out-hourly", default=str(GOLD_HOURLY_FILE))
    p.add_argument("--out-tables", default=str(GOLD_TABLES_FILE))
    p.add_argument("--conf-min", type=float, default=0.35)
    p.add_argument("--sample-interval", type=float, default=1.0, help="secondes entre 2 echantillons")
    p.add_argument("--engine", choices=["spark", "pandas"], default="spark")
    p.add_argument("--master", default="local[*]")
    p.add_argument("--write-mongo", action="store_true")
    p.add_argument("--mongo-uri", default=MONGO_URI)
    p.add_argument("--mongo-db", default=MONGO_DB)
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
