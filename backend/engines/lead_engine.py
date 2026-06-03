from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
import re
from typing import Any

from config import LEAD_GROUPS
from core.workbook_loader import WorkbookLoader
from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine
from engines.base_engine import GenericSheetEngine
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator


LEAD_GROUP_CODES = {item["code"] for item in LEAD_GROUPS}


class Engine(GenericSheetEngine):
    status = "SIMULATED"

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
        rows_after = [[dict(cell) for cell in row] for row in model.get("rows", [])] if include_rows else []
        insertion_details = []
        if inserted and include_rows:
            rows_after, insertion_details = self._insert_into_lead_groups(rows_after, inserted, base_file, balancete_file, session)
        formula_count = 0
        if include_rows:
            formula_count = self._recalculate_rows(rows_after, base_file, balancete_file, session)
            self._apply_check_icons(rows_after)
        rows_after_count = len(rows_after) if include_rows else rows_before + len(inserted)
        validations = self._validate(model, inserted)
        for item in inserted:
            if not self._group_code(item):
                validations.append({"level": "WARN", "message": f"Conta {item.get('account')} sem grupo oficial da Lead."})
            if item.get("account_type") != "A":
                validations.append({"level": "ERROR", "message": f"Conta {item.get('account')} não é Tipo A; não deve entrar na Lead."})
        return {
            "sheet_name": self.sheet_name,
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": rows_after_count,
            "rows": rows_after,
            "inserted_accounts": inserted,
            "insertion_details": insertion_details,
            "updated_totals": {
                "mode": "lead_formula_engine",
                "formula_count": formula_count,
                "formula_columns": ["E", "G", "H", "I", "J"],
                "check_column": "J",
            },
            "validations": validations,
            "pending_rules": [],
            "status": self.status,
        }

    def _insert_into_lead_groups(
        self,
        rows: list[list[dict[str, Any]]],
        inserted: list[dict[str, Any]],
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
    ) -> tuple[list[list[dict[str, Any]]], list[dict[str, Any]]]:
        details = []
        context = LeadFormulaContext(base_file, balancete_file, session, self.loader)
        try:
            for item in inserted:
                if item.get("account_type") != "A":
                    continue
                group_code = self._group_code(item)
                target_index = self._target_row_index(rows, group_code)
                if target_index is None:
                    target_index = len(rows) - 1
                template = rows[target_index] if rows else []
                new_row = self._copy_template_row(template, target_index + 2)
                excel_row_number = target_index + 2
                self._set_cell(new_row, 2, item.get("account"), excel_row_number)
                self._set_cell(new_row, 3, item.get("description"), excel_row_number)
                self._recalculate_inserted_row(new_row, item, excel_row_number, context)
                rows.insert(target_index + 1, new_row)
                details.append({
                    "account": item.get("account"),
                    "group": group_code,
                    "inserted_after_row": target_index + 1,
                    "inserted_row": excel_row_number,
                })
        finally:
            context.close()
        return rows, details

    def _recalculate_rows(
        self,
        rows: list[list[dict[str, Any]]],
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
    ) -> int:
        formula_count = 0
        context = LeadFormulaContext(base_file, balancete_file, session, self.loader)
        try:
            for row in rows:
                for cell in row:
                    formula = cell.get("formula_text")
                    if not formula:
                        continue
                    formula_count += 1
                    cell["value"] = context.evaluate(formula, row, {}, fallback=cell.get("value"))
                    cell["formula"] = True
                    cell["formula_display"] = "simulated_value"
        finally:
            context.close()
        return formula_count

    def _apply_check_icons(self, rows: list[list[dict[str, Any]]]) -> None:
        for row in rows:
            if len(row) < 10:
                continue
            cell = row[9]
            if not cell.get("formula_text") and cell.get("value") in (None, ""):
                continue
            value = LeadFormulaContext.number(cell.get("value"))
            cell["check_status"] = "ok" if abs(value) < 0.005 else "error"
            cell["check_value"] = value

    def _copy_template_row(self, template: list[dict[str, Any]], excel_row_number: int) -> list[dict[str, Any]]:
        new_row: list[dict[str, Any]] = []
        for col_index, source_cell in enumerate(template, start=1):
            cell = dict(source_cell)
            address = f"{self._column_name(col_index)}{excel_row_number}"
            original_address = source_cell.get("address") or address
            cell["address"] = address
            formula = source_cell.get("formula_text") if source_cell.get("formula") else None
            if formula:
                cell["formula_text"] = self._translate_formula(formula, original_address, address)
                cell["formula"] = True
                cell["formula_display"] = "simulated_value"
            cell["origin"] = "inserida"
            style = dict(cell.get("style") or {})
            style["fill"] = "DDEBFF"
            cell["style"] = style
            new_row.append(cell)
        return new_row

    @staticmethod
    def _translate_formula(formula: str, origin: str, target: str) -> str:
        try:
            return Translator(formula, origin=origin).translate_formula(target)
        except Exception:
            return formula

    def _target_row_index(self, rows: list[list[dict[str, Any]]], group_code: str) -> int | None:
        if not group_code:
            return None
        group_index = None
        for index, row in enumerate(rows):
            code = self._row_code(row)
            if code == group_code:
                group_index = index
                break
        if group_index is None:
            return None
        target_index = group_index
        for index in range(group_index + 1, len(rows)):
            code = self._row_code(rows[index])
            if code in LEAD_GROUP_CODES:
                break
            if code:
                target_index = index
        return target_index

    @staticmethod
    def _row_code(row: list[dict[str, Any]]) -> str:
        if len(row) < 2:
            return ""
        value = row[1].get("value")
        digits = re.sub(r"\D", "", str(value or ""))
        return digits if 20 <= len(digits) <= 30 else ""

    @staticmethod
    def _group_code(item: dict[str, Any]) -> str:
        group = str(item.get("group") or item.get("lead_group_suggestion") or "")
        match = re.search(r"\d{20,30}", group)
        return match.group(0) if match else ""

    def _recalculate_inserted_row(
        self,
        row: list[dict[str, Any]],
        item: dict[str, Any],
        excel_row_number: int,
        context: "LeadFormulaContext",
    ) -> None:
        for column, cell in enumerate(row, start=1):
            formula = cell.get("formula_text")
            if not formula:
                continue
            cell["value"] = context.evaluate(formula, row, item)
            cell["formula"] = True
            cell["formula_display"] = "simulated_value"
        self._set_cell(row, 2, item.get("account"), excel_row_number)
        self._set_cell(row, 3, item.get("description"), excel_row_number)
        if len(row) >= 10:
            row[8]["value"] = context.evaluate(f"=ROUND(G{excel_row_number}-E{excel_row_number},2)", row, item)
            row[8]["formula"] = True
            row[8]["formula_text"] = f"=ROUND(G{excel_row_number}-E{excel_row_number},2)"
            row[9]["value"] = row[8]["value"]
            row[9]["formula"] = True
            row[9]["formula_text"] = f"=I{excel_row_number}"

    @staticmethod
    def _set_cell(row: list[dict[str, Any]], column: int, value: Any, excel_row_number: int) -> None:
        while len(row) < column:
            row.append(GenericSheetEngine._cell(f"{Engine._column_name(len(row) + 1)}{excel_row_number}", ""))
        row[column - 1]["value"] = value if value is not None else ""
        row[column - 1]["formula"] = False

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name


