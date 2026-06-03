from __future__ import annotations

from pathlib import Path
from typing import Any

from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine
from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "AA_MONTHLY_ENGINE_VALIDATED"
    RANGE_USED = "AA!C:W"
    DIRECT_COPY_COLUMNS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L"]
    FORMULA_COLUMNS = ["M", "S", "T", "U", "V", "W"]
    PRESERVED_BLANK_COLUMNS = ["N", "O", "P", "Q", "R"]

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None or session.get("_include_rows", True):
            model = self.loader.load_sheet_model(base_file, self.sheet_name)

        period_context = session.get("period_context") or session.get("_period_context") or {}
        active_sheet = str(period_context.get("active_sheet") or ("01" if int(session.get("month") or 1) <= 6 else "02")).zfill(2)
        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after: list[list[dict[str, Any]]] = []
        duplicate_accounts: dict[str, int] = {}
        source_rows_after = rows_before

        if include_rows:
            source_result = BalanceteSheetEngine(active_sheet).simulate(
                base_file=base_file,
                balancete_file=balancete_file,
                treatments=[],
                session={**session, "period_context": period_context, "_period_context": period_context, "_include_rows": True},
            )
            source_rows = source_result.get("rows", [])
            source_rows_after = len(source_rows)
            rows_after, duplicate_accounts = self._build_aa_rows(source_rows, model.get("rows", []))

        status = self.status if not duplicate_accounts else "AA_MONTHLY_ENGINE_VALIDATED_WITH_DUPLICATE_WARNINGS"
        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "hidden_operational_sheet": True,
            "visible_a_a_sheet_ignored": True,
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before,
            "rows": rows_after,
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "aa_monthly_hidden_operational_engine",
                "module_status": status,
                "source_active_sheet": active_sheet,
                "range_used_by_lalur": self.RANGE_USED,
                "direct_copy_columns": self.DIRECT_COPY_COLUMNS,
                "formula_columns": self.FORMULA_COLUMNS,
                "preserved_blank_columns": self.PRESERVED_BLANK_COLUMNS,
                "source_rows_after": source_rows_after,
                "duplicate_account_count": len(duplicate_accounts),
                "duplicate_account_samples": [
                    {"account": account, "count": count}
                    for account, count in list(duplicate_accounts.items())[:25]
                ],
                "account_column_preserved_as_text": True,
                "formulas_replaced_by_values": 0,
                "write_validated_released": False,
                "official_workbook_written": False,
                "cache_comparison": "pending_until_export_or_official_monthly_aa_available",
            },
            "validations": [],
            "pending_rules": [
                "AA reconstruida em memoria a partir da sheet ativa do periodo.",
                "Aba visivel 'A A' preservada e ignorada neste motor.",
                "Materializacao da AA no export mensal ainda pendente.",
            ],
            "status": status,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _build_aa_rows(
        self,
        source_rows: list[list[dict[str, Any]]],
        template_rows: list[list[dict[str, Any]]],
    ) -> tuple[list[list[dict[str, Any]]], dict[str, int]]:
        rows: list[list[dict[str, Any]]] = []
        seen: dict[str, int] = {}
        duplicates: dict[str, int] = {}
        for row_index, source_row in enumerate(source_rows, start=1):
            template = template_rows[row_index - 1] if row_index - 1 < len(template_rows) else []
            row = self._copy_template(template, row_index, 23)
            if row_index == 1:
                self._set_header(row, source_row)
            else:
                self._set_data_row(row, source_row, row_index)
                account = self._account_text(self._source_value(source_row, 3))
                if account:
                    seen[account] = seen.get(account, 0) + 1
                    if seen[account] > 1:
                        duplicates[account] = seen[account]
            rows.append(row)
        return rows, duplicates

    def _set_header(self, row: list[dict[str, Any]], source_row: list[dict[str, Any]]) -> None:
        for column in range(1, 13):
            self._set_cell(row, column, self._source_value(source_row, column), 1, origin="base")
        headers = {
            13: "Prefixo da conta",
            14: "",
            15: "",
            16: "",
            17: "",
            18: "",
            19: "Saldo Anterior",
            20: "débito",
            21: "crédito",
            22: "Saldo Atual",
            23: "Mov.mês",
        }
        for column, value in headers.items():
            self._set_cell(row, column, value, 1, origin="base")

    def _set_data_row(self, row: list[dict[str, Any]], source_row: list[dict[str, Any]], row_number: int) -> None:
        for column in range(1, 13):
            value = self._source_value(source_row, column)
            if column == 3:
                value = self._account_text(value)
            self._set_cell(row, column, value, row_number, origin="alterada")

        saldo_anterior = self._number(self._source_value(source_row, 6))
        debito = self._number(self._source_value(source_row, 8))
        credito = self._number(self._source_value(source_row, 9))
        sinal_anterior = str(self._source_value(source_row, 7) or "")
        signed_saldo = saldo_anterior if sinal_anterior == "D" else -saldo_anterior
        calculated = {
            13: self._prefix(self._source_value(source_row, 3), self._source_value(source_row, 5)),
            19: signed_saldo,
            20: debito,
            21: credito,
            22: signed_saldo + debito - credito,
            23: debito - credito,
        }
        formulas = {
            13: f'=LEFT(C{row_number},IF(E{row_number}=8,13,IF(E{row_number}=7,11,IF(E{row_number}=6,9,IF(E{row_number}=5,7,IF(E{row_number}=4,5,E{row_number}))))))',
            19: f'=IF(G{row_number}="D",F{row_number},-F{row_number})',
            20: f'=H{row_number}',
            21: f'=I{row_number}',
            22: f'=S{row_number}+T{row_number}+-U{row_number}',
            23: f'=T{row_number}-U{row_number}',
        }
        for column in range(14, 19):
            self._set_cell(row, column, "", row_number, origin="base")
        for column, value in calculated.items():
            self._set_cell(row, column, value, row_number, origin="alterada")
            row[column - 1]["formula"] = True
            row[column - 1]["formula_text"] = formulas[column]
            row[column - 1]["formula_display"] = "simulated_value"

    def _copy_template(self, template: list[dict[str, Any]], row_number: int, max_cols: int) -> list[dict[str, Any]]:
        row: list[dict[str, Any]] = []
        for column in range(1, max_cols + 1):
            source = dict(template[column - 1]) if column - 1 < len(template) else {}
            source["address"] = f"{self._column_name(column)}{row_number}"
            source["origin"] = source.get("origin") or "base"
            row.append(source)
        return row

    @staticmethod
    def _source_value(row: list[dict[str, Any]], column: int) -> Any:
        if column - 1 >= len(row):
            return None
        return row[column - 1].get("value")

    @staticmethod
    def _set_cell(row: list[dict[str, Any]], column: int, value: Any, row_number: int, origin: str) -> None:
        while len(row) < column:
            row.append(GenericSheetEngine._cell("", ""))
        row[column - 1].update({
            "address": f"{Engine._column_name(column)}{row_number}",
            "value": value if value is not None else "",
            "origin": origin,
        })

    @staticmethod
    def _account_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    @staticmethod
    def _prefix(account: Any, degree: Any) -> str:
        text = Engine._account_text(account)
        try:
            level = int(degree or 0)
        except (TypeError, ValueError):
            return ""
        size = {8: 13, 7: 11, 6: 9, 5: 7, 4: 5}.get(level, level)
        return text[:size] if size else ""

    @staticmethod
    def _number(value: Any) -> float:
        if value is None or value == "":
            return 0.0
        if isinstance(value, int | float):
            return float(value)
        text = str(value).strip().replace(" ", "")
        if not text:
            return 0.0
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        elif "," in text:
            text = text.replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return 0.0

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            name = chr(65 + remainder) + name
        return name
