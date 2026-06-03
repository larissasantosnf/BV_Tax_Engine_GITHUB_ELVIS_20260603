from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
import math
from pathlib import Path
import re
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader
from engines.base_engine import GenericSheetEngine
from engine.lalur.lalur_dependencies import UnsupportedFormula
from engine.lalur.rules.semester_lookup_rules import SemesterLookupService


@dataclass
class EvaluationResult:
    supported: bool
    value: Any = None
    reason: str = ""


class LalurFormulaContext:
    def __init__(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
        rows: list[list[dict[str, Any]]],
        loader: WorkbookLoader,
    ) -> None:
        self.base_file = base_file
        self.balancete_file = balancete_file
        self.session = session
        self.rows = rows
        self.loader = loader
        self.workbook = load_workbook(base_file, data_only=True, read_only=True)
        self.closing_date = self._closing_date()
        self.semester_code = "01" if self.closing_date.month <= 6 else "02"
        self._semester_services: dict[str, SemesterLookupService] = {}
        self._range_lookup_indexes: dict[tuple[str, int, int], dict[str, Any]] = {}

    def close(self) -> None:
        self.workbook.close()

    def vlookup(self, lookup_value: Any, table_name: str, return_col: int) -> Any:
        direct_range = self._direct_sheet_range(table_name)
        if direct_range:
            sheet_name, start_col = direct_range
            normalized_sheet = WorkbookLoader._normalize_sheet_name(sheet_name)
            if normalized_sheet in {"01", "02"}:
                return self.semester_service(normalized_sheet).lookup(lookup_value, return_col, start_col=start_col)
            return self._range_lookup(sheet_name, lookup_value, start_col, return_col)
        normalized = WorkbookLoader._normalize_sheet_name(table_name)
        if normalized in {"semestre01", "semestre 01"}:
            return self.semester_service("01").lookup(lookup_value, return_col)
        if normalized in {"semestre02", "semestre 02"}:
            return self.semester_service("02").lookup(lookup_value, return_col)
        if normalized in {"aa"}:
            return self._range_lookup("AA", lookup_value, 3, return_col)
        if normalized.startswith("semestre"):
            return self.semester_service(table_name[-2:]).lookup(lookup_value, return_col)
        raise UnsupportedFormula(f"VLOOKUP table {table_name}")

    def _direct_sheet_range(self, table_name: str) -> tuple[str, int] | None:
        text = str(table_name or "").replace("$", "").strip()
        if "!" not in text:
            return None
        sheet_name, range_part = text.split("!", 1)
        sheet_name = sheet_name.strip().strip("'")
        first_ref = range_part.split(":", 1)[0]
        letters = "".join(char for char in first_ref if char.isalpha())
        if not letters:
            return None
        return sheet_name, self.column_index(letters)

    def semester_service(self, semester: str) -> SemesterLookupService:
        if semester not in self._semester_services:
            self._semester_services[semester] = SemesterLookupService(
                semester=semester,
                base_file=self.base_file,
                balancete_file=self.balancete_file,
                session=self.session,
                loader=self.loader,
                active_semester=self.semester_code,
                simulate_active=bool(self.session.get("_simulate_semester_lookup", True)),
            )
        return self._semester_services[semester]

    def reference_value(self, reference: str) -> Any:
        sheet_name, address = self._split_reference(reference)
        if ":" in address:
            return self.range_values(reference)
        if WorkbookLoader._normalize_sheet_name(sheet_name) == "lalur":
            return self.local_cell(address)
        return self.sheet_value(sheet_name, address)

    def range_values(self, reference: str) -> list[Any]:
        sheet_name, address = self._split_reference(reference)
        if ":" not in address:
            return [self.reference_value(reference)]
        start, end = address.split(":", 1)
        start_row, start_col = self._range_endpoint(sheet_name, start, is_end=False)
        end_row, end_col = self._range_endpoint(sheet_name, end, is_end=True)
        values: list[Any] = []
        if WorkbookLoader._normalize_sheet_name(sheet_name) != "lalur":
            matched = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, self._clean_sheet_name(sheet_name))
            if not matched:
                return values
            sheet = self.workbook[matched]
            for row in sheet.iter_rows(min_row=start_row, max_row=end_row, min_col=start_col, max_col=end_col, values_only=True):
                values.extend(row)
            return values
        for row in range(start_row, end_row + 1):
            for column in range(start_col, end_col + 1):
                cell_address = f"{self.column_name(column)}{row}"
                values.append(self.local_cell(cell_address))
        return values

    def local_cell(self, address: str) -> Any:
        row_number, column = self.split_address(address)
        if row_number <= 0 or row_number > len(self.rows):
            return None
        row = self.rows[row_number - 1]
        if column <= 0 or column > len(row):
            return None
        return row[column - 1].get("value")

    def set_cell(self, rows: list[list[dict[str, Any]]], address: str, value: Any, formula_text: str | None = None) -> None:
        row_number, column = self.split_address(address)
        while len(rows) < row_number:
            rows.append([])
        row = rows[row_number - 1]
        while len(row) < column:
            next_col = len(row) + 1
            row.append(GenericSheetEngine._cell(f"{self.column_name(next_col)}{row_number}", ""))
        row[column - 1].update({
            "address": address,
            "value": self.loader._clean_value(value),
            "formula": bool(formula_text),
            "formula_text": formula_text,
            "formula_display": "simulated_value" if formula_text else row[column - 1].get("formula_display"),
            "origin": "alterada",
        })

    def sheet_value(self, sheet_name: str, address: str) -> Any:
        matched = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, self._clean_sheet_name(sheet_name))
        if not matched:
            return None
        return self.workbook[matched][self._normalize_address(address)].value

    def _range_endpoint(self, sheet_name: str, address: str, is_end: bool) -> tuple[int, int]:
        clean = address.replace("$", "").strip()
        letters = "".join(char for char in clean if char.isalpha())
        digits = "".join(char for char in clean if char.isdigit())
        if digits:
            return int(digits), self.column_index(letters)
        max_row = len(self.rows)
        if WorkbookLoader._normalize_sheet_name(sheet_name) != "lalur":
            matched = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, self._clean_sheet_name(sheet_name))
            max_row = self.workbook[matched].max_row if matched else 0
        return (max_row if is_end else 1), self.column_index(letters)

    def _range_lookup(self, sheet_name: str, lookup_value: Any, start_col: int, return_col: int) -> Any:
        matched = WorkbookLoader.find_sheet_name(self.workbook.sheetnames, sheet_name)
        if not matched:
            return 0
        lookup_key = self.account_key(lookup_value)
        return self._range_lookup_index(matched, start_col, return_col).get(lookup_key, 0)

    def _range_lookup_index(self, sheet_name: str, start_col: int, return_col: int) -> dict[str, Any]:
        cache_key = (sheet_name, start_col, return_col)
        if cache_key in self._range_lookup_indexes:
            return self._range_lookup_indexes[cache_key]
        sheet = self.workbook[sheet_name]
        target_col = start_col + return_col - 1
        index: dict[str, Any] = {}
        for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=start_col, max_col=target_col, values_only=True):
            key = self.account_key(row[0] if row else None)
            if not key or key in index:
                continue
            value_offset = target_col - start_col
            index[key] = row[value_offset] if value_offset < len(row) else None
        self._range_lookup_indexes[cache_key] = index
        return index

    def _closing_date(self) -> date:
        g8 = self.local_cell("G8")
        if g8 not in (None, "") and not (self.session.get("year") and self.session.get("month")):
            return self.as_date(g8)
        year = int(self.session.get("year") or datetime.now().year)
        month = int(self.session.get("month") or 1)
        return date(year, month, monthrange(year, month)[1])

    def _split_reference(self, reference: str) -> tuple[str, str]:
        text = reference.replace("$", "").strip()
        if "!" not in text:
            return "LALUR", text
        sheet, address = text.split("!", 1)
        return self._clean_sheet_name(sheet), address

    @staticmethod
    def _clean_sheet_name(sheet_name: str) -> str:
        return str(sheet_name or "").strip().strip("'")

    @staticmethod
    def _normalize_address(address: str) -> str:
        return address.replace("$", "").strip()

    @staticmethod
    def as_date(value: Any) -> date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value).date()
            except ValueError:
                pass
        return date.today()

    @staticmethod
    def split_address(address: str) -> tuple[int, int]:
        clean = address.replace("$", "")
        letters = "".join(char for char in clean if char.isalpha())
        digits = "".join(char for char in clean if char.isdigit())
        return int(digits), LalurFormulaContext.column_index(letters)

    @staticmethod
    def column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name

    @staticmethod
    def account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()