class LeadFormulaContext:
    def __init__(
        self,
        base_file: str | Path,
        balancete_file: str | Path | None = None,
        session: dict[str, Any] | None = None,
        loader: WorkbookLoader | None = None,
    ) -> None:
        self.base_file = base_file
        self.balancete_file = balancete_file
        self.session = session or {}
        self.loader = loader or WorkbookLoader()
        self.workbook = load_workbook(base_file, data_only=True, read_only=True)
        self.semester_code = "01" if int(self.session.get("month") or 1) <= 6 else "02"
        self._semester_lookups: dict[str, dict[str, Any]] = {}

    def close(self) -> None:
        self.workbook.close()

    def evaluate(self, formula: str, current_row: list[dict[str, Any]], item: dict[str, Any], fallback: Any = None) -> Any:
        text = str(formula or "").strip()
        if not text.startswith("="):
            return text
        if text.startswith('="Saldo do Balancete em "'):
            return "Saldo do Balancete em " + self._format_date(self.sheet_value("LALUR", "G", 8))
        if text.startswith('="Apurado em "'):
            return "Apurado em " + self._format_date(self.sheet_value("LALUR", "G", 8))
        if "VLOOKUP(B" in text and ("'01'" in text or "'02'" in text):
            if item.get("balance") not in (None, ""):
                return float(item.get("balance") or 0)
            return self.semester_lookup(self.semester_code, self.row_value(current_row, "B"))
        direct = re.fullmatch(r"=('?[^'!]+?'?|\w[\w -]*)!\$?([A-Z]+)\$?(\d+)", text, re.IGNORECASE)
        if direct:
            return self.sheet_value(direct.group(1), direct.group(2), int(direct.group(3)))
        direct_negative = re.fullmatch(r"=-('?[^'!]+?'?|\w[\w -]*)!\$?([A-Z]+)\$?(\d+)", text, re.IGNORECASE)
        if direct_negative:
            return -self.number(self.sheet_value(direct_negative.group(1), direct_negative.group(2), int(direct_negative.group(3))))
        round_same_row = re.fullmatch(r"=ROUND\(([A-Z]+)(\d+)-([A-Z]+)(\d+),\s*(\d+)\)", text, re.IGNORECASE)
        if round_same_row:
            left = self.row_value(current_row, round_same_row.group(1))
            right = self.row_value(current_row, round_same_row.group(3))
            return round(self.number(left) - self.number(right), int(round_same_row.group(5)))
        subtract_same_row = re.fullmatch(r"=([A-Z]+)(\d+)-([A-Z]+)(\d+)", text, re.IGNORECASE)
        if subtract_same_row:
            left = self.row_value(current_row, subtract_same_row.group(1))
            right = self.row_value(current_row, subtract_same_row.group(3))
            return self.number(left) - self.number(right)
        same_cell = re.fullmatch(r"=([A-Z]+)(\d+)", text, re.IGNORECASE)
        if same_cell:
            return self.row_value(current_row, same_cell.group(1))
        if text.upper().startswith("=IF(") and "VLOOKUP" in text.upper():
            return self.evaluate_if_vlookup(text)
        return fallback

    def semester_lookup(self, semester: str, account: Any) -> float:
        account_key = self.account_key(account)
        if not account_key:
            return 0.0
        if semester not in self._semester_lookups:
            self._semester_lookups[semester] = self._build_semester_lookup(semester)
        return self.number(self._semester_lookups[semester].get(account_key))

    def _build_semester_lookup(self, semester: str) -> dict[str, Any]:
        if not self.balancete_file:
            return self._base_semester_lookup(semester)
        model = self.loader.load_sheet_model(self.base_file, semester)
        if semester == self.semester_code:
            model = BalanceteSheetEngine(semester).simulate(
                base_file=self.base_file,
                balancete_file=self.balancete_file,
                treatments=[],
                session={**self.session, "_sheet_models": {semester: model}, "_include_rows": True},
            )
        lookup: dict[str, Any] = {}
        for row in model.get("rows", []):
            if len(row) < 22:
                continue
            account = self.account_key(row[2].get("value"))
            if account:
                lookup[account] = row[21].get("value")
        return lookup

    def _base_semester_lookup(self, semester: str) -> dict[str, Any]:
        sheet_name = WorkbookLike.find_sheet_name(self.workbook.sheetnames, semester)
        if not sheet_name:
            return {}
        sheet = self.workbook[sheet_name]
        lookup: dict[str, Any] = {}
        for row in sheet.iter_rows(min_col=3, max_col=22, values_only=True):
            account = self.account_key(row[0])
            if account:
                lookup[account] = row[19]
        return lookup

    def evaluate_if_vlookup(self, formula: str) -> Any:
        condition = re.search(r"^=IF\(([^<]+)<0,\s*0,", formula, re.IGNORECASE)
        if condition and self.number(self.reference_value(condition.group(1))) < 0:
            return 0
        lookup_range = re.search(r",\s*('?[^'!]+?'?|\w[\w -]*)!\$?([A-Z]+)\$?(\d+):\$?([A-Z]+)\$?(\d+),\s*(\d+),\s*0\)", formula, re.IGNORECASE)
        subtract_ref = re.search(r"-\s*('?[^'!]+?'?|\w[\w -]*)!\$?([A-Z]+)\$?(\d+)", formula, re.IGNORECASE)
        if not lookup_range:
            return None
        lookup_value = self.lead_workday_key()
        sheet_name = lookup_range.group(1)
        start_col = lookup_range.group(2)
        start_row = int(lookup_range.group(3))
        end_col = lookup_range.group(4)
        end_row = int(lookup_range.group(5))
        return_col = int(lookup_range.group(6))
        found = self.vlookup(sheet_name, lookup_value, start_col, start_row, end_col, end_row, return_col)
        subtract = 0
        if subtract_ref:
            subtract = self.number(self.sheet_value(subtract_ref.group(1), subtract_ref.group(2), int(subtract_ref.group(3))))
        return round(self.number(found) - subtract, 2)

    def reference_value(self, reference: str) -> Any:
        match = re.search(r"('?[^'!]+?'?|\w[\w -]*)!\$?([A-Z]+)\$?(\d+)", reference, re.IGNORECASE)
        if not match:
            return None
        return self.sheet_value(match.group(1), match.group(2), int(match.group(3)))

    def sheet_value(self, sheet_name: str, column: str, row: int) -> Any:
        normalized = self.clean_sheet_name(sheet_name)
        if normalized.upper() == "LALUR" and column.upper() == "G" and int(row) == 8:
            period_date = self.session_closing_date()
            if period_date is not None:
                return period_date
        matched = WorkbookLike.find_sheet_name(self.workbook.sheetnames, normalized)
        if not matched:
            return None
        return self.workbook[matched][f"{column.upper()}{row}"].value

    def vlookup(self, sheet_name: str, lookup_value: Any, start_col: str, start_row: int, end_col: str, end_row: int, return_col: int) -> Any:
        normalized = self.clean_sheet_name(sheet_name)
        matched = WorkbookLike.find_sheet_name(self.workbook.sheetnames, normalized)
        if not matched:
            return None
        sheet = self.workbook[matched]
        start_index = self.column_index(start_col)
        target_index = start_index + return_col - 1
        for row in range(start_row, end_row + 1):
            candidate = sheet[f"{start_col.upper()}{row}"].value
            if self.same_lookup(candidate, lookup_value):
                return sheet.cell(row=row, column=target_index).value
        return 0

    def lead_workday_key(self) -> Any:
        base = self.sheet_value("LALUR", "G", 8)
        if not isinstance(base, (datetime, date)):
            return base
        first_day = date(base.year, base.month, 1)
        day = first_day - timedelta(days=1)
        while day.weekday() >= 5:
            day -= timedelta(days=1)
        return datetime.combine(day, datetime.min.time())

    def session_closing_date(self) -> date | None:
        try:
            month = int(self.session.get("month") or 0)
            year = int(self.session.get("year") or 0)
        except (TypeError, ValueError):
            return None
        if month < 1 or month > 12 or year < 1900:
            return None
        return date(year, month, monthrange(year, month)[1])

    @staticmethod
    def row_value(row: list[dict[str, Any]], column: str) -> Any:
        index = LeadFormulaContext.column_index(column) - 1
        if index < 0 or index >= len(row):
            return None
        return row[index].get("value")

    @staticmethod
    def column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def clean_sheet_name(name: str) -> str:
        return str(name or "").strip("'")

    @staticmethod
    def same_lookup(left: Any, right: Any) -> bool:
        if isinstance(left, datetime) and isinstance(right, datetime):
            return left.date() == right.date()
        if isinstance(left, date) and isinstance(right, datetime):
            return left == right.date()
        if isinstance(left, datetime) and isinstance(right, date):
            return left.date() == right
        return str(left) == str(right)

    @staticmethod
    def number(value: Any) -> float:
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    @staticmethod
    def _format_date(value: Any) -> str:
        if isinstance(value, datetime):
            value = value.date()
        if isinstance(value, date):
            return value.strftime("%d/%m/%Y")
        return str(value or "")


class WorkbookLike:
    @staticmethod
    def find_sheet_name(sheet_names: list[str], desired: str) -> str | None:
        desired_norm = WorkbookLoader._normalize_sheet_name(desired)
        for name in sheet_names:
            normalized = WorkbookLoader._normalize_sheet_name(name)
            if normalized == desired_norm:
                return name
        return None
