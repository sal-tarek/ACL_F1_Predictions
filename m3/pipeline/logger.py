"""Per-turn logging (Section 3.b).

One JSON object per line in logs/turns.jsonl. For an in-domain answer there is
one record PER MODEL (same turn number), so latency and tokens are per model.

Required fields: user message, intent, entities, template, Cypher, retrieved
results, prompt, answer, model, latency, token counts.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_FIELDS = (
    "user_message", "intent", "entities", "template", "cypher", "params",
    "results", "prompt", "answer", "model", "latency_s",
    "input_tokens", "output_tokens",
)


class TurnLogger:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def log(self, *, session_id: str, turn: int, event: str, **fields) -> dict:
        """event: answer | no_data | clarification | refusal | rephrase |
        route_prediction | prediction | llm_error"""
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "session_id": session_id,
            "turn": turn,
            "event": event,
        }
        for f in REQUIRED_FIELDS:
            record[f] = fields.pop(f, None)
        record.update(fields)  # extra fields (provenance, error detail, ...)
        with self._lock, self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")
        return record

    def read_all(self) -> list[dict]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
