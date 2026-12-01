"""Schema evenement Bronze (V2) partage par inference, Kafka et Spark."""

from dataclasses import dataclass, asdict, field, fields
from datetime import datetime
import uuid

TABLE_STATES = ("table_vide", "table_occupee", "table_a_debarrasser")

REQUIRED = (
    "restaurant_id",
    "camera_id",
    "table_id",
    "timestamp_event",
    "is_occupied",
)


@dataclass
class TableEvent:
    restaurant_id: str
    camera_id: str
    table_id: int
    timestamp_event: str
    frame: int = 0
    video_time_s: float = 0.0
    person_count: int = 0
    client_count: int = 0
    server_count: int = 0
    is_occupied: int = 0
    confidence_score: float = 0.0
    table_state: str = "table_vide"
    tracker_ids: list = field(default_factory=list)
    source: str = "rtsp"
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return asdict(self)


def build_event(**kwargs) -> dict:
    return TableEvent(**kwargs).to_dict()


def validate(event: dict) -> bool:
    for key in REQUIRED:
        if key not in event:
            raise ValueError(f"champ manquant: {key}")
    if event["table_state"] not in TABLE_STATES:
        raise ValueError(f"table_state invalide: {event['table_state']}")
    return True


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def event_field_names():
    return [f.name for f in fields(TableEvent)]
