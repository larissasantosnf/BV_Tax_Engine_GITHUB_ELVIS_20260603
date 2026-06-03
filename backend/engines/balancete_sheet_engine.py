from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader
from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "SIMULATED"
    BALANCETE_COLS = 12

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

        active_sheet = self._active_sheet(session)
        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        is_active = self._same_destination(active_sheet, self.sheet_name)

        rows_after: list[list[dict[str, Any]]] = []
        if include_rows:
            if is_active:
                rows_after = self._build_active_rows(base_file, balancete_file, model)
            else:
                rows_after = list(model.get("rows", []))

        return {
            "sheet_name": self.sheet_name,
            "exists": model.get("exists", False),
            "active": is_active,
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before,
            "rows": rows_after,
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "balancete_rebuild",
                "active_sheet": active_sheet,
                "dependency_columns": "A:Z",
            },
            "validations": [],
            "pending_rules": [] if is_active else [f"Sheet {self.sheet_name} preservada; mês atual usa {active_sheet}."],
            "status": self.status if is_active else "NOT_ACTIVE",
        }

    def _build_active_rows(self, base_file: str | Path, balancete_file: str | Path, model: dict[str, Any]) -> list[list[dict[str, Any]]]:
        context = BalanceteFormulaContext(base_file, self.sheet_name)
        try:
            source_rows = self._load_balancete_rows(balancete_file, max_rows=self.loader.VIEWER_MAX_ROWS)
            template_rows = model.get("rows", [])
            max_cols = max(model.get("max_column") or 0, len(template_rows[0]) if template_rows else 0, 26 if self._same_destination(self.sheet_name, "01") else 27)
            rows: list[list[dict[str, Any]]] = []
            for row_number, source_values in enumerate(source_rows, start=1):
                template = template_rows[row_number - 1] if row_number - 1 < len(template_rows) else self._template_row(template_rows)
                row = self._copy_template_row(template, row_number, max_cols)
                for column in range(1, self.BALANCETE_COLS + 1):
                    value = source_values[column - 1] if column - 1 < len(source_values) else None
                    self._set_cell(row, column, value, row_number, origin="alterada" if row_number > 1 else "base")
                self._recalculate_row(row, row_number, context)
                rows.append(row)
            return rows
        finally:
            context.close()

    def _load_balancete_rows(self, balancete_file: str | Path, max_rows: int) -> list[list[Any]]:
        workbook = load_workbook(balancete_file, data_only=True, read_only=True)
        try:
            sheet = next(sheet for sheet in workbook.worksheets if getattr(sheet, "sheet_state", "visible") == "visible")
            rows: list[list[Any]] = []
            for row in sheet.iter_rows(min_row=1, max_row=max_rows, max_col=self.BALANCETE_COLS, values_only=True):
                rows.append([self._clean_balancete_value(value) for value in row])
            return rows
        finally:
            workbook.close()

    def _copy_template_row(self, template: list[dict[str, Any]], row_number: int, max_cols: int) -> list[dict[str, Any]]:
        row: list[dict[str, Any]] = []
        for column in range(1, max_cols + 1):
            source = template[column - 1] if column - 1 < len(template) else {}
            cell = dict(source)
            cell["address"] = f"{self._column_name(column)}{row_number}"
            cell["origin"] = "base"
            row.append(cell)
        return row

    @staticmethod
    def _template_row(rows: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        for row in reversed(rows):
            if row:
                return row
        return []

    def _recalculate_row(self, row: list[dict[str, Any]], row_number: int, context: "BalanceteFormulaContext") -> None:
        if row_number == 1:
            self._set_header_values(row)
            return
        if self._same_destination(self.sheet_name, "01"):
            self._calculate_01(row, row_number, context)
        else:
            self._calculate_02(row, row_number, context)

    def _set_header_values(self, row: list[dict[str, Any]]) -> None:
        headers_01 = {
            13: "Prefixo da conta",
            17: "LALUR descrição",
            18: "LALUR conta",
            19: "Saldo Anterior",
            20: "débito",
            21: "crédito",
            22: "Saldo Atual",
            23: "Mov.mês",
            24: "Descrição da Conta",
            25: "Média",
            26: "Variação",
        }
        headers_02 = {
            13: "Prefixo da conta",
            14: "LALUR",
            15: "Conta nova semestre",
            19: "Saldo Anterior",
            20: "débito",
            21: "crédito",
            22: "Saldo Atual",
            23: "Mov.mês",
            24: "MEP 4",
            25: "DIF",
        }
        for column, value in (headers_01 if self._same_destination(self.sheet_name, "01") else headers_02).items():
            self._set_cell(row, column, value, 1)

    def _calculate_01(self, row: list[dict[str, Any]], row_number: int, context: "BalanceteFormulaContext") -> None:
        conta = self._cell_value(row, 3)
        descricao = self._cell_value(row, 2)
        tipo = str(self._cell_value(row, 12) or "")
        saldo_anterior = self._number(self._cell_value(row, 6))
        debito = self._number(self._cell_value(row, 8))
        credito = self._number(self._cell_value(row, 9))
        sinal_anterior = str(self._cell_value(row, 7) or "")
        s_value = saldo_anterior if sinal_anterior == "D" else -saldo_anterior
        t_value = debito
        u_value = credito
        v_value = s_value + t_value - u_value
        w_value = t_value - u_value
        media = saldo_anterior / (context.month_for_average(row_number) - 1) if tipo == "A" and context.month_for_average(row_number) > 1 else 0
        variacao = ((w_value - media) / media) if media else 0
        calculated = {
            13: self._prefix(conta, self._cell_value(row, 5)),
            17: 1 if context.lalur_contains(descricao) else 0,
            18: 1 if context.lalur_contains(conta) else 0,
            19: s_value,
            20: t_value,
            21: u_value,
            22: v_value,
            23: w_value,
            24: descricao,
            25: media,
            26: variacao,
        }
        formulas = {
            13: f'=LEFT(C{row_number},IF(E{row_number}=8,13,IF(E{row_number}=7,11,IF(E{row_number}=6,9,IF(E{row_number}=5,7,IF(E{row_number}=4,5,E{row_number}))))))',
            17: f'=IF(ISERROR(VLOOKUP(B{row_number},LALUR!$B:$G,1,FALSE)),0,1)',
            18: f'=IF(ISERROR(VLOOKUP(C{row_number},LALUR!$B:$G,1,FALSE)),0,1)',
            19: f'=IF(G{row_number}="D",F{row_number},-F{row_number})',
            20: f'=H{row_number}',
            21: f'=I{row_number}',
            22: f'=S{row_number}+T{row_number}+-U{row_number}',
            23: f'=T{row_number}-U{row_number}',
            24: f'=B{row_number}',
            25: f'=IFERROR(IF(L{row_number}="A",F{row_number}/(TEXT(LALUR!G{row_number + 6},"MM")-1),0),0)',
            26: f'=IFERROR(((W{row_number}-Y{row_number})/Y{row_number}),0)',
        }
        self._apply_calculated(row, calculated, formulas, row_number)

    def _calculate_02(self, row: list[dict[str, Any]], row_number: int, context: "BalanceteFormulaContext") -> None:
        conta = self._cell_value(row, 3)
        saldo_atual = self._number(self._cell_value(row, 10))
        saldo_anterior = self._number(self._cell_value(row, 6))
        debito = self._number(self._cell_value(row, 8))
        credito = self._number(self._cell_value(row, 9))
        sinal_anterior = str(self._cell_value(row, 7) or "")
        s_value = saldo_anterior if sinal_anterior == "D" else -saldo_anterior
        t_value = debito
        u_value = credito
        v_value = s_value + t_value - u_value
        w_value = t_value - u_value
        mep4 = context.base_extra_value(conta, "X")
        dif = self._number(mep4) - saldo_atual
        calculated = {
            13: self._prefix(conta, self._cell_value(row, 5)),
            14: "S" if context.lalur_contains(conta) else "N",
            15: "." if conta and context.is_second_semester() and not context.previous_semester_contains(conta) else "",
            19: s_value,
            20: t_value,
            21: u_value,
            22: v_value,
            23: w_value,
            24: mep4,
            25: dif,
        }
        formulas = {
            13: f'=LEFT(C{row_number},IF(E{row_number}=8,13,IF(E{row_number}=7,11,IF(E{row_number}=6,9,IF(E{row_number}=5,7,IF(E{row_number}=4,5,E{row_number}))))))',
            14: f'=IF(ISERROR(VLOOKUP(C{row_number},LALUR!$B:$G,1,FALSE)),"N","S")',
            15: f'=IF(C{row_number}="","",IF(AND(LALUR!$G$11="02",ISERROR(VLOOKUP(C{row_number},INDIRECT("SEMESTRE"&TEXT(VALUE(LALUR!$G$11)-1,"00")),1,FALSE))),".",""))',
            19: f'=IF(G{row_number}="D",F{row_number},-F{row_number})',
            20: f'=H{row_number}',
            21: f'=I{row_number}',
            22: f'=S{row_number}+T{row_number}+-U{row_number}',
            23: f'=T{row_number}-U{row_number}',
            25: f'=X{row_number}-J{row_number}',
        }
        self._apply_calculated(row, calculated, formulas, row_number)

    def _apply_calculated(self, row: list[dict[str, Any]], values: dict[int, Any], formulas: dict[int, str], row_number: int) -> None:
        for column, value in values.items():
            self._set_cell(row, column, value, row_number, origin="alterada")
            row[column - 1]["formula"] = column in formulas
            row[column - 1]["formula_text"] = formulas.get(column)
            row[column - 1]["formula_display"] = "simulated_value" if column in formulas else None

    @staticmethod
    def _active_sheet(session: dict[str, Any]) -> str:
        period_context = session.get("period_context") or session.get("_period_context") or {}
        if period_context.get("active_sheet"):
            return str(period_context["active_sheet"]).zfill(2)
        month = int(session.get("month") or 1)
        return "01" if month <= 6 else "02"

    @staticmethod
    def _prefix(account: Any, degree: Any) -> str:
        text = str(account or "")
        try:
            level = int(degree or 0)
        except (TypeError, ValueError):
            return ""
        size = {8: 13, 7: 11, 6: 9, 5: 7, 4: 5}.get(level, level)
        return text[:size] if size else ""

    @staticmethod
    def _cell_value(row: list[dict[str, Any]], column: int) -> Any:
        if column - 1 >= len(row):
            return None
        return row[column - 1].get("value")

    @staticmethod
    def _set_cell(row: list[dict[str, Any]], column: int, value: Any, row_number: int, origin: str = "base") -> None:
        while len(row) < column:
            row.append(GenericSheetEngine._cell("", ""))
        row[column - 1].update({
            "address": f"{Engine._column_name(column)}{row_number}",
            "value": value,
            "origin": origin,
        })

    @staticmethod
    def _clean_balancete_value(value: Any) -> Any:
        if isinstance(value, str):
            text = value.strip()
            if text and text.count(",") == 1 and all(char.isdigit() or char in ",.-" for char in text):
                try:
                    return float(text.replace(".", "").replace(",", "."))
                except ValueError:
                    return value
        return value

    @staticmethod
    def _number(value: Any) -> float:
        if isinstance(value, str):
            value = Engine._clean_balancete_value(value)
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name


class BalanceteFormulaContext:
    def __init__(self, base_file: str | Path, sheet_name: str) -> None:
        self.sheet_name = sheet_name
        self.workbook = load_workbook(base_file, data_only=True, read_only=True)
        self._lalur_values: set[str] | None = None
        self._lalur_g_values: dict[int, Any] = self._load_lalur_g_values()
        self._previous_accounts: set[str] | None = None
        self._base_extra_by_account: dict[str, dict[str, Any]] | None = None

    def close(self) -> None:
        self.workbook.close()

    def lalur_contains(self, value: Any) -> bool:
        if value is None or value == "":
            return False
        if self._lalur_values is None:
            self._lalur_values = set()
            sheet_name = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, "LALUR")
            if sheet_name:
                sheet = self.workbook[sheet_name]
                for row in sheet.iter_rows(min_col=2, max_col=7, values_only=True):
                    self._lalur_values.update(str(cell) for cell in row if cell not in (None, ""))
        return str(value) in self._lalur_values

    def month_for_average(self, row_number: int) -> int:
        value = self._lalur_g_values.get(row_number + 6)
        if hasattr(value, "month"):
            return int(value.month)
        return 1

    def is_second_semester(self) -> bool:
        value = self._lalur_g_values.get(11)
        return str(value).zfill(2) == "02"

    def previous_semester_contains(self, account: Any) -> bool:
        if self._previous_accounts is None:
            self._previous_accounts = set()
            sheet_name = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, "01")
            if sheet_name:
                sheet = self.workbook[sheet_name]
                for row in sheet.iter_rows(min_col=3, max_col=3, values_only=True):
                    value = row[0]
                    if value not in (None, ""):
                        self._previous_accounts.add(str(value))
        return str(account or "") in self._previous_accounts

    def base_extra_value(self, account: Any, column: str) -> Any:
        if self._base_extra_by_account is None:
            self._base_extra_by_account = {}
            sheet_name = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, self.sheet_name)
            if sheet_name:
                sheet = self.workbook[sheet_name]
                target_col = self._column_index(column)
                for values in sheet.iter_rows(min_col=3, max_col=target_col, values_only=True):
                    account_value = values[0]
                    if account_value not in (None, ""):
                        self._base_extra_by_account[str(account_value)] = {
                            column: values[target_col - 3]
                        }
        return (self._base_extra_by_account.get(str(account or "")) or {}).get(column)

    def _load_lalur_g_values(self) -> dict[int, Any]:
        sheet_name = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, "LALUR")
        if not sheet_name:
            return {}
        sheet = self.workbook[sheet_name]
        values: dict[int, Any] = {}
        for row_number, row in enumerate(sheet.iter_rows(min_col=7, max_col=7, values_only=True), start=1):
            values[row_number] = row[0]
        return values

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total
