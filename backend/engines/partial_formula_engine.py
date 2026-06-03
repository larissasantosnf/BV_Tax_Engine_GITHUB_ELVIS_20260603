from __future__ import annotations

import ast
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import math
import operator
import re
import time
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter

from core.workbook_loader import WorkbookLoader
from engines.base_engine import GenericSheetEngine


class UnsupportedFormula(Exception):
    pass


class FormulaEvaluationError(Exception):
    pass


@dataclass(frozen=True)
class RangeRef:
    sheet_name: str
    range_ref: str


class PartialFormulaSheetEngine(GenericSheetEngine):
    partial_status = "PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "ENGINE_DIAGNOSED"
    not_treatment_message = "Sheet nao esta liberada como destino de tratamento nesta fase."
    implemented_families = {
        "direct_reference",
        "direct_arithmetic",
        "sum_arithmetic",
        "round_arithmetic",
        "if_logic",
        "iferror_simple",
        "lookup_vlookup",
        "lookup_hlookup",
        "sumif",
        "sumifs",
        "indirect_dynamic_reference",
        "date_text_or_error_function",
        "external_reference",
        "ok_nok_check",
    }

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

        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        same_destination_treatments = [
            item for item in treatments
            if self._same_destination(item.get("destination"), self.sheet_name)
        ]
        pending_rules = []
        if same_destination_treatments:
            pending_rules.append(self.not_treatment_message)

        partial = {
            "enabled": False,
            "total_formulas": 0,
            "implemented": 0,
            "compared": 0,
            "validated": 0,
            "divergences": [],
            "pending": [],
            "family_counts": {},
            "implemented_family_counts": {},
            "dependencies": [],
        }
        status = self.status
        if session.get("_evaluate_partial_formulas"):
            partial = self._evaluate_partial_formulas(
                base_file=base_file,
                timeout_seconds=int(session.get("_timeout_seconds") or 120),
                session=session,
            )
            status = self.partial_status if partial["implemented"] else self.status

        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": rows_before,
            "rows": list(model.get("rows", [])) if include_rows else [],
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "partial_formula_engine",
                "module_status": status,
                "diagnostic_status": self.diagnostic_status,
                "treatment_destination_enabled": False,
                "implemented_families": sorted(self.implemented_families),
                "partial_formula_validation": partial,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
            },
            "validations": self._validate(model, []),
            "pending_rules": pending_rules,
            "status": status,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _evaluate_partial_formulas(self, base_file: str | Path, timeout_seconds: int, session: dict[str, Any] | None = None) -> dict[str, Any]:
        session = session or {}
        started = time.monotonic()
        formula_wb = load_workbook(base_file, data_only=False, read_only=True, keep_vba=False)
        values_wb = load_workbook(base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            sheet_name = WorkbookLoader.find_sheet_name(formula_wb.sheetnames, self.sheet_name)
            if not sheet_name:
                return self._empty_partial()
            formula_ws = formula_wb[sheet_name]
            values_ws = values_wb[sheet_name]
            formula_reference_context = self._formula_reference_context(values_wb, sheet_name, session)
            evaluator = SafeFormulaEvaluator(
                values_wb,
                sheet_name,
                today=formula_reference_context.get("today"),
            )
            total = implemented = compared = validated = 0
            divergences: list[dict[str, Any]] = []
            pending: list[dict[str, Any]] = []
            family_counts: dict[str, int] = {}
            implemented_family_counts: dict[str, int] = {}
            pending_family_counts: dict[str, int] = {}
            pending_type_counts: dict[str, int] = {}
            dependencies: dict[str, int] = {}
            for row in formula_ws.iter_rows():
                if time.monotonic() - started > timeout_seconds:
                    pending.append({"reason": "timeout", "message": f"Timeout apos {timeout_seconds}s."})
                    break
                for cell in row:
                    formula = cell.value
                    if not (isinstance(formula, str) and formula.startswith("=")):
                        continue
                    total += 1
                    family = formula_family(formula)
                    family_counts[family] = family_counts.get(family, 0) + 1
                    for dep in formula_dependencies(formula):
                        dependencies[dep] = dependencies.get(dep, 0) + 1
                    if family not in self.implemented_families:
                        pending_type = classify_pending_type(formula, family, self.sheet_name)
                        pending_family_counts[family] = pending_family_counts.get(family, 0) + 1
                        pending_type_counts[pending_type] = pending_type_counts.get(pending_type, 0) + 1
                        if len(pending) < 100:
                            pending.append({"cell": cell.coordinate, "family": family, "formula": formula, "reason": "family_not_implemented", "pending_type": pending_type})
                        continue
                    try:
                        value = evaluator.evaluate(formula)
                    except Exception as exc:
                        pending_type = classify_pending_type(formula, family, self.sheet_name)
                        pending_family_counts[family] = pending_family_counts.get(family, 0) + 1
                        pending_type_counts[pending_type] = pending_type_counts.get(pending_type, 0) + 1
                        if len(pending) < 100:
                            pending.append({"cell": cell.coordinate, "family": family, "formula": formula, "reason": type(exc).__name__, "pending_type": pending_type})
                        continue
                    implemented += 1
                    compared += 1
                    implemented_family_counts[family] = implemented_family_counts.get(family, 0) + 1
                    cache = values_ws[cell.coordinate].value
                    if compatible(value, cache):
                        validated += 1
                    elif len(divergences) < 100:
                        divergences.append({
                            "cell": cell.coordinate,
                            "family": family,
                            "formula": formula,
                            "calculated_value": value,
                            "excel_cached_value": cache,
                        })
            return {
                "enabled": True,
                "total_formulas": total,
                "implemented": implemented,
                "compared": compared,
                "validated": validated,
                "divergent_count": max(compared - validated, len(divergences)),
                "divergences": divergences,
                "pending_count": max(total - implemented, len(pending)),
                "pending": pending,
                "family_counts": family_counts,
                "implemented_family_counts": implemented_family_counts,
                "pending_family_counts": pending_family_counts,
                "pending_type_counts": pending_type_counts,
                "dependencies": [{"sheet": key, "formula_count": value} for key, value in sorted(dependencies.items())],
                "cache_comparison_scope": "against_current_workbook_cache",
                "formula_reference_context": formula_reference_context,
            }
        finally:
            formula_wb.close()
            values_wb.close()

    def _formula_reference_context(self, values_wb, sheet_name: str, session: dict[str, Any]) -> dict[str, Any]:
        return {}

    @staticmethod
    def _empty_partial() -> dict[str, Any]:
        return {
            "enabled": True,
            "total_formulas": 0,
            "implemented": 0,
            "compared": 0,
            "validated": 0,
            "divergent_count": 0,
            "divergences": [],
            "pending_count": 0,
            "pending": [],
            "family_counts": {},
            "implemented_family_counts": {},
            "pending_family_counts": {},
            "pending_type_counts": {},
            "dependencies": [],
            "formula_reference_context": {},
        }


class SafeFormulaEvaluator:
    UNSUPPORTED_TOKENS = (
        "PROCV",
        "SOMASE",
        "SOMASES",
    )

    def __init__(self, values_wb, sheet_name: str, today: Any | None = None) -> None:
        self.values_wb = values_wb
        self.sheet_name = sheet_name
        self.today = as_datetime(today) if today not in (None, "") else None
        self._range_cache: dict[RangeRef, list[list[Any]]] = {}
        self._named_cache: dict[str, RangeRef | None] = {}

    def evaluate(self, formula: str) -> Any:
        expr = formula.strip()
        if expr.startswith("="):
            expr = expr[1:].strip()
        if not expr:
            return None
        upper = expr.upper()
        if any(token in upper for token in self.UNSUPPORTED_TOKENS):
            raise UnsupportedFormula("unsupported_function")
        return self._eval_expr(expr)

    def _eval_expr(self, expr: str) -> Any:
        expr = strip_outer_parentheses(expr.strip())
        if is_quoted_literal(expr):
            return expr[1:-1]
        if expr.upper() == "TRUE":
            return True
        if expr.upper() == "FALSE":
            return False
        concat_parts = split_top_level(expr, "&")
        if len(concat_parts) > 1:
            return "".join(str(self._eval_expr(part) or "") for part in concat_parts)
        comparison = split_comparison(expr)
        if comparison:
            left, op, right = comparison
            return compare_values(self._eval_expr(left), self._eval_expr(right), op)
        function = parse_function(expr)
        if function:
            name, args = function
            name = name.upper()
            if name == "TODAY":
                if args:
                    raise UnsupportedFormula("today_args")
                if self.today is None:
                    raise UnsupportedFormula("today_reference_missing")
                return self.today
            if name == "SUM":
                return sum(self._sum_arg(arg) for arg in args)
            if name == "MAX":
                return max(self._numeric_arg_values(args), default=0.0)
            if name == "SUMIF":
                if len(args) not in (2, 3):
                    raise UnsupportedFormula("sumif_args")
                criteria_range = self._range_ref(args[0])
                criteria = self._eval_criteria(args[1])
                sum_range = self._range_ref(args[2]) if len(args) == 3 else criteria_range
                return self._sumif(criteria_range, criteria, sum_range)
            if name == "SUMIFS":
                if len(args) < 3 or len(args) % 2 != 1:
                    raise UnsupportedFormula("sumifs_args")
                sum_range = self._range_ref(args[0])
                conditions = []
                for index in range(1, len(args), 2):
                    conditions.append((self._range_ref(args[index]), self._eval_criteria(args[index + 1])))
                return self._sumifs(sum_range, conditions)
            if name == "ROUND":
                if len(args) != 2:
                    raise UnsupportedFormula("round_args")
                return round(to_number(self._eval_expr(args[0])), int(to_number(self._eval_expr(args[1]))))
            if name == "ABS":
                if len(args) != 1:
                    raise UnsupportedFormula("abs_args")
                return abs(to_number(self._eval_expr(args[0])))
            if name == "TRUNC":
                if len(args) not in (1, 2):
                    raise UnsupportedFormula("trunc_args")
                digits = int(to_number(self._eval_expr(args[1]))) if len(args) == 2 else 0
                return trunc_number(to_number(self._eval_expr(args[0])), digits)
            if name == "VLOOKUP":
                if len(args) not in (3, 4):
                    raise UnsupportedFormula("vlookup_args")
                if len(args) == 4 and self._truthy(self._eval_expr(args[3])):
                    raise UnsupportedFormula("vlookup_approximate")
                return self._vlookup(self._eval_expr(args[0]), self._range_ref(args[1]), int(to_number(self._eval_expr(args[2]))))
            if name == "HLOOKUP":
                if len(args) not in (3, 4):
                    raise UnsupportedFormula("hlookup_args")
                if len(args) == 4 and self._truthy(self._eval_expr(args[3])):
                    raise UnsupportedFormula("hlookup_approximate")
                return self._hlookup(self._eval_expr(args[0]), self._range_ref(args[1]), int(to_number(self._eval_expr(args[2]))))
            if name == "IF":
                if len(args) < 2:
                    raise UnsupportedFormula("if_args")
                return self._eval_expr(args[1] if self._truthy(self._eval_expr(args[0])) else (args[2] if len(args) > 2 else ""))
            if name == "IFERROR":
                if len(args) != 2:
                    raise UnsupportedFormula("iferror_args")
                try:
                    return self._eval_expr(args[0])
                except UnsupportedFormula:
                    raise
                except Exception:
                    return self._eval_expr(args[1])
            if name == "AND":
                return all(self._truthy(self._eval_expr(arg)) for arg in args)
            if name == "OR":
                return any(self._truthy(self._eval_expr(arg)) for arg in args)
            if name in ("ISERROR", "ISERR"):
                if len(args) != 1:
                    raise UnsupportedFormula("iserror_args")
                try:
                    self._eval_expr(args[0])
                    return False
                except Exception:
                    return True
            if name == "INDIRECT":
                if len(args) != 1:
                    raise UnsupportedFormula("indirect_args")
                ref = self._range_ref(str(self._eval_expr(args[0])))
                if ":" not in ref.range_ref:
                    matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, ref.sheet_name)
                    if not matched:
                        raise FormulaEvaluationError(f"missing_sheet:{ref.sheet_name}")
                    return self.values_wb[matched][ref.range_ref].value
                return ref
            if name == "DATE":
                if len(args) != 3:
                    raise UnsupportedFormula("date_args")
                return datetime(int(to_number(self._eval_expr(args[0]))), int(to_number(self._eval_expr(args[1]))), int(to_number(self._eval_expr(args[2]))))
            if name == "EOMONTH":
                if len(args) != 2:
                    raise UnsupportedFormula("eomonth_args")
                return eomonth(self._eval_expr(args[0]), int(to_number(self._eval_expr(args[1]))))
            if name == "WORKDAY":
                if len(args) not in (2, 3):
                    raise UnsupportedFormula("workday_args")
                holidays = self._range_values(args[2]) if len(args) == 3 else []
                return workday(self._eval_expr(args[0]), int(to_number(self._eval_expr(args[1]))), holidays)
            if name == "MONTH":
                if len(args) != 1:
                    raise UnsupportedFormula("month_args")
                return as_datetime(self._eval_expr(args[0])).month
            if name == "YEAR":
                if len(args) != 1:
                    raise UnsupportedFormula("year_args")
                return as_datetime(self._eval_expr(args[0])).year
            if name == "TEXT":
                if len(args) != 2:
                    raise UnsupportedFormula("text_args")
                return excel_text(self._eval_expr(args[0]), str(self._eval_expr(args[1])))
            if name == "UPPER":
                if len(args) != 1:
                    raise UnsupportedFormula("upper_args")
                return str(self._eval_expr(args[0]) or "").upper()
            if name == "RIGHT":
                if len(args) not in (1, 2):
                    raise UnsupportedFormula("right_args")
                count = int(to_number(self._eval_expr(args[1]))) if len(args) == 2 else 1
                return str(self._eval_expr(args[0]) or "")[-count:]
            if name == "LEFT":
                if len(args) not in (1, 2):
                    raise UnsupportedFormula("left_args")
                count = int(to_number(self._eval_expr(args[1]))) if len(args) == 2 else 1
                return str(self._eval_expr(args[0]) or "")[:count]
            if name == "COLUMN":
                if len(args) > 1:
                    raise UnsupportedFormula("column_args")
                if not args:
                    raise UnsupportedFormula("column_current_cell")
                _, cell_ref = split_reference(args[0])
                match = re.match(r"\$?([A-Z]{1,3})", cell_ref.strip())
                if not match:
                    raise UnsupportedFormula("column_ref")
                return column_index_from_string(match.group(1))
            if name == "ROW":
                if len(args) > 1:
                    raise UnsupportedFormula("row_args")
                if not args:
                    raise UnsupportedFormula("row_current_cell")
                _, cell_ref = split_reference(args[0])
                match = re.search(r"\$?(\d+)", cell_ref.strip())
                if not match:
                    raise UnsupportedFormula("row_ref")
                return int(match.group(1))
            if name == "VALUE":
                if len(args) != 1:
                    raise UnsupportedFormula("value_args")
                return to_number(self._eval_expr(args[0]))
            if name == "CHAR":
                if len(args) != 1:
                    raise UnsupportedFormula("char_args")
                return chr(int(to_number(self._eval_expr(args[0]))))
            raise UnsupportedFormula(name)
        if is_cell_reference(expr):
            return self._reference_value(expr)
        if self._is_named_range(expr):
            return self._range_ref(expr)
        return self._eval_arithmetic(expr)

    def _sum_arg(self, arg: str) -> float:
        arg = arg.strip()
        if ":" in arg and is_range_reference(arg):
            return sum(to_sum_number(value) for value in self._range_values(arg))
        value = self._eval_expr(arg)
        if isinstance(value, RangeRef):
            return sum(to_sum_number(item) for row in self._range_rows(value) for item in row)
        return to_sum_number(value)

    def _numeric_arg_values(self, args: list[str]) -> list[float]:
        values = []
        for arg in args:
            arg = arg.strip()
            if ":" in arg and is_range_reference(arg):
                values.extend(to_sum_number(value) for value in self._range_values(arg))
            else:
                values.append(to_sum_number(self._eval_expr(arg)))
        return values

    def _eval_arithmetic(self, expr: str) -> Any:
        py_expr = replace_inline_functions(expr, self._eval_expr)
        py_expr = replace_percentages(py_expr)
        py_expr = replace_references(py_expr, lambda ref: repr(inline_literal(self._reference_value(ref))))
        tree = ast.parse(py_expr, mode="eval")
        return eval_ast(tree.body)

    def _eval_criteria(self, expr: str) -> Any:
        expr = expr.strip()
        if expr.startswith('"') and expr.endswith('"'):
            return expr[1:-1]
        return self._eval_expr(expr)

    def _reference_value(self, ref: str) -> Any:
        sheet_name, cell_ref = split_reference(ref)
        sheet_name = sheet_name or self.sheet_name
        matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, sheet_name)
        if not matched:
            raise UnsupportedFormula(f"missing_sheet:{sheet_name}")
        return self.values_wb[matched][cell_ref.replace("$", "")].value

    def _range_values(self, ref: str) -> list[Any]:
        range_ref_obj = self._range_ref(ref)
        sheet_name, range_ref = range_ref_obj.sheet_name, range_ref_obj.range_ref
        matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, sheet_name)
        if not matched:
            raise FormulaEvaluationError(f"missing_sheet:{sheet_name}")
        return [cell.value for row in self.values_wb[matched][range_ref] for cell in row]

    def _range_rows(self, range_ref: RangeRef) -> list[list[Any]]:
        if range_ref in self._range_cache:
            return self._range_cache[range_ref]
        matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, range_ref.sheet_name)
        if not matched:
            raise FormulaEvaluationError(f"missing_sheet:{range_ref.sheet_name}")
        rows = [[cell.value for cell in row] for row in self.values_wb[matched][range_ref.range_ref]]
        self._range_cache[range_ref] = rows
        return rows

    def _range_ref(self, expr: Any) -> RangeRef:
        if isinstance(expr, RangeRef):
            return expr
        ref = str(expr).strip()
        function = parse_function(ref)
        if function and function[0].upper() == "INDIRECT":
            indirect_value = self._eval_expr(ref)
            if isinstance(indirect_value, RangeRef):
                return indirect_value
            return self._range_ref(indirect_value)
        if is_named_range_token(ref):
            named = self._named_range(ref)
            if named:
                return named
        if "!" in ref or ":" in ref:
            sheet_name, range_ref = split_reference(ref)
            sheet_name = sheet_name or self.sheet_name
            matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, sheet_name)
            if not matched:
                raise FormulaEvaluationError(f"missing_sheet:{sheet_name}")
            return RangeRef(matched, normalize_range_ref(self.values_wb[matched], range_ref))
        raise FormulaEvaluationError(f"range_ref:{ref}")

    def _named_range(self, name: str) -> RangeRef | None:
        if name in self._named_cache:
            return self._named_cache[name]
        try:
            destinations = list(self.values_wb.defined_names[name].destinations)
        except Exception:
            self._named_cache[name] = None
            return None
        if not destinations:
            self._named_cache[name] = None
            return None
        sheet_name, range_ref = destinations[0]
        matched = WorkbookLoader.find_sheet_name(self.values_wb.sheetnames, sheet_name)
        if not matched:
            self._named_cache[name] = None
            return None
        resolved = RangeRef(matched, normalize_range_ref(self.values_wb[matched], range_ref))
        self._named_cache[name] = resolved
        return resolved

    def _is_named_range(self, expr: str) -> bool:
        return is_named_range_token(expr) and self._named_range(expr) is not None

    def _vlookup(self, lookup_value: Any, table_ref: RangeRef, col_index: int) -> Any:
        if col_index < 1:
            raise FormulaEvaluationError("vlookup_col_index")
        if lookup_value in (None, ""):
            raise FormulaEvaluationError("vlookup_blank_lookup")
        for row in self._range_rows(table_ref):
            if len(row) >= col_index and lookup_equal(row[0], lookup_value):
                return row[col_index - 1]
        raise FormulaEvaluationError("vlookup_not_found")

    def _hlookup(self, lookup_value: Any, table_ref: RangeRef, row_index: int) -> Any:
        if row_index < 1:
            raise FormulaEvaluationError("hlookup_row_index")
        if lookup_value in (None, ""):
            raise FormulaEvaluationError("hlookup_blank_lookup")
        rows = self._range_rows(table_ref)
        if not rows or len(rows) < row_index:
            raise FormulaEvaluationError("hlookup_row_index_out_of_range")
        for col_index, value in enumerate(rows[0]):
            if lookup_equal(value, lookup_value):
                target_row = rows[row_index - 1]
                if col_index >= len(target_row):
                    raise FormulaEvaluationError("hlookup_col_index_out_of_range")
                return target_row[col_index]
        raise FormulaEvaluationError("hlookup_not_found")

    def _sumif(self, criteria_range: RangeRef, criteria: Any, sum_range: RangeRef) -> float:
        criteria_values = flatten(self._range_rows(criteria_range))
        sum_values = flatten(self._range_rows(sum_range))
        total = 0.0
        for index, value in enumerate(criteria_values):
            if criteria_matches(value, criteria):
                total += to_sum_number(sum_values[index] if index < len(sum_values) else 0)
        return total

    def _sumifs(self, sum_range: RangeRef, conditions: list[tuple[RangeRef, Any]]) -> float:
        sum_values = flatten(self._range_rows(sum_range))
        condition_values = [(flatten(self._range_rows(ref)), criteria) for ref, criteria in conditions]
        total = 0.0
        for index, value in enumerate(sum_values):
            if all(index < len(values) and criteria_matches(values[index], criteria) for values, criteria in condition_values):
                total += to_sum_number(value)
        return total

    @staticmethod
    def _truthy(value: Any) -> bool:
        if isinstance(value, str):
            return value.strip().upper() not in ("", "FALSE", "FALSO", "0")
        return bool(value)


