"""Regles metier d'alertes (V2) calculees sur la couche Gold.

Alertes:
  - rotation_critique : table passee a `table_a_debarrasser` (a nettoyer).
  - table_inactive    : table `table_occupee` sans passage de serveur depuis
                        plus de `inactive_minutes` (service oublie).

Usage:
    python -m src.alerts
"""

import argparse
from pathlib import Path

import pandas as pd

from src.config import GOLD_TABLES_FILE

INACTIVE_MINUTES = 20


def compute_alerts(tables_df, ref_ts=None, inactive_minutes=INACTIVE_MINUTES):
    if tables_df is None or len(tables_df) == 0:
        return []

    df = tables_df.reset_index(drop=True).copy()
    seen = pd.to_datetime(df.get("last_seen_ts"), errors="coerce")
    server = pd.to_datetime(df.get("last_server_ts"), errors="coerce")

    ref = pd.to_datetime(ref_ts) if ref_ts is not None else seen.max()
    if pd.isna(ref):
        ref = pd.Timestamp.utcnow().tz_localize(None)

    alerts = []
    for i in range(len(df)):
        row = df.iloc[i]
        state = row.get("last_state")
        table_id = int(row.get("table_id"))
        restaurant_id = row.get("restaurant_id")

        if state == "table_a_debarrasser":
            alerts.append(
                {
                    "type": "rotation_critique",
                    "severity": "high",
                    "restaurant_id": restaurant_id,
                    "table_id": table_id,
                    "minutes_since_server": None,
                    "message": f"Table {table_id} a debarrasser (rotation critique).",
                }
            )
        elif state == "table_occupee":
            last_server = server.iloc[i]
            if pd.isna(last_server):
                minutes = None
                is_inactive = True
            else:
                minutes = round(float((ref - last_server).total_seconds() / 60.0), 1)
                is_inactive = minutes >= inactive_minutes
            if is_inactive:
                alerts.append(
                    {
                        "type": "table_inactive",
                        "severity": "medium",
                        "restaurant_id": restaurant_id,
                        "table_id": table_id,
                        "minutes_since_server": minutes,
                        "message": (
                            f"Table {table_id} occupee sans passage de serveur depuis "
                            f"{'inconnu' if minutes is None else str(minutes) + ' min'} "
                            "(service oublie)."
                        ),
                    }
                )
    return alerts


def summarize(alerts):
    if not alerts:
        return "Aucune alerte."
    lines = [f"{len(alerts)} alerte(s):"]
    for a in alerts:
        lines.append(f"  [{a['severity']}] {a['type']} - table {a['table_id']} : {a['message']}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="Alertes metier depuis Gold")
    p.add_argument("--gold", default=str(GOLD_TABLES_FILE))
    p.add_argument("--inactive-minutes", type=float, default=INACTIVE_MINUTES)
    args = p.parse_args()

    path = Path(args.gold)
    if not path.exists():
        raise SystemExit(f"Gold introuvable: {path} (lance src.spark_medallion)")
    df = pd.read_json(path)
    print(summarize(compute_alerts(df, inactive_minutes=args.inactive_minutes)))


if __name__ == "__main__":
    main()
