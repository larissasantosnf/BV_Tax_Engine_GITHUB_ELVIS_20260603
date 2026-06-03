from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class AuditLogger:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def log(self, session_id: str, level: str, message: str, context: dict[str, Any] | None = None) -> None:
        entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "session_id": session_id,
            "level": level,
            "message": message,
            "context": context or {},
        }
        log_path = self.base_dir / f"{session_id}.jsonl"
        with log_path.open("a", encoding="utf-8") as handler:
            handler.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def read_logs(self, session_id: str) -> list[dict[str, Any]]:
        log_path = self.base_dir / f"{session_id}.jsonl"
        if not log_path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(json.loads(line))
        return entries