def formula_family(formula: str) -> str:
    upper = formula.upper()
    if "VLOOKUP" in upper or "PROCV" in upper:
        return "lookup_vlookup"
    if "HLOOKUP" in upper:
        return "lookup_hlookup"
    if "SUMIFS" in upper or "SOMASES" in upper:
        return "sumifs"
    if "SUMIF" in upper or "SOMASE" in upper:
        return "sumif"
    if "INDIRECT" in upper:
        return "indirect_dynamic_reference"
    if any(token in upper for token in ("TODAY", "EOMONTH", "WORKDAY", "DATE(", "MONTH(", "YEAR(", "TEXT(", "ISERROR", "ISERR", "LEFT(", "RIGHT(", "UPPER(", "COLUMN(", "ROW(", "VALUE(")):
        return "date_text_or_error_function"
    if "IFERROR" in upper:
        return "iferror_simple"
    if re.search(r"=\s*IF\s*\(", formula, re.IGNORECASE):
        if '"OK"' in upper or '"NÃO"' in upper or '"NAO"' in upper:
            return "ok_nok_check"
        return "if_logic"
    if "ROUND" in upper:
        return "round_arithmetic"
    if "SUM(" in upper:
        return "sum_arithmetic"
    if "MAX(" in upper:
        return "sum_arithmetic"
    if re.fullmatch(r"=\s*'?[^=]+!\$?[A-Z]{1,3}\$?\d+\s*", formula) or re.fullmatch(r"=\s*\$?[A-Z]{1,3}\$?\d+\s*", formula):
        return "direct_reference"
    if re.search(r"[+\-*/]", formula):
        return "direct_arithmetic"
    if "!" in upper:
        return "external_reference"
    return "other_formula"