class LalurFormulaEvaluator:
    def __init__(self, context: LalurFormulaContext) -> None:
        self.context = context

    def evaluate(self, formula: str) -> EvaluationResult:
        try:
            return EvaluationResult(True, self._eval(self._strip_equals(formula)))
        except UnsupportedFormula as exc:
            return EvaluationResult(False, reason=str(exc))
        except Exception as exc:
            return EvaluationResult(False, reason=f"{type(exc).__name__}: {exc}")

    def _eval(self, expression: str) -> Any:
        text = self._strip_outer_parentheses(expression.strip())
        if text == "":
            return 0
        if text.startswith("+") and len(text) > 1:
            return self._eval(text[1:])
        concat = self._split_top_level_tokens(text, "&")
        if len(concat) > 1:
            return "".join(str(self._eval(piece.strip()) or "") for piece in concat)
        comparison = self._split_comparison(text)
        if comparison:
            left, op, right = comparison
            return self._compare(self._eval(left), op, self._eval(right))
        operator = self._split_top_level(text, ["+", "-"])
        if operator:
            left, op, right = operator
            if left == "" and op == "-":
                return -self._number(self._eval(right))
            return self._number(self._eval(left)) + self._number(self._eval(right)) if op == "+" else self._number(self._eval(left)) - self._number(self._eval(right))
        operator = self._split_top_level(text, ["*", "/"])
        if operator:
            left, op, right = operator
            if op == "*":
                return self._number(self._eval(left)) * self._number(self._eval(right))
            denominator = self._number(self._eval(right))
            return "#DIV/0!" if denominator == 0 else self._number(self._eval(left)) / denominator
        if text.startswith("-"):
            return -self._number(self._eval(text[1:]))
        function_match = re.match(r"^([A-Z][A-Z0-9\.]*)\((.*)\)$", text, re.IGNORECASE)
        if function_match:
            return self._eval_function(function_match.group(1).upper(), function_match.group(2))
        if self._is_string_literal(text):
            return text[1:-1].replace('""', '"')
        if self._is_number_literal(text):
            return float(text.replace(",", ".")) if "." in text or "," in text else int(text)
        if text.upper() in {"TRUE", "FALSE"}:
            return text.upper() == "TRUE"
        if ":" in text:
            return self.context.range_values(text)
        if self._is_cell_or_sheet_reference(text):
            return self.context.reference_value(text)
        raise UnsupportedFormula(text)

    def _eval_function(self, name: str, args_text: str) -> Any:
        args = self._split_args(args_text)
        if name == "IFERROR":
            if len(args) < 2:
                raise UnsupportedFormula(f"IFERROR({args_text})")
            try:
                value = self._eval(args[0])
                return 0 if value is None else value
            except Exception:
                return self._eval(args[1])
        if name == "IF":
            if len(args) < 3:
                raise UnsupportedFormula(f"IF({args_text})")
            return self._eval(args[1]) if bool(self._eval(args[0])) else self._eval(args[2])
        if name == "VLOOKUP":
            if len(args) < 3:
                raise UnsupportedFormula(f"VLOOKUP({args_text})")
            return self.context.vlookup(self._eval(args[0]), self._table_name(args[1]), int(self._number(self._eval(args[2]))))
        if name == "INDIRECT":
            return self._eval_indirect(args_text)
        if name == "SUM":
            return sum(self._flatten_numbers(self._eval(arg)) for arg in args)
        if name == "ROUND":
            if len(args) < 2:
                raise UnsupportedFormula(f"ROUND({args_text})")
            return round(self._number(self._eval(args[0])), int(self._number(self._eval(args[1]))))
        if name == "ROUNDUP":
            factor = 10 ** int(self._number(self._eval(args[1])))
            return math.ceil(self._number(self._eval(args[0])) * factor) / factor
        if name == "SUMIF":
            if len(args) < 3:
                raise UnsupportedFormula(f"SUMIF({args_text})")
            condition_values = self._as_list(self._eval(args[0]))
            criteria = self._criteria(args[1])
            sum_values = self._as_list(self._eval(args[2]))
            return sum(
                self._number(sum_values[index] if index < len(sum_values) else condition_value)
                for index, condition_value in enumerate(condition_values)
                if self._matches_criteria(condition_value, criteria)
            )
        if name == "YEAR":
            return self.context.as_date(self._eval(args[0])).year
        if name == "MONTH":
            return self.context.as_date(self._eval(args[0])).month
        if name == "TEXT":
            value = self._eval(args[0])
            fmt = str(self._eval(args[1]) or "")
            return f"{int(self._number(value)):02d}" if fmt == "00" else str(value)
        if name == "EOMONTH":
            base = self.context.as_date(self._eval(args[0]))
            offset = int(self._number(self._eval(args[1])))
            month_index = (base.year * 12 + base.month - 1) + offset
            year = month_index // 12
            month = month_index % 12 + 1
            return date(year, month, monthrange(year, month)[1])
        if name == "DATE":
            if len(args) < 3:
                raise UnsupportedFormula(f"DATE({args_text})")
            return date(
                int(self._number(self._eval(args[0]))),
                int(self._number(self._eval(args[1]))),
                int(self._number(self._eval(args[2]))),
            )
        if name == "ISERROR":
            try:
                self._eval(args[0])
                return False
            except Exception:
                return True
        if name == "CONCATENATE":
            return "".join(str(self._eval(arg) or "") for arg in args)
        raise UnsupportedFormula(f"{name}({args_text})")

    def _eval_indirect(self, args_text: str) -> str:
        pieces = self._split_top_level_tokens(args_text, "&")
        return "".join(str(self._eval(piece.strip()) or "") for piece in pieces)

    def _table_name(self, expression: str) -> str:
        text = expression.strip()
        if text.upper().startswith("INDIRECT("):
            return str(self._eval(text))
        if self._is_string_literal(text):
            return str(self._eval(text))
        if "!" in text:
            return text
        return text.strip("'")


    @staticmethod
    def _strip_equals(formula: str) -> str:
        text = str(formula or "").strip()
        return text[1:] if text.startswith("=") else text

    def _split_args(self, text: str) -> list[str]:
        return [item.strip() for item in self._split_top_level_tokens(text, ",")]

    @staticmethod
    def _split_top_level_tokens(text: str, separator: str) -> list[str]:
        tokens: list[str] = []
        depth = 0
        quoted = False
        start = 0
        for index, char in enumerate(text):
            if char == '"':
                quoted = not quoted
            elif not quoted:
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                elif char == separator and depth == 0:
                    tokens.append(text[start:index])
                    start = index + 1
        tokens.append(text[start:])
        return tokens

    def _split_top_level(self, text: str, operators: list[str]) -> tuple[str, str, str] | None:
        depth = 0
        quoted = False
        for index in range(len(text) - 1, -1, -1):
            char = text[index]
            if char == '"':
                quoted = not quoted
            elif not quoted:
                if char == ")":
                    depth += 1
                elif char == "(":
                    depth -= 1
                elif depth == 0 and char in operators:
                    if char in {"+", "-"} and self._is_unary_operator(text, index):
                        continue
                    return text[:index].strip(), char, text[index + 1:].strip()
        return None

    @staticmethod
    def _is_unary_operator(text: str, index: int) -> bool:
        if index == 0:
            return True
        return text[index - 1] in "(,+-*/=<>&"

    def _split_comparison(self, text: str) -> tuple[str, str, str] | None:
        depth = 0
        quoted = False
        for index, char in enumerate(text):
            if char == '"':
                quoted = not quoted
            elif not quoted:
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                elif depth == 0:
                    for op in ("<>", ">=", "<=", "=", ">", "<"):
                        if text.startswith(op, index):
                            return text[:index].strip(), op, text[index + len(op):].strip()
        return None

    def _strip_outer_parentheses(self, text: str) -> str:
        while text.startswith("(") and text.endswith(")") and self._encloses_whole_expression(text):
            text = text[1:-1].strip()
        return text

    @staticmethod
    def _encloses_whole_expression(text: str) -> bool:
        depth = 0
        quoted = False
        for index, char in enumerate(text):
            if char == '"':
                quoted = not quoted
            elif not quoted:
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0 and index != len(text) - 1:
                        return False
        return depth == 0

    @staticmethod
    def _compare(left: Any, op: str, right: Any) -> bool:
        if isinstance(left, str) or isinstance(right, str):
            left_value = str(left or "")
            right_value = str(right or "")
            return {
                "=": left_value == right_value,
                "<>": left_value != right_value,
                ">": left_value > right_value,
                "<": left_value < right_value,
                ">=": left_value >= right_value,
                "<=": left_value <= right_value,
            }.get(op, False)
        else:
            left_value = LalurFormulaEvaluator._number(left)
            right_value = LalurFormulaEvaluator._number(right)
            if op == "=":
                return abs(left_value - right_value) <= 0.01
            if op == "<>":
                return abs(left_value - right_value) > 0.01
        return {
            ">": left_value > right_value,
            "<": left_value < right_value,
            ">=": left_value >= right_value,
            "<=": left_value <= right_value,
        }.get(op, False)

    def _criteria(self, text: str) -> tuple[str, float | str]:
        raw = text.strip()
        quoted = raw.startswith('"') and raw.endswith('"')
        if quoted:
            raw = raw[1:-1]
        for op in (">=", "<=", "<>", ">", "<", "="):
            if raw.startswith(op):
                target = raw[len(op):]
                try:
                    return op, float(target)
                except ValueError:
                    return op, target
        if not quoted and self._is_cell_or_sheet_reference(raw):
            value = self._eval(raw)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return "=", float(value)
            return "=", "" if value is None else str(value)
        try:
            return "=", float(raw)
        except ValueError:
            return "=", raw

    def _matches_criteria(self, value: Any, criteria: tuple[str, float | str]) -> bool:
        op, target = criteria
        if isinstance(target, float):
            numeric_value = self._number_for_criteria(value)
            return False if numeric_value is None else self._compare(numeric_value, op, target)
        return self._compare(value, op, target)

    @staticmethod
    def _as_list(value: Any) -> list[Any]:
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _flatten_numbers(value: Any) -> float:
        if isinstance(value, list):
            return sum(LalurFormulaEvaluator._flatten_numbers(item) for item in value)
        return LalurFormulaEvaluator._number(value)

    @staticmethod
    def _number(value: Any) -> float:
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if isinstance(value, datetime | date):
            return float(value.toordinal())
        if value in (None, ""):
            return 0.0
        if isinstance(value, str):
            text = value.strip()
            if text in {"-", ""}:
                return 0.0
            if text.count(",") == 1 and all(char.isdigit() or char in ",.-" for char in text):
                try:
                    return float(text.replace(".", "").replace(",", "."))
                except ValueError:
                    return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _number_for_criteria(value: Any) -> float | None:
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if isinstance(value, datetime | date):
            return float(value.toordinal())
        if value in (None, ""):
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            text = value.strip()
            if text in {"-", ""}:
                return None
            if all(char.isdigit() or char in ",.-" for char in text):
                try:
                    return float(text.replace(".", "").replace(",", ".") if "," in text else text)
                except ValueError:
                    return None
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _is_number_literal(text: str) -> bool:
        return re.fullmatch(r"\d+(?:[\.,]\d+)?", text) is not None

    @staticmethod
    def _is_string_literal(text: str) -> bool:
        return len(text) >= 2 and text.startswith('"') and text.endswith('"')

    @staticmethod
    def _is_cell_or_sheet_reference(text: str) -> bool:
        sheet = r"(?:'[^']+'|[A-Za-z0-9_ .&/çÇãÃáÁéÉíÍóÓúÚ-]+)!"
        address = r"\$?[A-Z]{1,3}\$?\d+"
        return re.fullmatch(rf"(?:{sheet})?{address}", text) is not None
