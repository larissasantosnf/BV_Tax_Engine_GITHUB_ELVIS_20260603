from __future__ import annotations

from collections import Counter
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import shutil
import time
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader


class CheckPddCompareOnlyRunner:
    SHEET_NAME = "Check PDD"
    STATUS_COMPLETE = "CHECK_PDD_INTERNAL_COMPARE_ONLY_VALIDATED"
    STATUS_PENDING = "CHECK_PDD_INTERNAL_COMPARE_ONLY_WITH_DIVERGENCES"

    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        diagnostic_csv: str | Path | None = None,
        timeout_seconds: int = 60,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.diagnostic_csv = Path(diagnostic_csv) if diagnostic_csv else None
        self.timeout_seconds = timeout_seconds
        self._started = 0.0
        self.formulas: dict[str, str] = {}
        self.cached_values: dict[str, Any] = {}
        self.internal_cells: set[str] = set()
        self.external_cells: set[str] = set()
        self.diagnostic_by_cell: dict[str, dict[str, Any]] = {}
        self._calculated_cache: dict[str, Any] = {}
        self._boundary_external_cells: Counter[str] = Counter()
        self._needed_max_row = 1
        self._needed_max_col = 1

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = self.exports_dir / f"check_pdd_compare_only_report_{timestamp}.json"
        divergence_path = self.exports_dir / f"check_pdd_compare_only_divergences_{timestamp}.csv"
        pending_path = self.exports_dir / f"check_pdd_compare_only_pending_{timestamp}.csv"
        preserved_workbook = self.exports_dir / f"check_pdd_compare_only_preserved_{timestamp}{self.base_file.suffix}"

        self._load_diagnostic()
        self._load_sheet()
        records = self._compare_internal_formulas()
        divergences = [record for record in records if record["compare_status"] == "divergent"]
        validated = [record for record in records if record["compare_status"] == "validated"]
        not_calculated = [record for record in records if record["compare_status"] == "not_calculated"]

        shutil.copy2(self.base_file, preserved_workbook)
        export_validation = self._validate_preserved_workbook(preserved_workbook)
        pending_records = self._pending_records()
        status = (
            self.STATUS_COMPLETE
            if len(validated) == len(self.internal_cells)
            and not divergences
            and not not_calculated
            and export_validation["formulas_replaced_by_values"] == 0
            else self.STATUS_PENDING
        )

        self._write_csv(divergence_path, divergences)
        self._write_csv(pending_path, pending_records)
        report = {
            "mode": "compare_only",
            "sheet": self.SHEET_NAME,
            "sheet_classification": "AUTO_FORMULA_SHEET",
            "status": status,
            "source_file": str(self.base_file),
            "diagnostic_csv": str(self._diagnostic_path()),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "report_file": str(report_path),
            "exported_file": str(preserved_workbook),
            "divergence_table_file": str(divergence_path) if divergences else None,
            "pending_table_file": str(pending_path),
            "total_formulas": len(self.formulas),
            "internal_formulas": len(self.internal_cells),
            "external_formulas": len(self.external_cells),
            "calculable_formulas": len(self.internal_cells),
            "calculated_formulas": len(records) - len(not_calculated),
            "excel_compared_formulas": len(records) - len(not_calculated),
            "validated_formulas": len(validated),
            "divergent_formulas": len(divergences),
            "not_calculated_formulas": len(not_calculated),
            "pending_formulas": len(pending_records),
            "formulas_replaced_by_values": export_validation["formulas_replaced_by_values"],
            "write_validated_released": False,
            "workbook_written": False,
            "deep_scan_global": False,
            "manual_intervention_expected": False,
            "manual_input_risk": "low",
            "formula_recalculation_risk": "high",
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
            "families_validated": self._families(validated),
            "families_divergent": self._families(divergences),
            "families_pending": self._families(pending_records),
            "boundary_external_formula_cells_used_as_cache": [
                {"cell": cell, "referenced_by_internal_formula_count": count}
                for cell, count in self._boundary_external_cells.most_common(200)
            ],
            "next_pending_recommendations": [
                "Manter as 105 formulas com dependencia externa pendentes.",
                "Mapear formulas que leem LALUR, 01, 02 e CT antes de promover novo bloco.",
                "Validar VLOOKUP externo em blocos pequenos com chaves/ranges explicitos.",
                "Preservar formulas e manter write_validated bloqueado.",
            ],
            "export_validation": export_validation,
            "divergences": divergences[:200],
            "not_calculated": not_calculated[:200],
        }
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _load_diagnostic(self) -> None:
        path = self._diagnostic_path()
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if not cell:
                    continue
                is_internal = str(row.get("is_internal_formula") or "").strip().lower() == "true"
                self.diagnostic_by_cell[cell] = row
                self._mark_needed_address(cell)
                if is_internal:
                    self.internal_cells.add(cell)
                    for ref in self._json_list(row.get("direct_internal_refs")):
                        self._mark_needed_reference(str(ref))
                else:
                    self.external_cells.add(cell)

    def _diagnostic_path(self) -> Path:
        if self.diagnostic_csv:
            return self.diagnostic_csv
        candidates = sorted(
            self.exports_dir.glob("check_pdd_formula_map_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError("Nenhum check_pdd_formula_map_*.csv encontrado.")
        return candidates[0]

    def _load_sheet(self) -> None:
        workbook = load_workbook(self.base_file, data_only=False, read_only=True, keep_vba=True)
        values_workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, self.SHEET_NAME)
            value_sheet_name = WorkbookLoader.find_sheet_name(values_workbook.sheetnames, self.SHEET_NAME)
            if not sheet_name or not value_sheet_name:
                raise ValueError("Sheet Check PDD nao encontrada.")
            sheet = workbook[sheet_name]
            values_sheet = values_workbook[value_sheet_name]
            max_row = min(sheet.max_row, self._needed_max_row)
            max_column = min(sheet.max_column, self._needed_max_col)
            for row in range(1, max_row + 1):
                self._check_timeout(f"leitura Check PDD linha {row}")
                for column in range(1, max_column + 1):
                    address = f"{self._column_name(column)}{row}"
                    value = sheet[address].value
                    cached = values_sheet[address].value
                    self.cached_values[address] = cached
                    if isinstance(value, str) and value.startswith("="):
                        self.formulas[address] = value
        finally:
            workbook.close()
            values_workbook.close()

    def _compare_internal_formulas(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for cell in sorted(self.internal_cells, key=self._address_key):
            self._check_timeout(f"comparacao {cell}")
            formula = self.formulas.get(cell, "")
            diagnostic = self.diagnostic_by_cell.get(cell, {})
            try:
                calculated = self._eval_formula(cell, formula)
                cached = self.cached_values.get(cell)
                if self._values_match(calculated, cached):
                    status = "validated"
                    difference = 0
                    recommendation = "Validada em compare_only."
                else:
                    status = "divergent"
                    difference = self._difference(calculated, cached)
                    recommendation = "Manter divergente ate inspecao pontual do padrao/cache."
            except Exception as exc:
                calculated = None
                cached = self.cached_values.get(cell)
                status = "not_calculated"
                difference = None
                recommendation = f"Formula interna nao calculada: {type(exc).__name__}: {exc}"
            records.append({
                "cell": cell,
                "formula_original": formula,
                "formula_family": diagnostic.get("formula_family") or self._family_from_formula(formula),
                "formula_pattern": diagnostic.get("formula_pattern") or self._pattern(formula),
                "python_value": WorkbookLoader._clean_value(calculated),
                "excel_cached_value": WorkbookLoader._clean_value(cached),
                "difference": difference,
                "compare_status": status,
                "risk": diagnostic.get("risk") or "low",
                "recommendation": recommendation,
            })
        return records

    def _eval_formula(self, cell: str, formula: str) -> Any:
        return self._eval(self._strip_equals(formula), stack={cell})

    def _eval(self, expression: str, stack: set[str]) -> Any:
        text = self._strip_outer_parentheses(str(expression or "").strip())
        if text == "":
            return 0
        if text.startswith("+") and len(text) > 1:
            return self._eval(text[1:], stack)
        operator = self._split_top_level(text, ["+", "-"])
        if operator:
            left, op, right = operator
            if left == "" and op == "-":
                return -self._number(self._eval(right, stack))
            return self._number(self._eval(left, stack)) + self._number(self._eval(right, stack)) if op == "+" else self._number(self._eval(left, stack)) - self._number(self._eval(right, stack))
        operator = self._split_top_level(text, ["*", "/"])
        if operator:
            left, op, right = operator
            if op == "*":
                return self._number(self._eval(left, stack)) * self._number(self._eval(right, stack))
            denominator = self._number(self._eval(right, stack))
            return "#DIV/0!" if denominator == 0 else self._number(self._eval(left, stack)) / denominator
        if text.startswith("-"):
            return -self._number(self._eval(text[1:], stack))
        function_match = re.match(r"^([A-Z][A-Z0-9\.]*)\((.*)\)$", text, re.IGNORECASE)
        if function_match:
            return self._eval_function(function_match.group(1).upper(), function_match.group(2), stack)
        if text.endswith("%") and self._is_number_literal(text[:-1]):
            return self._number(text[:-1]) / 100
        if self._is_string_literal(text):
            return text[1:-1].replace('""', '"')
        if self._is_number_literal(text):
            return self._number(text)
        if ":" in text and self._is_range_reference(text):
            return self._range_values(text, stack)
        if self._is_cell_reference(text):
            return self._reference_value(text, stack)
        raise ValueError(f"Formula interna nao suportada: {text}")

    def _eval_function(self, name: str, args_text: str, stack: set[str]) -> Any:
        args = self._split_args(args_text)
        if name == "SUM":
            return sum(self._flatten_numbers(self._eval(arg, stack)) for arg in args)
        if name == "UPPER":
            value = self._eval(args[0], stack) if args else ""
            return str(value or "").upper()
        raise ValueError(f"Funcao interna nao suportada: {name}")

    def _reference_value(self, reference: str, stack: set[str]) -> Any:
        address = self._normalize_address(reference)
        if address in self.internal_cells:
            if address in self._calculated_cache:
                return self._calculated_cache[address]
            if address in stack:
                return self.cached_values.get(address)
            stack.add(address)
            value = self._eval(self._strip_equals(self.formulas.get(address, "")), stack)
            stack.remove(address)
            self._calculated_cache[address] = value
            return value
        if address in self.external_cells:
            self._boundary_external_cells[address] += 1
        return self.cached_values.get(address)

    def _range_values(self, reference: str, stack: set[str]) -> list[Any]:
        start, end = [self._normalize_address(part) for part in reference.split(":", 1)]
        start_row, start_col = self._split_address(start)
        end_row, end_col = self._split_address(end)
        values: list[Any] = []
        for row in range(start_row, end_row + 1):
            for column in range(start_col, end_col + 1):
                values.append(self._reference_value(f"{self._column_name(column)}{row}", stack))
        return values

    def _pending_records(self) -> list[dict[str, Any]]:
        rows = []
        for cell in sorted(self.external_cells, key=self._address_key):
            diagnostic = self.diagnostic_by_cell.get(cell, {})
            rows.append({
                "cell": cell,
                "formula_original": self.formulas.get(cell, diagnostic.get("formula_original")),
                "formula_family": diagnostic.get("formula_family"),
                "formula_pattern": diagnostic.get("formula_pattern"),
                "external_sheets": diagnostic.get("external_sheets"),
                "risk": diagnostic.get("risk") or "high",
                "compare_status": "pending_external_dependency",
                "recommendation": "Manter pendente: dependencia externa fora do escopo interno inicial.",
            })
        return rows

    def _mark_needed_reference(self, reference: str) -> None:
        for part in str(reference or "").replace("$", "").split(":"):
            if self._is_cell_reference(part):
                self._mark_needed_address(part)

    def _mark_needed_address(self, address: str) -> None:
        if not self._is_cell_reference(address):
            return
        row, column = self._split_address(address)
        self._needed_max_row = max(self._needed_max_row, row)
        self._needed_max_col = max(self._needed_max_col, column)

    @staticmethod
    def _json_list(value: Any) -> list[Any]:
        if isinstance(value, list):
            return value
        try:
            loaded = json.loads(str(value or "[]"))
            return loaded if isinstance(loaded, list) else []
        except json.JSONDecodeError:
            return []

    def _validate_preserved_workbook(self, workbook_path: Path) -> dict[str, Any]:
        workbook = load_workbook(workbook_path, data_only=False, read_only=True, keep_vba=workbook_path.suffix.lower() == ".xlsm")
        try:
            sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, self.SHEET_NAME)
            if not sheet_name:
                raise ValueError("Sheet Check PDD nao encontrada no export preservado.")
            sheet = workbook[sheet_name]
            replaced = []
            checked = 0
            for cell, formula in self.formulas.items():
                checked += 1
                if sheet[cell].value != formula:
                    replaced.append({"cell": cell, "expected_formula": formula, "exported_value": sheet[cell].value})
                    if len(replaced) >= 50:
                        break
        finally:
            workbook.close()
        return {
            "formulas_checked": checked,
            "formulas_replaced_by_values": len(replaced),
            "replacement_samples": replaced,
            "write_validated_released": False,
        }

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        fields = sorted({key for row in rows for key in row.keys()})
        preferred = [
            "cell",
            "formula_original",
            "formula_family",
            "formula_pattern",
            "python_value",
            "excel_cached_value",
            "difference",
            "compare_status",
            "external_sheets",
            "risk",
            "recommendation",
        ]
        fields = [field for field in preferred if field in fields] + [field for field in fields if field not in preferred]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    @staticmethod
    def _families(rows: list[dict[str, Any]]) -> dict[str, int]:
        return dict(sorted(Counter(str(row.get("formula_family") or "sem_familia") for row in rows).items()))

    @staticmethod
    def _family_from_formula(formula: str) -> str:
        if re.match(r"^=\s*SUM\(", formula, re.IGNORECASE):
            return "sum"
        if re.match(r"^=\s*UPPER\(", formula, re.IGNORECASE):
            return "upper"
        return "aritmetica_ou_referencia"

    @staticmethod
    def _pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?%?", "NUM", text)
        return text

    @staticmethod
    def _flatten_numbers(value: Any) -> float:
        if isinstance(value, list):
            return sum(CheckPddCompareOnlyRunner._flatten_numbers(item) for item in value)
        return CheckPddCompareOnlyRunner._number(value)

    @staticmethod
    def _number(value: Any) -> float:
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if value in (None, ""):
            return 0.0
        if isinstance(value, str):
            text = value.strip()
            if text.endswith("%") and CheckPddCompareOnlyRunner._is_number_literal(text[:-1]):
                return CheckPddCompareOnlyRunner._number(text[:-1]) / 100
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
    def _values_match(left: Any, right: Any) -> bool:
        if isinstance(left, str) or isinstance(right, str):
            return str(left or "") == str(right or "")
        return abs(CheckPddCompareOnlyRunner._number(left) - CheckPddCompareOnlyRunner._number(right)) <= 0.01

    @staticmethod
    def _difference(left: Any, right: Any) -> Any:
        if isinstance(left, str) or isinstance(right, str):
            return None
        return CheckPddCompareOnlyRunner._number(left) - CheckPddCompareOnlyRunner._number(right)

    @staticmethod
    def _strip_equals(formula: str) -> str:
        text = str(formula or "").strip()
        return text[1:] if text.startswith("=") else text

    @staticmethod
    def _split_args(text: str) -> list[str]:
        return [item.strip() for item in CheckPddCompareOnlyRunner._split_top_level_tokens(text, ",")]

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
    def _normalize_address(address: str) -> str:
        return str(address or "").replace("$", "").strip().upper()

    @staticmethod
    def _split_address(address: str) -> tuple[int, int]:
        clean = CheckPddCompareOnlyRunner._normalize_address(address)
        letters = "".join(char for char in clean if char.isalpha())
        digits = "".join(char for char in clean if char.isdigit())
        return int(digits), CheckPddCompareOnlyRunner._column_index(letters)

    @staticmethod
    def _address_key(address: str) -> tuple[int, int]:
        row, column = CheckPddCompareOnlyRunner._split_address(address)
        return row, column

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name

    @staticmethod
    def _is_cell_reference(text: str) -> bool:
        return re.fullmatch(r"\$?[A-Z]{1,3}\$?\d+", str(text or "").strip(), re.IGNORECASE) is not None

    @staticmethod
    def _is_range_reference(text: str) -> bool:
        return re.fullmatch(r"\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+", str(text or "").strip(), re.IGNORECASE) is not None

    @staticmethod
    def _is_number_literal(text: str) -> bool:
        return re.fullmatch(r"\d+(?:[\.,]\d+)?", str(text or "").strip()) is not None

    @staticmethod
    def _is_string_literal(text: str) -> bool:
        return len(text) >= 2 and text.startswith('"') and text.endswith('"')

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no compare_only Check PDD durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Compare-only das formulas internas da Check PDD.")
    parser.add_argument("base_file")
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--diagnostic-csv")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    result = CheckPddCompareOnlyRunner(
        args.base_file,
        args.exports_dir,
        diagnostic_csv=args.diagnostic_csv,
        timeout_seconds=args.timeout,
    ).run()
    print(json.dumps({
        "report_file": result["report_file"],
        "status": result["status"],
        "total_formulas": result["total_formulas"],
        "internal_formulas": result["internal_formulas"],
        "external_formulas": result["external_formulas"],
        "calculated_formulas": result["calculated_formulas"],
        "excel_compared_formulas": result["excel_compared_formulas"],
        "validated_formulas": result["validated_formulas"],
        "divergent_formulas": result["divergent_formulas"],
        "pending_formulas": result["pending_formulas"],
        "formulas_replaced_by_values": result["formulas_replaced_by_values"],
        "write_validated_released": result["write_validated_released"],
        "execution_time_seconds": result["execution_time_seconds"],
        "families_validated": result["families_validated"],
    }, ensure_ascii=False, indent=2))