def formula_dependencies(formula: str) -> set[str]:
    deps = set()
    for match in re.finditer(r"(?:'([^']+)'|([A-Za-z0-9_ &.\-ÇçÃãÁáÉéÍíÓóÚú]+))!", formula):
        deps.add((match.group(1) or match.group(2) or "").strip())
    if "SEMESTRE" in formula.upper():
        deps.add("SEMESTRE01/02")
    return deps


def classify_pending_type(formula: str, family: str, current_sheet: str) -> str:
    deps = {dep.strip("-&") for dep in formula_dependencies(formula)}
    circular_sheets = {"CT", "OFD", "IRPJ", "CSLL"}
    if (deps & (circular_sheets - {current_sheet})) and family in {
        "lookup_vlookup",
        "sumif",
        "sumifs",
        "indirect_dynamic_reference",
        "direct_arithmetic",
        "round_arithmetic",
        "if_logic",
        "iferror_simple",
    }:
        return "CIRCULAR"
    if family == "lookup_vlookup":
        return "VLOOKUP"
    if family == "lookup_hlookup":
        return "HLOOKUP"
    if family in {"sumif", "sumifs"}:
        return "SUMIF/SUMIFS"
    if family == "indirect_dynamic_reference":
        return "INDIRECT"
    if family == "date_text_or_error_function":
        return "DATA/TEXTO"
    if family in {"direct_arithmetic", "round_arithmetic", "if_logic", "iferror_simple"}:
        return "MISTA"
    return "BUSINESS_RULE"


