"""Sem.7 (maquette) - Dashboard Streamlit Smart Resto 360.

Lit la couche Gold depuis MongoDB si dispo, sinon depuis les JSON locaux
(data/gold_hourly.json + data/gold_tables.json). Fonctionne donc SANS Mongo.

Lancer:
    streamlit run src/dashboard.py
"""

import json
from pathlib import Path

import pandas as pd

try:
    import streamlit as st
except ImportError:  # pragma: no cover
    raise SystemExit(
        "Streamlit manquant. Installe: pip install streamlit\n"
        "Puis lance: streamlit run src/dashboard.py"
    )

from src.config import (
    GOLD_HOURLY_FILE,
    GOLD_TABLES_FILE,
    MONGO_DB,
    MONGO_GOLD_HOURLY,
    MONGO_GOLD_TABLES,
    MONGO_URI,
)

STATE_COLOR = {
    "table_vide": "#2e7d32",
    "table_occupee": "#ef6c00",
    "table_a_debarrasser": "#c62828",
}
STATE_LABEL = {
    "table_vide": "Libre",
    "table_occupee": "Occupee",
    "table_a_debarrasser": "A debarrasser",
}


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


def render_plan(tables: pd.DataFrame):
    cols = st.columns(len(tables))
    for col, (_, row) in zip(cols, tables.iterrows()):
        state = row.get("last_state", "table_vide")
        color = STATE_COLOR.get(state, "#555555")
        label = STATE_LABEL.get(state, state)
        with col:
            st.markdown(
                f"""
                <div style="background:{color};padding:18px;border-radius:12px;
                            text-align:center;color:white;font-weight:600;">
                    Table {int(row['table_id'])}<br>
                    <span style="font-size:22px;">{label}</span><br>
                    <span style="font-size:13px;opacity:.9;">
                        occupation {row.get('occupancy_rate', 0):.0%} ·
                        rotation {int(row.get('turnover_count', 0))}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )


def main():
    st.set_page_config(page_title="Smart Resto 360", layout="wide")
    st.title("Smart Resto 360 - Pilotage salle temps reel")

    hourly, tables, source = load_gold()
    if hourly.empty or tables.empty:
        st.error(
            "Aucune donnee Gold. Genere-la avec:\n\n"
            "```\npython -m scripts.make_mock_data\npython -m src.spark_medallion\n```"
        )
        st.stop()

    st.caption(f"Source de donnees: {source}")

    restaurants = sorted(hourly["restaurant_id"].unique())
    restaurant = st.sidebar.selectbox("Restaurant", restaurants)
    hourly_r = hourly[hourly["restaurant_id"] == restaurant].copy()
    tables_r = tables[tables["restaurant_id"] == restaurant].copy()

    dates = sorted(hourly_r["date"].unique())
    date = st.sidebar.selectbox("Date", dates, index=len(dates) - 1)
    day = hourly_r[hourly_r["date"] == date].sort_values("hour")

    total_tables = len(tables_r)
    occupied = int((tables_r["last_state"] == "table_occupee").sum())
    to_clean = int((tables_r["last_state"] == "table_a_debarrasser").sum())
    avg_occ = float(day["occupancy_rate"].mean()) if not day.empty else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tables", total_tables)
    c2.metric("Occupees", occupied)
    c3.metric("A debarrasser", to_clean)
    c4.metric("Occupation moy.", f"{avg_occ:.0%}")

    st.subheader("Plan de salle")
    render_plan(tables_r.sort_values("table_id"))

    st.subheader("Affluence par heure")
    st.bar_chart(day.set_index("hour")["occupancy_rate"], use_container_width=True)
    st.line_chart(day.set_index("hour")["avg_person_count"], use_container_width=True)

    st.subheader("Alertes metier")
    from src.alerts import compute_alerts

    alerts = compute_alerts(tables_r)
    if not alerts:
        st.success("Aucune alerte.")
    else:
        for a in alerts:
            show = st.error if a["severity"] == "high" else st.warning
            show(a["message"])

    st.subheader("Detail Gold par table")
    st.dataframe(tables_r.sort_values("table_id"), use_container_width=True, hide_index=True)

    st.subheader("Evolution horaire (jour selectionne)")
    st.dataframe(day, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
