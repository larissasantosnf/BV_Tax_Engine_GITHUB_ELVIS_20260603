from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from openpyxl.formula.translate import Translator

from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "PC_INSERTION_ENGINE_VALIDATED"
    ACCOUNT_COLUMN = 6
    DESCRIPTION_COLUMN = 2
    SUPPORTED_GROUP = "receitas_grupo_7"

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        pc_treatments = [
            item for item in treatments
            if self._same_destination(item.get("destination"), self.sheet_name)
            and self._supported_group(item)
        ]
        unsupported = [
            item for item in treatments
            if self._same_destination(item.get("destination"), self.sheet_name)
            and not self._supported_group(item)
        ]
        include_rows = session.get("_include_rows", True) or bool(pc_treatments or unsupported)
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None or (include_rows and not model.get("rows")):
            model = self.loader.load_sheet_model(base_file, self.sheet_name)

        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after = list(model.get("rows", [])) if include_rows else []
        inserted: list[dict[str, Any]] = []
        insertion_reports: list[dict[str, Any]] = []
        block = self._find_revenue_block(model.get("rows", []))
        if include_rows and block["found"]:
            for treatment in sorted(pc_treatments, key=lambda item: self._account_text(item.get("account"))):
                insert_at = self._target_row(rows_after, treatment["account"], block["start_row"], block["end_row"])
                reference_row = self._previous_account_row(rows_after, insert_at - 1, block["start_row"])
                rows_after.insert(insert_at - 1, self._inserted_row(rows_after[reference_row - 1], insert_at, reference_row, treatment))
                self._renumber_addresses(rows_after)
                block["end_row"] += 1
                inserted.append(treatment)
                insertion_reports.append({
                    "account": self._account_text(treatment.get("account")),
                    "description": treatment.get("description") or "",
                    "insert_row": insert_at,
                    "reference_row": reference_row,
                    "formula_columns_copied": self._formula_columns(rows_after[insert_at - 1]),
                    "style_copied": True,
                })

        status = self.status if inserted and not unsupported else "PC_INSERTION_ENGINE_PENDING_RULE"
        if not pc_treatments and not unsupported:
            status = "PC_INSERTION_ENGINE_READY"
        if not block["found"]:
            status = "PC_INSERTION_ENGINE_PENDING_BLOCK_MAPPING"

        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before + len(pc_treatments),
            "rows": rows_after,
            "inserted_accounts": inserted,
            "updated_totals": {
                "mode": "pc_revenue_group_7_controlled_insertion",
                "module_status": status,
                "supported_group": self.SUPPORTED_GROUP,
                "block_found": block["found"],
                "block_start_row": block.get("start_row"),
                "block_end_row_before": block.get("end_row_original"),
                "block_end_row_after": block.get("end_row"),
                "insert_row": insertion_reports[0]["insert_row"] if insertion_reports else None,
                "formula_copied": bool(inserted),
                "style_copied": bool(inserted),
                "structure_preserved": True,
                "merges_preserved": True,
                "local_formula_references_translated": bool(inserted),
                "unsupported_destinations_count": len(unsupported),
                "unsupported_destination_samples": unsupported[:10],
                "insertion_reports": insertion_reports,
                "official_workbook_written": False,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
            },
            "validations": self._validations(model, block, pc_treatments, unsupported),
            "pending_rules": self._pending_rules(block, unsupported),
            "status": status,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _find_revenue_block(self, rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
        start_row: int | None = None
        end_row: int | None = None
        for index, row in enumerate(rows, start=1):
            description = str(self._cell_value(row, self.DESCRIPTION_COLUMN) or "").upper()
            account = self._account_text(self._cell_value(row, self.ACCOUNT_COLUMN))
            if start_row is None and account.startswith("7") and "TOTAL" not in description:
                start_row = index
            if start_row is not None:
                if "TOTAL DAS RECEITAS" in description:
                    break
                if account.startswith("7"):
                    end_row = index
        return {
            "found": start_row is not None and end_row is not None,
            "start_row": start_row,
            "end_row": end_row,
            "end_row_original": end_row,
        }

    def _target_row(self, rows: list[list[dict[str, Any]]], account: Any, start_row: int, end_row: int) -> int:
        account_text = self._account_text(account)
        for index in range(start_row, end_row + 1):
            current = self._account_text(self._cell_value(rows[index - 1], self.ACCOUNT_COLUMN))
            description = str(self._cell_value(rows[index - 1], self.DESCRIPTION_COLUMN) or "").upper()
            if current and current.startswith("7") and "TOTAL" not in description and account_text < current:
                return index
        return end_row + 1

    def _previous_account_row(self, rows: list[list[dict[str, Any]]], start_at: int, min_row: int) -> int:
        for row_number in range(start_at, min_row - 1, -1):
            account = self._account_text(self._cell_value(rows[row_number - 1], self.ACCOUNT_COLUMN))
            if account.startswith("7"):
                return row_number
        return min_row

    def _inserted_row(
        self,
        reference: list[dict[str, Any]],
        target_row_number: int,
        reference_row_number: int,
        treatment: dict[str, Any],
    ) -> list[dict[str, Any]]:
        row = [dict(cell) for cell in reference]
        for column_index, cell in enumerate(row, start=1):
            cell["address"] = f"{self._column_name(column_index)}{target_row_number}"
            cell["origin"] = "inserida"
            formula_text = cell.get("formula_text")
            if formula_text:
                try:
                    cell["formula_text"] = Translator(
                        formula_text,
                        origin=f"{self._column_name(column_index)}{reference_row_number}",
                    ).translate_formula(cell["address"])
                except Exception:
                    cell["formula_text"] = self._translate_row_references(formula_text, reference_row_number, target_row_number)
                cell["formula"] = True
                cell["formula_display"] = "simulated_value"
                cell["value"] = 0
            elif column_index not in (self.ACCOUNT_COLUMN, self.DESCRIPTION_COLUMN):
                cell["value"] = 0 if isinstance(cell.get("value"), int | float) else ""
        self._set_value(row, self.ACCOUNT_COLUMN, self._account_text(treatment.get("account")), target_row_number, formula=False)
        self._set_value(row, self.DESCRIPTION_COLUMN, treatment.get("description") or "", target_row_number, formula=False)
        return row

    def _renumber_addresses(self, rows: list[list[dict[str, Any]]]) -> None:
        for row_number, row in enumerate(rows, start=1):
            for column, cell in enumerate(row, start=1):
                cell["address"] = f"{self._column_name(column)}{row_number}"

    def _validations(
        self,
        model: dict[str, Any],
        block: dict[str, Any],
        pc_treatments: list[dict[str, Any]],
        unsupported: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        validations = []
        if not model.get("exists"):
            validations.append({"level": "WARN", "message": "Sheet P&C nao encontrada na planilha base."})
        if not block["found"]:
            validations.append({"level": "WARN", "message": "Bloco de receitas/grupo 7 nao localizado com seguranca."})
        for item in unsupported:
            validations.append({"level": "WARN", "message": f"Conta {item.get('account')} sem grupo P&C suportado; mantida pendente."})
        for item in pc_treatments:
            if not self._account_text(item.get("account")):
                validations.append({"level": "WARN", "message": "Tratamento P&C sem conta valida."})
        return validations

    @staticmethod
    def _pending_rules(block: dict[str, Any], unsupported: list[dict[str, Any]]) -> list[str]:
        pending = []
        if not block["found"]:
            pending.append("Mapeamento do bloco receitas/grupo 7 da P&C pendente.")
        if unsupported:
            pending.append("Somente grupo explicito receitas_grupo_7 foi liberado para esta primeira versao.")
        pending.append("Materializacao no export mensal ainda pendente.")
        return pending

    @classmethod
    def _supported_group(cls, item: dict[str, Any]) -> bool:
        group = str(item.get("group") or item.get("pc_group") or "").strip().lower()
        return group in {cls.SUPPORTED_GROUP, "receitas", "grupo_7", "grupo 7", "receitas grupo 7"}

    @staticmethod
    def _formula_columns(row: list[dict[str, Any]]) -> list[str]:
        return [Engine._column_name(index) for index, cell in enumerate(row, start=1) if cell.get("formula")]

    @staticmethod
    def _cell_value(row: list[dict[str, Any]], column: int) -> Any:
        if column - 1 >= len(row):
            return None
        return row[column - 1].get("value")

    @staticmethod
    def _set_value(row: list[dict[str, Any]], column: int, value: Any, row_number: int, formula: bool) -> None:
        while len(row) < column:
            row.append(GenericSheetEngine._cell("", ""))
        row[column - 1].update({
            "address": f"{Engine._column_name(column)}{row_number}",
            "value": value if value is not None else "",
            "formula": formula,
            "formula_text": None if not formula else row[column - 1].get("formula_text"),
            "origin": "inserida",
        })

    @staticmethod
    def _account_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    @staticmethod
    def _translate_row_references(formula: str, source_row: int, target_row: int) -> str:
        return re.sub(rf"(?<!\$){source_row}\b", str(target_row), formula)

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            name = chr(65 + remainder) + name
        return name
