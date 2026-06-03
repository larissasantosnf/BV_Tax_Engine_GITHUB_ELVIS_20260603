from __future__ import annotations

from typing import Any

from config import TREATMENT_DESTINATIONS


class TreatmentEngine:
    def merge_decisions(self, pending_accounts: list[dict[str, Any]], treatments: dict[str, Any]) -> list[dict[str, Any]]:
        result = []
        for account in pending_accounts:
            code = account["account"]
            decision = treatments.get(code, {})
            result.append({
                **account,
                "destination": decision.get("destination") or account.get("destination") or "",
                "group": decision.get("group") or account.get("group") or "",
                "position_rule": decision.get("position_rule") or account.get("position_rule") or "append_to_group",
                "notes": decision.get("notes") or "",
                "status": self._status_for(decision),
            })
        return result

    def validate_decisions(self, decisions: list[dict[str, Any]]) -> list[str]:
        errors: list[str] = []
        for decision in decisions:
            destination = decision.get("destination")
            if destination and destination not in TREATMENT_DESTINATIONS and destination != "Ignorar":
                errors.append(f"Destino inválido para {decision.get('account')}: {destination}")
        return errors

    @staticmethod
    def _status_for(decision: dict[str, Any]) -> str:
        if not decision:
            return "PENDING"
        if decision.get("destination") == "Ignorar":
            return "IGNORED"
        if decision.get("destination"):
            return "DECIDED"
        return "PENDING"
