"""Sem.5 - Producer Kafka: rejoue un JSONL (Bronze) vers le topic Kafka.

Permet de tester tout le pipeline en aval SANS modele ni camera: on utilise
data/sample_events.jsonl comme flux d'evenements simule.

Usage:
    python -m src.kafka_producer --file data/sample_events.jsonl --rate 20
    python -m src.kafka_producer --file data/events.jsonl --loop
"""

import argparse
import json
import time
from pathlib import Path

from src.config import KAFKA_BOOTSTRAP, KAFKA_TOPIC, SAMPLE_EVENTS_FILE


def run(args):
    try:
        from kafka import KafkaProducer
    except ImportError as exc:
        raise SystemExit("kafka-python manquant. Installe: pip install kafka-python") from exc

    path = Path(args.file)
    if not path.exists():
        raise SystemExit(f"Fichier introuvable: {path}")

    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap.split(","),
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        key_serializer=lambda k: str(k).encode("utf-8") if k is not None else None,
        linger_ms=5,
    )
    print(f"Kafka: {args.bootstrap} | topic: {args.topic}")

    delay = 1.0 / args.rate if args.rate > 0 else 0.0
    sent = 0
    try:
        while True:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    event = json.loads(line)
                    producer.send(
                        args.topic,
                        key=event.get("restaurant_id"),
                        value=event,
                    )
                    sent += 1
                    if delay:
                        time.sleep(delay)
            producer.flush()
            print(f"Rejoue: {sent} evenements")
            if not args.loop:
                break
    finally:
        producer.flush()
        producer.close()
        print(f"Termine: {sent} evenements envoyes sur '{args.topic}'")


def build_parser():
    p = argparse.ArgumentParser(description="Rejoue un JSONL vers Kafka")
    p.add_argument("--file", default=str(SAMPLE_EVENTS_FILE))
    p.add_argument("--topic", default=KAFKA_TOPIC)
    p.add_argument("--bootstrap", default=KAFKA_BOOTSTRAP)
    p.add_argument("--rate", type=float, default=50.0, help="evenements/seconde (0 = max)")
    p.add_argument("--loop", action="store_true")
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
