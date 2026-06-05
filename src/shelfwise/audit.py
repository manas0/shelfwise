from __future__ import annotations

import json
import sqlite3
from typing import Any


def log_event(
    conn: sqlite3.Connection,
    *,
    action: str,
    entity_type: str,
    entity_id: str | int,
    payload: dict[str, Any] | None = None,
    actor: str = "system",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_log(actor, action, entity_type, entity_id, payload_json)
        VALUES (?, ?, ?, ?, ?)
        """,
        (actor, action, entity_type, str(entity_id), json.dumps(payload or {}, sort_keys=True)),
    )
