from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any


class SessionManager:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def create_session(self, session_id: str, company: str, month: int, year: int) -> dict[str, Any]:
        payload = {
            "session_id": session_id,
            "company": company,
            "month": month,
            "year": year,
            "status": "created",
            "state": "BASE_IMPORTADA",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "base_workbook": None,
            "balancete_workbook": None,
            "detection": {"pending_accounts": [], "known_accounts": 0, "ignored_accounts": 0},
            "treatments": {},
            "manual_inputs": {},
            "simulation": None,
            "exports": [],
        }
        self._write_session(session_id, payload)
        return payload

    def read_session(self, session_id: str) -> dict[str, Any] | None:
        path = self._session_path(session_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def update_base(self, session_id: str, workbook_snapshot) -> dict[str, Any]:
        data = self.read_session(session_id)
        if not data:
            raise FileNotFoundError("Sessão não encontrada.")
        data["base_workbook"] = workbook_snapshot.to_dict()
        data["status"] = "base_uploaded"
        data["state"] = "BASE_IMPORTADA"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def update_balancete(self, session_id: str, workbook_snapshot) -> dict[str, Any]:
        data = self.read_session(session_id)
        if not data:
            raise FileNotFoundError("Sessão não encontrada.")
        data["balancete_workbook"] = workbook_snapshot.to_dict()
        data["status"] = "ready" if data.get("base_workbook") else "balancete_uploaded"
        data["state"] = "BASE_IMPORTADA"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def update_detection(self, session_id: str, detection: dict[str, Any]) -> dict[str, Any]:
        data = self._require_session(session_id)
        data["detection"] = detection
        data["state"] = "TRATAMENTO_PENDENTE" if detection.get("pending_accounts") else "BASE_IMPORTADA"
        data["status"] = "crossed"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def save_treatments(self, session_id: str, treatments: list[dict[str, Any]]) -> dict[str, Any]:
        data = self._require_session(session_id)
        current = data.setdefault("treatments", {})
        for decision in treatments:
            account = str(decision.get("account") or "").strip()
            if not account:
                continue
            current[account] = {
                "account": account,
                "destination": decision.get("destination") or "",
                "group": decision.get("group") or "",
                "position_rule": decision.get("position_rule") or "append_to_group",
                "notes": decision.get("notes") or "",
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }
        data["state"] = "TRATAMENTO_PENDENTE"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def save_manual_inputs(self, session_id: str, manual_inputs: dict[str, Any]) -> dict[str, Any]:
        data = self._require_session(session_id)
        data["manual_inputs"] = manual_inputs or {}
        data["manual_inputs_status"] = "MANUAL_INPUTS_SAVED_FOR_MEMORY_SIMULATION"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def update_simulation(self, session_id: str, simulation: dict[str, Any]) -> dict[str, Any]:
        data = self._require_session(session_id)
        data["simulation"] = simulation
        data["state"] = "SIMULACAO_CONSOLIDADA"
        data["status"] = "simulated"
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def cache_viewer_sheet(self, session_id: str, sheet_name: str, sheet: dict[str, Any]) -> dict[str, Any]:
        data = self._require_session(session_id)
        simulation = data.setdefault("simulation", {})
        viewer_sheets = simulation.setdefault("viewer_sheets", {})
        viewer_sheets[sheet_name] = {
            "sheet": sheet,
            "cached_at": datetime.now().isoformat(timespec="seconds"),
        }
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def add_export(self, session_id: str, export_payload: dict[str, Any]) -> dict[str, Any]:
        data = self._require_session(session_id)
        data.setdefault("exports", []).append(export_payload)
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        self._write_session(session_id, data)
        return data

    def _session_path(self, session_id: str) -> Path:
        return self.base_dir / f"{session_id}.json"

    def _require_session(self, session_id: str) -> dict[str, Any]:
        data = self.read_session(session_id)
        if not data:
            raise FileNotFoundError("Sessão não encontrada.")
        return data

    def _write_session(self, session_id: str, payload: dict[str, Any]) -> None:
        path = self._session_path(session_id)
        text = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
        tmp_path = path.with_name(f"{path.name}.{datetime.now().strftime('%Y%m%d%H%M%S%f')}.tmp")
        last_error: PermissionError | None = None
        for attempt in range(6):
            try:
                tmp_path.write_text(text, encoding="utf-8")
                tmp_path.replace(path)
                return
            except PermissionError as exc:
                last_error = exc
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except OSError:
                    pass
                time.sleep(0.15 * (attempt + 1))
        if last_error:
            raise last_error