def parse_function(expr: str) -> tuple[str, list[str]] | None:
    expr = expr.strip()
    match = re.match(r"([A-Za-z]+)\s*\(", expr, re.DOTALL)
    if not match:
        return None
    open_index = expr.find("(", match.start(0))
    close_index = find_closing_parenthesis(expr, open_index)
    if close_index is None or expr[close_index + 1:].strip():
        return None
    return match.group(1), split_args(expr[open_index + 1:close_index])


def split_args(text: str) -> list[str]:
    if not text.strip():
        return []
    return [part.strip() for part in split_top_level(text, ",")]


def split_top_level(text: str, separator: str) -> list[str]:
    parts = []
    depth = 0
    in_string = False
    in_sheet_quote = False
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == '"' and not in_sheet_quote:
            in_string = not in_string
        elif char == "'" and not in_string:
            in_sheet_quote = not in_sheet_quote
        elif not in_string and not in_sheet_quote:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == separator and depth == 0:
                parts.append(text[start:index])
                start = index + 1
        index += 1
    parts.append(text[start:])
    return parts


def split_comparison(expr: str) -> tuple[str, str, str] | None:
    depth = 0
    in_string = False
    for index, char in enumerate(expr):
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif depth == 0:
            for op in ("<>", ">=", "<=", "=", ">", "<"):
                if expr.startswith(op, index):
                    return expr[:index], op, expr[index + len(op):]
    return None


