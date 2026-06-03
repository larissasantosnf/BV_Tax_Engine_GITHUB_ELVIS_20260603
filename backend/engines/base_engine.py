from __future__ import annotations

from pathlib import Path
from typing import Any

from core.workbook_loader import WorkbookLoader


class GenericSheetEngine:
    status = "PARTIAL"

    def __init__(self, sheet_name: str) -> None:
        self.sheet_name = sheet_name
        self.loader = WorkbookLoader()

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None:
            model = self.loader.load_sheet_model(base_file, self.sheet_name)
        inserted = [
            item for item in treatments
            if self._same_destination(item.get("destination"), self.sheet_name)
        ]
        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after = list(model.get("rows", [])) if include_rows else []
        if inserted and include_rows:
            rows_after = self._append_inserted_rows(rows_after, inserted)
        rows_after_count = len(rows_after) if include_rows else rows_before + len(inserted)
        return {
            "sheet_name": self.sheet_name,
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": rows_after_count,
            "rows": rows_after,
            "inserted_accounts": inserted,
            "updated_totals": {},
            "validations": self._validate(model, inserted),
            "pending_rules": ["Regra fiscal completa ainda não migrada para Python."],
            "status": self.status if inserted else "NOT_MIGRATED",
        }

    def _append_inserted_rows(self, rows: list[list[dict[str, Any]]], inserted: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
        if not rows:
            rows = [[
                self._cell("A1", "Conta"),
                self._cell("B1", "Descrição"),
                self._cell("C1", "Saldo"),
                self._cell("D1", "Grupo"),
                self._cell("E1", "Origem"),
            ]]
        next_row = len(rows) + 1
        for account in inserted:
            rows.append([
                self._cell(f"A{next_row}", account.get("account"), "inserida"),
                self._cell(f"B{next_row}", account.get("description"), "inserida"),
                self._cell(f"C{next_row}", account.get("balance"), "inserida"),
                self._cell(f"D{next_row}", account.get("group"), "inserida"),
                self._cell(f"E{next_row}", "BV Tax Engine", "inserida"),
            ])
            next_row += 1
        return rows

    def _validate(self, model: dict[str, Any], inserted: list[dict[str, Any]]) -> list[dict[str, Any]]:
        validations = []
        if not model.get("exists"):
            validations.append({"level": "WARN", "message": f"Sheet {self.sheet_name} não existe na planilha base; será criada na exportação."})
        for account in inserted:
            if not account.get("group"):
                validations.append({"level": "WARN", "message": f"Conta {account.get('account')} sem grupo destino definido."})
        return validations

    @staticmethod
    def _same_destination(destination: str | None, sheet_name: str) -> bool:
        if not destination:
            return False
        return WorkbookLoader._normalize_sheet_name(destination) == WorkbookLoader._normalize_sheet_name(sheet_name)

    @staticmethod
    def _cell(address: str, value: Any, origin: str = "base") -> dict[str, Any]:
        return {
            "address": address,
            "value": value if value is not None else "",
            "formula": False,
            "number_format": "General",
            "style": {"bold": False, "fill": "DDEBFF" if origin == "inserida" else None},
            "origin": origin,
        }


class Engine(GenericSheetEngine):
    pass
