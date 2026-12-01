"""Sem.5 - Consumer Kafka: lit un topic et ecrit les evenements en JSONL.

Utilise pour materialiser la couche Bronze sur disque (avant traitement PySpark)
ou pour verifier que le producer fonctionne.

Usage:
    python -m src.kafka_consumer --out data/bronze_from_kafka.jsonl --max 500
"""

import argparse
import json
from pathlib import Path

from src.config import DATA_DIR, KAFKA_BOOTSTRAP, KAFKA_TOPIC


def run(args):
    try:
        from kafka import KafkaConsumer
    except ImportError as exc:
        raise SystemExit("kafka-python manquant. Installe: pip install kafka-python") from exc

    consumer = KafkaConsumer(
        args.topic,
        bootstrap_servers=args.bootstrap.split(","),
        group_id=args.group,
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    print(f"Ecoute {args.topic} sur {args.bootstrap} -> {out}")

    n = 0
    with open(out, "w", encoding="utf-8") as f:
        try:
            for msg in consumer:
                f.write(json.dumps(msg.value, ensure_ascii=False) + "\n")
                f.flush()
                n += 1
                if args.max and n >= args.max:
                    break
        except KeyboardInterrupt:
            pass
        finally:
            consumer.close()
    print(f"Termine: {n} evenements ecrits")


def build_parser():
    p = argparse.ArgumentParser(description="Consomme Kafka -> JSONL")
    p.add_argument("--topic", default=KAFKA_TOPIC)
    p.add_argument("--bootstrap", default=KAFKA_BOOTSTRAP)
    p.add_argument("--group", default="smart-resto-consumer")
    p.add_argument("--out", default=str(DATA_DIR / "bronze_from_kafka.jsonl"))
    p.add_argument("--max", type=int, default=0)
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