def compare_values(left: Any, right: Any, op: str) -> bool:
    if op == "=":
        return compatible(left, right)
    if op == "<>":
        return not compatible(left, right)
    if isinstance(left, (datetime, date)) or isinstance(right, (datetime, date)):
        left_dt = as_datetime(left)
        right_dt = as_datetime(right)
        return {
            ">": operator.gt,
            "<": operator.lt,
            ">=": operator.ge,
            "<=": operator.le,
        }[op](left_dt, right_dt)
    left_num = to_number(left)
    right_num = to_number(right)
    return {
        ">": operator.gt,
        "<": operator.lt,
        ">=": operator.ge,
        "<=": operator.le,
    }[op](left_num, right_num)


def strip_outer_parentheses(expr: str) -> str:
    while expr.startswith("(") and expr.endswith(")") and balanced(expr[1:-1]):
        expr = expr[1:-1].strip()
    return expr


def balanced(text: str) -> bool:
    depth = 0
    in_string = False
    for char in text:
        if char == '"':
            in_string = not in_string
        elif not in_string:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0 and not in_string


def is_quoted_literal(expr: str) -> bool:
    if not (expr.startswith('"') and expr.endswith('"')):
        return False
    in_string = False
    for index, char in enumerate(expr):
        if char == '"':
            in_string = not in_string
            if not in_string and index != len(expr) - 1:
                return False
    return not in_string


