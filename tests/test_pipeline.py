"""Tests de validation logique du pipeline Smart Resto 360 (V2).

Lancer depuis smart_resto_360/:
    python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import SAMPLE_EVENTS_FILE, TABLES
from src.schema import build_event, validate
from src.inference_rtsp import TableStateMachine, point_in_polygon, scale_tables
from src.spark_medallion import run_pandas, _push_mongo
from src.alerts import compute_alerts
from src.ml_predict import build_features, staffing_level


class TestSchema(unittest.TestCase):
    def test_build_and_validate(self):
        ev = build_event(
            restaurant_id="resto_01",
            camera_id="cam_01",
            table_id=3,
            timestamp_event="2026-12-01T12:00:00",
            client_count=2,
            is_occupied=1,
            table_state="table_occupee",
        )
        self.assertTrue(validate(ev))
        self.assertEqual(ev["table_id"], 3)
        self.assertIn("event_id", ev)

    def test_invalid_state(self):
        ev = build_event(
            restaurant_id="r",
            camera_id="c",
            table_id=1,
            timestamp_event="2026-12-01T12:00:00",
            table_state="inconnu",
        )
        with self.assertRaises(ValueError):
            validate(ev)


class TestSem4StateMachine(unittest.TestCase):
    def test_geometry_scale_and_polygon(self):
        scaled = scale_tables({1: [(0, 0), (100, 0), (100, 100), (0, 100)]}, (1000, 1000), (500, 500))
        self.assertEqual(scaled[1][2], (50, 50))
        self.assertTrue(point_in_polygon(50, 50, [(0, 0), (100, 0), (100, 100), (0, 100)]))
        self.assertFalse(point_in_polygon(150, 50, [(0, 0), (100, 0), (100, 100), (0, 100)]))

    def test_transitions(self):
        sm = TableStateMachine({1: [(0, 0)]}, min_dwell_s=1800, grace_s=20)
        self.assertEqual(sm.update(1, 2, 0, 0), "table_occupee")
        self.assertEqual(sm.update(1, 2, 0, 1740), "table_occupee")
        self.assertEqual(sm.update(1, 0, 0, 1800), "table_occupee")
        self.assertEqual(sm.update(1, 0, 0, 1860), "table_a_debarrasser")
        self.assertEqual(sm.update(1, 0, 1, 1900), "table_vide")


class TestSem6Medallion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        args = SimpleNamespace(
            bronze=str(SAMPLE_EVENTS_FILE), conf_min=0.35, sample_interval=1.0
        )
        cls.hourly, cls.tables = run_pandas(args)

    def test_hourly_columns_and_rows(self):
        self.assertGreater(len(self.hourly), 0)
        for col in ["restaurant_id", "date", "hour", "occupancy_rate", "peak_person_count"]:
            self.assertIn(col, self.hourly.columns)

    def test_tables_columns(self):
        self.assertEqual(len(self.tables), len(TABLES))
        for col in ["table_id", "occupancy_rate", "turnover_count", "last_state",
                    "last_seen_ts", "last_server_ts"]:
            self.assertIn(col, self.tables.columns)
        self.assertTrue(self.tables["last_state"].isin(
            ["table_vide", "table_occupee", "table_a_debarrasser"]).all())

    def test_mongo_push_with_mongomock(self):
        import mongomock

        client = mongomock.MongoClient()
        h, t = _push_mongo(self.hourly, self.tables, "mongodb://test", "test_db", client=client)
        db = client["test_db"]
        self.assertEqual(db["gold_hourly"].count_documents({}), len(h))
        self.assertEqual(db["gold_tables"].count_documents({}), len(t))


class TestSem7Alerts(unittest.TestCase):
    def test_rotation_and_inactive(self):
        df = pd.DataFrame(
            [
                {
                    "restaurant_id": "r", "table_id": 1, "last_state": "table_a_debarrasser",
                    "last_seen_ts": "2026-12-01T14:00:00", "last_server_ts": "2026-12-01T13:30:00",
                },
                {
                    "restaurant_id": "r", "table_id": 2, "last_state": "table_occupee",
                    "last_seen_ts": "2026-12-01T14:00:00", "last_server_ts": "2026-12-01T13:00:00",
                },
                {
                    "restaurant_id": "r", "table_id": 3, "last_state": "table_occupee",
                    "last_seen_ts": "2026-12-01T14:00:00", "last_server_ts": "2026-12-01T13:55:00",
                },
                {
                    "restaurant_id": "r", "table_id": 4, "last_state": "table_vide",
                    "last_seen_ts": "2026-12-01T14:00:00", "last_server_ts": None,
                },
            ]
        )
        alerts = compute_alerts(df, ref_ts="2026-12-01T14:00:00", inactive_minutes=20)
        types = {(a["table_id"], a["type"]) for a in alerts}
        self.assertIn((1, "rotation_critique"), types)
        self.assertIn((2, "table_inactive"), types)
        self.assertNotIn((3, "table_inactive"), types)
        self.assertNotIn((4, "rotation_critique"), types)

    def test_empty(self):
        self.assertEqual(compute_alerts(pd.DataFrame()), [])


class TestSem7ML(unittest.TestCase):
    def test_features_and_staffing(self):
        df = pd.DataFrame(
            [{"date": "2026-12-01", "hour": 12, "occupancy_rate": 0.5, "peak_person_count": 3}]
        )
        out = build_features(df)
        for col in ["dow", "is_weekend", "hour_sin", "hour_cos"]:
            self.assertIn(col, out.columns)
        self.assertEqual(staffing_level(0.1), 1)
        self.assertEqual(staffing_level(0.9), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
