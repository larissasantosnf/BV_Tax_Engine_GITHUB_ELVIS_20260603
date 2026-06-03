from __future__ import annotations

from pathlib import Path
from typing import Any

from core.workbook_loader import WorkbookLoader


class AccountDetector:
    def __init__(self, workbook_loader: WorkbookLoader) -> None:
        self.workbook_loader = workbook_loader

    def detect_new_accounts(self, base_file: str | Path, balancete_file: str | Path) -> dict[str, Any]:
        references = self.workbook_loader.extract_reference_accounts(base_file)
        balancete_accounts = self.workbook_loader.extract_accounts(balancete_file)

        known = {item["account"] for item in references["plano_de_contas"]}
        ignored = {item["account"] for item in references["contas_ignoradas"]}

        pending = []
        known_count = 0
        ignored_count = 0
        synthetic_count = 0
        for account in balancete_accounts:
            code = account["account"]
            if account.get("account_type") != "A":
                synthetic_count += 1
                continue
            if code in known:
                known_count += 1
                continue
            if code in ignored:
                ignored_count += 1
                continue
            pending.append({
                **account,
                "status": "PENDING",
                "destination": "",
                "group": "",
                "position_rule": "append_to_group",
                "suggested_destinations": self._suggest_destinations(code),
                "group_suggestions": self._suggest_groups(code),
                "lead_group_suggestion": self._suggest_lead_group(code),
                "iss_group_suggestion": self._suggest_iss_group(code),
                "lalur_group_suggestion": self._suggest_lalur_group(code),
            })

        return {
            "pending_accounts": pending,
            "pending_count": len(pending),
            "known_accounts": known_count,
            "ignored_accounts": ignored_count,
            "synthetic_accounts": synthetic_count,
            "balancete_account_count": len(balancete_accounts),
            "plano_account_count": len(known),
            "ignored_reference_count": len(ignored),
        }

    @staticmethod
    def _suggest_destinations(account_code: str) -> list[str]:
        suggestions: list[str] = []
        code = str(account_code or "")
        if AccountDetector._suggest_lead_group(code):
            suggestions.append("LEAD")
        if code.startswith("717"):
            suggestions.append("ISS")
        if AccountDetector._suggest_lalur_group(code):
            suggestions.append("LALUR")
        return list(dict.fromkeys(suggestions))

    @staticmethod
    def _suggest_groups(account_code: str) -> dict[str, str]:
        code = str(account_code or "")
        suggestions = {
            "Lead": AccountDetector._suggest_lead_group(code),
            "ISS": AccountDetector._suggest_iss_group(code),
            "LALUR": AccountDetector._suggest_lalur_group(code),
        }
        return {key: value for key, value in suggestions.items() if value}

    @staticmethod
    def _suggest_lead_group(account_code: str) -> str:
        code = str(account_code or "")
        if code.startswith("6161"):
            return "6161520000000000001000000"
        if code.startswith("6162"):
            return "6162005000000000001000000"
        if code.startswith("6166"):
            return "6166000000000000001000000"
        if code.startswith("81925"):
            return "8192500000000000000000000"
        if code.startswith("81930"):
            return "8193000000000000000000000"
        if code.startswith("81933"):
            return "8193300000000000000000000"
        if code.startswith("894203"):
            return "8942030000000000000000000"
        if code.startswith("309841"):
            return "3098410000000000000000000"
        if code.startswith("309842"):
            return "3098429000000000000000000"
        if code.startswith("309843"):
            return "3098430000000000000000000"
        if code.startswith("309844"):
            return "3098440000000000000000000"
        if code.startswith("309846"):
            return "3098460000000000000000000"
        if code.startswith("309847"):
            return "3098470000000000000000000"
        if code.startswith("188255"):
            return "1882550000000000000000000"
        return ""

    @staticmethod
    def _suggest_iss_group(account_code: str) -> str:
        code = str(account_code or "")
        if code.startswith("717"):
            return "717"
        return ""

    @staticmethod
    def _suggest_lalur_group(account_code: str) -> str:
        # A LALUR exige bloco/grupo fiscal localizado na propria sheet.
        # Sem regra segura registrada, fica em branco para revisao assistida.
        return ""