def is_cell_reference(expr: str) -> bool:
    return re.fullmatch(r"(?:'[^']+'!|[A-Za-z0-9_ &.ÇçÃãÁáÉéÍíÓóÚú][A-Za-z0-9_ &.\-ÇçÃãÁáÉéÍíÓóÚú]*!)?\$?[A-Z]{1,3}\$?\d+", expr.strip()) is not None


def is_range_reference(expr: str) -> bool:
    return re.fullmatch(r"(?:'[^']+'!|[A-Za-z0-9_ &.ÇçÃãÁáÉéÍíÓóÚú][A-Za-z0-9_ &.\-ÇçÃãÁáÉéÍíÓóÚú]*!)?\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+", expr.strip()) is not None


def split_reference(ref: str) -> tuple[str | None, str]:
    ref = ref.strip()
    if "!" not in ref:
        return None, ref
    sheet, cell = ref.rsplit("!", 1)
    return sheet.strip("'"), cell


REF_RE = re.compile(r"(?:'[^']+'!|[A-Za-z0-9_ &.ÇçÃãÁáÉéÍíÓóÚú][A-Za-z0-9_ &.\-ÇçÃãÁáÉéÍíÓóÚú]*!)?\$?[A-Z]{1,3}\$?\d+")


def replace_references(expr: str, resolver) -> str:
    return REF_RE.sub(lambda match: resolver(match.group(0)), expr)


