"""Genere un flux Bronze factice (JSONL) pour tester le pipeline sans camera.

Simule plusieurs jours x heures x tables avec arrivees clients, debarrassage
par un serveur et etats de table V2. Ecrit data/sample_events.jsonl.

Usage:
    python -m scripts.make_mock_data --days 5 --out data/sample_events.jsonl
"""

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import DATA_DIR, RESTAURANT_ID, CAMERA_ID, TABLES


DEMAND = {
    11: 0.20, 12: 0.55, 13: 0.65, 14: 0.50, 15: 0.30, 16: 0.28,
    17: 0.32, 18: 0.45, 19: 0.70, 20: 0.72, 21: 0.58, 22: 0.35, 23: 0.20,
}


def simulate(seed=42, days=30, start_hour=11, end_hour=23, step_min=2):
    rng = random.Random(seed)
    table_ids = list(TABLES.keys())
    start_day = datetime(2026, 11, 24)

    state = {tid: {"occupied_until": None, "cleaning_until": None} for tid in table_ids}
    frame = 0
    events = []

    for d in range(days):
        day = start_day + timedelta(days=d)
        dow = day.weekday()
        week = 1.15 if dow in (4, 5) else (0.85 if dow in (0, 1) else 1.0)
        t = day.replace(hour=start_hour, minute=0)
        end = day.replace(hour=end_hour, minute=0)
        while t <= end:
            base = min(0.95, DEMAND.get(t.hour, 0.2) * week)
            start_prob = min(0.6, base * 0.06)
            for tid in table_ids:
                st = state[tid]
                server_count = 0
                client_count = 0
                occ_until = st["occupied_until"]
                clean_until = st["cleaning_until"]

                if occ_until and t < occ_until:
                    client_count = rng.choice([1, 2, 2, 3, 4])
                    table_state = "table_occupee"
                elif clean_until and t < clean_until:
                    table_state = "table_a_debarrasser"
                    if rng.random() < 0.2:
                        server_count = 1
                        st["cleaning_until"] = t
                elif occ_until and t >= occ_until:
                    st["occupied_until"] = None
                    st["cleaning_until"] = t + timedelta(minutes=rng.choice([4, 6, 8]))
                    table_state = "table_a_debarrasser"
                else:
                    st["cleaning_until"] = None
                    if rng.random() < start_prob:
                        st["occupied_until"] = t + timedelta(minutes=rng.randint(30, 70))
                        client_count = rng.choice([1, 2, 2, 3, 4])
                        table_state = "table_occupee"
                    else:
                        table_state = "table_vide"

                conf = round(rng.uniform(0.30, 0.97), 3)
                events.append(
                    {
                        "event_id": f"evt_{frame}_{tid}",
                        "restaurant_id": RESTAURANT_ID,
                        "camera_id": CAMERA_ID,
                        "table_id": int(tid),
                        "timestamp_event": t.isoformat(timespec="seconds"),
                        "frame": frame,
                        "video_time_s": round(frame * step_min * 60 / len(table_ids), 2),
                        "person_count": client_count + server_count,
                        "client_count": client_count,
                        "server_count": server_count,
                        "is_occupied": int(client_count > 0),
                        "confidence_score": conf,
                        "table_state": table_state,
                        "tracker_ids": list(range(100 + tid, 100 + tid + client_count)),
                        "source": "mock",
                    }
                )
            t += timedelta(minutes=step_min)
            frame += 1

    return events


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--out", default=str(DATA_DIR / "sample_events.jsonl"))
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    events = simulate(seed=args.seed, days=args.days)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"{len(events)} evenements -> {out.resolve()}")


if __name__ == "__main__":
    main()