def replace_percentages(expr: str) -> str:
    return re.sub(r"(\d+(?:\.\d+)?)%", r"(\1/100)", expr)


def replace_inline_functions(expr: str, evaluator) -> str:
    supported = (
        "SUMIFS",
        "SUMIF",
        "VLOOKUP",
        "HLOOKUP",
        "IFERROR",
        "ISERROR",
        "ISERR",
        "EOMONTH",
        "WORKDAY",
        "INDIRECT",
        "ROUND",
        "ABS",
        "TRUNC",
        "TODAY",
        "DATE",
        "MONTH",
        "YEAR",
        "TEXT",
        "UPPER",
        "RIGHT",
        "LEFT",
        "COLUMN",
        "ROW",
        "VALUE",
        "CHAR",
        "MAX",
        "SUM",
        "IF",
        "AND",
        "OR",
    )
    index = 0
    result = ""
    while index < len(expr):
        replaced = False
        for name in supported:
            token = f"{name}("
            if expr[index:index + len(token)].upper() == token:
                end = find_closing_parenthesis(expr, index + len(name))
                if end is None:
                    raise UnsupportedFormula("inline_function_parentheses")
                result += repr(inline_literal(evaluator(expr[index:end + 1])))
                index = end + 1
                replaced = True
                break
        if not replaced:
            result += expr[index]
            index += 1
    return result


def find_closing_parenthesis(text: str, open_index: int) -> int | None:
    depth = 0
    in_string = False
    for index in range(open_index, len(text)):
        char = text[index]
        if char == '"':
            in_string = not in_string
        elif not in_string:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    return index
    return None


ALLOWED_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def eval_ast(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -to_number(eval_ast(node.operand))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return to_number(eval_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in ALLOWED_BINOPS:
        return ALLOWED_BINOPS[type(node.op)](to_number(eval_ast(node.left)), to_number(eval_ast(node.right)))
    raise UnsupportedFormula(f"ast:{type(node).__name__}")


def to_number(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, int | float):
        return float(value)
    text = str(value).strip()
    if text.count(",") == 1 and all(char.isdigit() or char in ",.-" for char in text):
        text = text.replace(".", "").replace(",", ".")
    return float(text)


def to_sum_number(value: Any) -> float:
    try:
        return to_number(value)
    except Exception:
        return 0.0


def trunc_number(value: float, digits: int = 0) -> float:
    factor = 10 ** digits
    return math.trunc(value * factor) / factor


def inline_literal(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return (as_datetime(value) - datetime(1899, 12, 30)).days
    return value


def compatible(left: Any, right: Any) -> bool:
    if left in (None, "") and right in (None, ""):
        return True
    if isinstance(left, (datetime, date)) or isinstance(right, (datetime, date)):
        try:
            return as_datetime(left).date() == as_datetime(right).date()
        except Exception:
            return False
    try:
        return abs(to_number(left) - to_number(right)) <= 0.011
    except Exception:
        return str(left or "").strip() == str(right or "").strip()


def is_named_range_token(value: str) -> bool:
    return re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value.strip()) is not None and not is_cell_reference(value.strip())


def normalize_range_ref(ws, range_ref: str) -> str:
    ref = range_ref.replace("$", "").strip()
    if ":" not in ref:
        return ref
    start, end = ref.split(":", 1)
    if re.fullmatch(r"[A-Z]{1,3}", start) and re.fullmatch(r"[A-Z]{1,3}", end):
        return f"{start}1:{end}{ws.max_row}"
    if re.fullmatch(r"[A-Z]{1,3}", start):
        start = f"{start}1"
    if re.fullmatch(r"[A-Z]{1,3}", end):
        end = f"{end}{ws.max_row}"
    return f"{start}:{end}"


def flatten(rows: list[list[Any]]) -> list[Any]:
    return [value for row in rows for value in row]


def lookup_equal(left: Any, right: Any) -> bool:
    return normalize_key(left) == normalize_key(right)


def normalize_key(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def criteria_matches(value: Any, criteria: Any) -> bool:
    if isinstance(criteria, str):
        crit = criteria.strip()
        for op in (">=", "<=", "<>", ">", "<", "="):
            if crit.startswith(op):
                if value in (None, "") and op != "<>":
                    return False
                return compare_values(value, parse_criteria_value(crit[len(op):]), op)
        if "*" in crit or "?" in crit:
            pattern = "^" + re.escape(crit).replace(r"\*", ".*").replace(r"\?", ".") + "$"
            return re.match(pattern, str(value or ""), re.IGNORECASE) is not None
    return compatible(value, criteria) or normalize_key(value) == normalize_key(criteria)


def parse_criteria_value(value: str) -> Any:
    text = value.strip().strip('"')
    try:
        return datetime.fromisoformat(text)
    except Exception:
        pass
    try:
        return to_number(text)
    except Exception:
        return text


def as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, (int, float)):
        # Excel serial date with 1899-12-30 base.
        return datetime(1899, 12, 30) + timedelta(days=float(value))
    raise UnsupportedFormula(f"date_value:{value!r}")


def eomonth(value: Any, months: int) -> datetime:
    base = as_datetime(value)
    month_index = base.month + months
    year = base.year + (month_index - 1) // 12
    month = (month_index - 1) % 12 + 1
    day = calendar.monthrange(year, month)[1]
    return datetime(year, month, day)


def workday(value: Any, days: int, holidays: list[Any] | None = None) -> datetime:
    current = as_datetime(value)
    holiday_dates = set()
    for holiday in holidays or []:
        try:
            holiday_dates.add(as_datetime(holiday).date())
        except Exception:
            continue
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    while remaining:
        current += timedelta(days=step)
        if current.weekday() < 5 and current.date() not in holiday_dates:
            remaining -= 1
    return current


def excel_text(value: Any, fmt: str) -> str:
    fmt = fmt.strip('"')
    if fmt.upper() in ("MMM/AAAA", "MMM/YYYY"):
        months = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
        dt = as_datetime(value)
        return f"{months[dt.month - 1]}/{dt.year}"
    if fmt.upper() in ("MMM/AA", "MMM/YY"):
        months = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
        dt = as_datetime(value)
        return f"{months[dt.month - 1]}/{dt.year % 100:02d}"
    if fmt == "0%":
        return f"{round(to_number(value) * 100):.0f}%"
    if fmt == "0.0%":
        return f"{to_number(value) * 100:.1f}%"
    if fmt == "0.00%":
        return f"{to_number(value) * 100:.2f}%"
    if fmt in ("0", "#,##0"):
        return f"{round(to_number(value)):.0f}"
    if fmt == "00":
        return f"{int(round(to_number(value))):02d}"
    if fmt in ("0.00", "#,##0.00"):
        return f"{to_number(value):.2f}"
    try:
        return str(as_datetime(value).date())
    except Exception:
        return str(value or "")
