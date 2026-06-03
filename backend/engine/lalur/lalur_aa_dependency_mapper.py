from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import time
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader
from engine.lalur.lalur_dependencies import detect_dependencies


@dataclass(frozen=True)
class VlookupSpec:
    cell: str
    formula: str
    lookup_expression: str
    lookup_source_cell: str | None
    table_expression: str
    return_column: int
    exact_match: bool


class LalurAaDependencyMapper:
    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        timeout_seconds: int = 60,
        pending_csv: str | Path | None = None,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self.pending_csv = Path(pending_csv) if pending_csv else None
        self._started = 0.0

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.exports_dir / f"lalur_aa_vlookup_dependency_map_{timestamp}.json"
        csv_path = self.exports_dir / f"lalur_aa_vlookup_dependency_map_{timestamp}.csv"
        rows: list[dict[str, Any]] = []
        timed_out = False
        timeout_stage: str | None = None

        formula_wb = load_workbook(self.base_file, data_only=False, read_only=True, keep_vba=True)
        value_wb = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lalur_formula = formula_wb["LALUR"]
            lalur_values = value_wb["LALUR"]
            aa_values = value_wb["AA"]
            defined_aa_range = self._defined_name_range(formula_wb, "AA") or "AA!$C:$W"
            try:
                specs = self._collect_aa_vlookups(defined_aa_range)
                self._refresh_specs_from_live_lalur(specs, lalur_formula)
                lalur_lookup_values = self._read_lalur_lookup_values(specs, lalur_values)
                aa_indexes = self._build_aa_indexes(aa_values, specs, defined_aa_range)
                for spec in specs:
                    self._check_timeout("inspeção dos VLOOKUP AA")
                    rows.append(self._inspect_spec(spec, lalur_lookup_values, aa_indexes, defined_aa_range))
            except TimeoutError as exc:
                timed_out = True
                timeout_stage = str(exc)
            summary = self._summary(rows, aa_values, defined_aa_range, timed_out, timeout_stage)
            report = {
                "mode": "dependency_mapping_only",
                "lalur_mode_preserved": "compare_only",
                "write_validated_released": False,
                "workbook_written": False,
                "formulas_replaced_by_values": 0,
                "source_file": str(self.base_file),
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "sheet": "LALUR",
                "dependency_sheet": "AA",
                "aa_read_from_live_workbook": True,
                "lalur_discovery_source": str(self._pending_csv_path()),
                "aa_defined_name_range": defined_aa_range,
                "aa_dimensions": {
                    "max_row": aa_values.max_row,
                    "max_column": aa_values.max_column,
                },
                "summary": summary,
                "records_file": str(csv_path),
                "records": rows[:500],
                "records_truncated": len(rows) > 500,
                "execution_time_seconds": round(time.monotonic() - self._started, 3),
                "timed_out": timed_out,
                "timeout_stage": timeout_stage,
            }
        finally:
            formula_wb.close()
            value_wb.close()

        self._write_csv(csv_path, rows)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        report["report_file"] = str(json_path)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _collect_aa_vlookups(self, defined_aa_range: str) -> list[VlookupSpec]:
        specs: list[VlookupSpec] = []
        with self._pending_csv_path().open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                self._check_timeout("leitura do CSV de pendências")
                formula = str(row.get("formula_original") or "")
                if "VLOOKUP" not in formula.upper():
                    continue
                for args in self._vlookup_args(formula):
                    if len(args) < 3:
                        continue
                    table = args[1].strip()
                    if not self._is_aa_table(table, defined_aa_range):
                        continue
                    lookup_expression = args[0].strip()
                    specs.append(
                        VlookupSpec(
                            cell=str(row.get("cell") or "").strip().upper(),
                            formula=formula,
                            lookup_expression=lookup_expression,
                            lookup_source_cell=self._source_cell(lookup_expression),
                            table_expression=table,
                            return_column=int(self._number(args[2])),
                            exact_match=self._is_exact_match(args[3] if len(args) > 3 else ""),
                        )
                    )
        return specs

    def _refresh_specs_from_live_lalur(self, specs: list[VlookupSpec], sheet: Any) -> None:
        cells = {spec.cell for spec in specs if spec.cell}
        live_formulas = self._read_lalur_cells(sheet, cells)
        for index, spec in enumerate(specs):
            formula = live_formulas.get(spec.cell)
            if not (isinstance(formula, str) and "VLOOKUP" in formula.upper()):
                continue
            args_list = [
                args for args in self._vlookup_args(formula)
                if len(args) >= 3 and self._is_aa_table(args[1].strip(), "AA!$C:$W")
            ]
            if not args_list:
                continue
            args = args_list[0]
            lookup_expression = args[0].strip()
            specs[index] = VlookupSpec(
                cell=spec.cell,
                formula=formula,
                lookup_expression=lookup_expression,
                lookup_source_cell=self._source_cell(lookup_expression),
                table_expression=args[1].strip(),
                return_column=int(self._number(args[2])),
                exact_match=self._is_exact_match(args[3] if len(args) > 3 else ""),
            )

    def _read_lalur_lookup_values(self, specs: list[VlookupSpec], sheet: Any) -> dict[str, Any]:
        cells = {spec.cell for spec in specs if spec.cell}
        cells.update(spec.lookup_source_cell for spec in specs if spec.lookup_source_cell)
        return self._read_lalur_cells(sheet, {cell for cell in cells if cell})

    def _read_lalur_cells(self, sheet: Any, cells: set[str]) -> dict[str, Any]:
        if not cells:
            return {}
        coordinates = [self._coordinate_parts(cell) for cell in cells]
        min_row = min(row for row, _ in coordinates)
        max_row = max(row for row, _ in coordinates)
        min_col = min(col for _, col in coordinates)
        max_col = max(col for _, col in coordinates)
        wanted = {cell.upper() for cell in cells}
        values: dict[str, Any] = {}
        for row_number, row in enumerate(sheet.iter_rows(min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col), start=min_row):
            self._check_timeout("leitura leve das células candidatas da LALUR")
            for offset, cell in enumerate(row):
                coordinate = f"{self._column_name(min_col + offset)}{row_number}"
                if coordinate.upper() in wanted:
                    values[coordinate.upper()] = getattr(cell, "value", None)
        return values

    def _build_aa_indexes(self, sheet: Any, specs: list[VlookupSpec], defined_aa_range: str) -> dict[str, dict[str, Any]]:
        ranges = {self._normalized_range(spec.table_expression, defined_aa_range) for spec in specs}
        indexes: dict[str, dict[str, Any]] = {}
        for range_text in sorted(ranges):
            self._check_timeout(f"index AA {range_text}")
            sheet_name, start_col, end_col = self._parse_range(range_text)
            if WorkbookLoader._normalize_sheet_name(sheet_name) != "aa":
                continue
            counts: Counter[str] = Counter()
            first_row: dict[str, int] = {}
            return_values: dict[int, dict[str, Any]] = defaultdict(dict)
            return_columns = sorted({
                spec.return_column
                for spec in specs
                if self._normalized_range(spec.table_expression, defined_aa_range) == range_text
            })
            max_needed_col = start_col + max(return_columns) - 1
            max_col = min(end_col, max_needed_col) if end_col else max_needed_col
            for row_number, row in enumerate(sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=start_col, max_col=max_col, values_only=True), start=1):
                self._check_timeout(f"index AA {range_text}")
                key = self._account_key(row[0] if row else None)
                if not key:
                    continue
                counts[key] += 1
                first_row.setdefault(key, row_number)
                for return_col in return_columns:
                    target_col = start_col + return_col - 1
                    if end_col and target_col > end_col:
                        continue
                    row_index = target_col - start_col
                    return_values[return_col].setdefault(key, row[row_index] if row_index < len(row) else None)
            indexes[range_text] = {
                "start_col": start_col,
                "end_col": end_col,
                "counts": counts,
                "first_row": first_row,
                "return_values": return_values,
            }
        return indexes

    def _inspect_spec(
        self,
        spec: VlookupSpec,
        lalur_values: dict[str, Any],
        aa_indexes: dict[str, dict[str, Any]],
        defined_aa_range: str,
    ) -> dict[str, Any]:
        range_text = self._normalized_range(spec.table_expression, defined_aa_range)
        if range_text not in aa_indexes:
            range_text = self._normalized_range(spec.table_expression, "AA!$C:$W")
        lookup_value = self._lookup_value(spec.lookup_expression, lalur_values)
        lookup_key = self._account_key(lookup_value)
        index = aa_indexes.get(range_text, {})
        counts: Counter[str] = index.get("counts", Counter())
        first_row = index.get("first_row", {}).get(lookup_key)
        return_value = index.get("return_values", {}).get(spec.return_column, {}).get(lookup_key)
        key_count = counts.get(lookup_key, 0)
        cached_value = lalur_values.get(spec.cell)
        iferror_zero = self._has_iferror_zero(spec.formula)
        zero_by_iferror = bool(iferror_zero and self._is_zero(cached_value) and key_count == 0)
        return_column_index = index.get("start_col", 3) + spec.return_column - 1
        cache_compatible = self._cache_compatible(cached_value, return_value, key_count, iferror_zero, spec.formula)
        return {
            "cell": spec.cell,
            "formula_original": spec.formula,
            "lookup_expression": spec.lookup_expression,
            "lookup_source_cell": spec.lookup_source_cell,
            "lookup_value": WorkbookLoader._clean_value(lookup_value),
            "lookup_key": lookup_key,
            "aa_range_used": range_text,
            "vlookup_return_index": spec.return_column,
            "aa_return_column": self._column_name(return_column_index),
            "exact_match": spec.exact_match,
            "key_exists_in_aa": key_count > 0,
            "duplicate_key_count_in_aa": key_count,
            "has_duplicate_key_in_aa": key_count > 1,
            "first_match_row_in_aa": first_row,
            "aa_return_value": WorkbookLoader._clean_value(return_value),
            "aa_return_empty": return_value in (None, ""),
            "excel_cached_value": WorkbookLoader._clean_value(cached_value),
            "iferror_zero_wrapper": iferror_zero,
            "iferror_masks_missing_key": zero_by_iferror,
            "cache_compatible_with_aa_value": cache_compatible,
            "dependencies_detected": detect_dependencies(spec.formula),
            "risk": self._risk(key_count, return_value, spec.exact_match, zero_by_iferror, cache_compatible),
            "recommendation": self._recommendation(key_count, return_value, spec.exact_match, zero_by_iferror, cache_compatible),
        }

    @staticmethod
    def _summary(rows: list[dict[str, Any]], aa_sheet: Any, defined_aa_range: str, timed_out: bool, timeout_stage: str | None) -> dict[str, Any]:
        missing = [row for row in rows if not row["key_exists_in_aa"]]
        duplicates = [row for row in rows if row["has_duplicate_key_in_aa"]]
        blank_return = [row for row in rows if row["key_exists_in_aa"] and row["aa_return_empty"]]
        zero_iferror = [row for row in rows if row["iferror_masks_missing_key"]]
        cache_mismatch = [row for row in rows if row["cache_compatible_with_aa_value"] is False]
        range_counts = Counter(row["aa_range_used"] for row in rows)
        return_columns = Counter(row["aa_return_column"] for row in rows)
        risk = "alto" if timed_out or missing or duplicates or blank_return or cache_mismatch else "baixo"
        recommendation = (
            "Não avançar para compare_only ainda: resolver/justificar ausências, duplicidades, retornos vazios ou incompatibilidades de cache."
            if risk == "alto"
            else "Estruturalmente candidato a compare_only no próximo passo, ainda sem liberar write_validated."
        )
        return {
            "total_lalur_vlookups_using_aa": len(rows),
            "aa_range_defined_name": defined_aa_range,
            "aa_source": "live_sheet_and_defined_name",
            "aa_max_row": aa_sheet.max_row,
            "aa_max_column": aa_sheet.max_column,
            "ranges_used": dict(sorted(range_counts.items())),
            "return_columns_used": dict(sorted(return_columns.items())),
            "exact_match_formulas": sum(1 for row in rows if row["exact_match"]),
            "non_exact_match_formulas": sum(1 for row in rows if not row["exact_match"]),
            "keys_found": sum(1 for row in rows if row["key_exists_in_aa"]),
            "keys_missing": len(missing),
            "duplicate_key_formulas": len(duplicates),
            "blank_return_column_formulas": len(blank_return),
            "iferror_masks_missing_key_formulas": len(zero_iferror),
            "cache_compatible_formulas": sum(1 for row in rows if row["cache_compatible_with_aa_value"] is True),
            "cache_mismatch_formulas": len(cache_mismatch),
            "example_cells": [row["cell"] for row in rows[:12]],
            "examples_missing_key": [row["cell"] for row in missing[:12]],
            "examples_duplicate_key": [row["cell"] for row in duplicates[:12]],
            "examples_blank_return": [row["cell"] for row in blank_return[:12]],
            "examples_iferror_masks_missing_key": [row["cell"] for row in zero_iferror[:12]],
            "examples_cache_mismatch": [row["cell"] for row in cache_mismatch[:12]],
            "timed_out": timed_out,
            "timeout_stage": timeout_stage,
            "risk": risk,
            "recommendation": recommendation,
        }

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "lookup_expression",
            "lookup_source_cell",
            "lookup_value",
            "lookup_key",
            "aa_range_used",
            "vlookup_return_index",
            "aa_return_column",
            "exact_match",
            "key_exists_in_aa",
            "duplicate_key_count_in_aa",
            "has_duplicate_key_in_aa",
            "first_match_row_in_aa",
            "aa_return_value",
            "aa_return_empty",
            "excel_cached_value",
            "iferror_zero_wrapper",
            "iferror_masks_missing_key",
            "cache_compatible_with_aa_value",
            "dependencies_detected",
            "risk",
            "recommendation",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                output = dict(row)
                output["dependencies_detected"] = ", ".join(output.get("dependencies_detected") or [])
                writer.writerow(output)

    @classmethod
    def _vlookup_args(cls, formula: str) -> list[list[str]]:
        text = str(formula or "")
        args: list[list[str]] = []
        index = 0
        while True:
            match = re.search(r"\bVLOOKUP\s*\(", text[index:], re.IGNORECASE)
            if not match:
                return args
            start = index + match.end()
            end = cls._matching_parenthesis(text, start - 1)
            if end is None:
                index = start
                continue
            args.append(cls._split_args(text[start:end]))
            index = end + 1

    @staticmethod
    def _matching_parenthesis(text: str, open_index: int) -> int | None:
        depth = 0
        quoted = False
        for index in range(open_index, len(text)):
            char = text[index]
            if char == '"':
                quoted = not quoted
            elif not quoted:
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0:
                        return index
        return None

    @staticmethod
    def _split_args(text: str) -> list[str]:
        parts: list[str] = []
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
                elif char == "," and depth == 0:
                    parts.append(text[start:index].strip())
                    start = index + 1
        parts.append(text[start:].strip())
        return parts

    @staticmethod
    def _defined_name_range(workbook: Any, name: str) -> str | None:
        defined = workbook.defined_names.get(name)
        if not defined:
            return None
        return str(getattr(defined, "attr_text", "") or "") or None

    @classmethod
    def _is_aa_table(cls, table: str, defined_aa_range: str) -> bool:
        normalized = cls._normalize_table(table)
        return normalized == "AA" or normalized.startswith("AA!") or normalized == cls._normalize_table(defined_aa_range)

    @classmethod
    def _normalized_range(cls, table: str, defined_aa_range: str | None) -> str:
        normalized = cls._normalize_table(table)
        if normalized == "AA":
            return cls._normalize_table(defined_aa_range or "AA!$C:$W")
        return normalized

    @staticmethod
    def _normalize_table(table: str | None) -> str:
        text = str(table or "").replace("$", "").replace("'", "").strip()
        return text.upper()

    @staticmethod
    def _parse_range(range_text: str) -> tuple[str, int, int | None]:
        if "!" not in range_text:
            return "AA", 3, 23
        sheet_name, address = range_text.split("!", 1)
        start, _, end = address.partition(":")
        start_letters = "".join(char for char in start if char.isalpha()) or "C"
        end_letters = "".join(char for char in end if char.isalpha()) or "W"
        return sheet_name, LalurAaDependencyMapper._column_index(start_letters), LalurAaDependencyMapper._column_index(end_letters)

    @staticmethod
    def _lookup_value(expression: str, sheet: Any) -> Any:
        text = str(expression or "").replace("$", "").strip()
        if "!" in text:
            _, text = text.split("!", 1)
        if re.fullmatch(r"[A-Z]{1,3}\d+", text.upper()):
            return sheet.get(text.upper())
        if text.startswith('"') and text.endswith('"'):
            return text[1:-1]
        try:
            return int(text)
        except ValueError:
            return text

    @staticmethod
    def _source_cell(expression: str) -> str | None:
        text = str(expression or "").replace("$", "").strip()
        if "!" in text:
            _, text = text.split("!", 1)
        return text.upper() if re.fullmatch(r"[A-Z]{1,3}\d+", text.upper()) else None

    @staticmethod
    def _is_exact_match(arg: str) -> bool:
        text = str(arg or "").strip().upper()
        return text in {"0", "FALSE", "FALSO"}

    @staticmethod
    def _number(value: str) -> float:
        try:
            return float(str(value).replace(",", "."))
        except ValueError:
            return 0.0

    @staticmethod
    def _account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    @staticmethod
    def _has_iferror_zero(formula: str) -> bool:
        return bool(re.search(r"IFERROR\s*\(.+,\s*0\s*\)", str(formula or ""), re.IGNORECASE))

    @staticmethod
    def _is_zero(value: Any) -> bool:
        try:
            return abs(float(value)) <= 0.000001
        except (TypeError, ValueError):
            return str(value).strip() in {"0", "0.0", ""}

    @staticmethod
    def _cache_compatible(cached_value: Any, return_value: Any, key_count: int, iferror_zero: bool, formula: str) -> bool | None:
        if key_count == 0:
            return bool(iferror_zero and LalurAaDependencyMapper._is_zero(cached_value))
        if return_value in (None, ""):
            return None
        expected = LalurAaDependencyMapper._simple_expected_value(formula, return_value)
        if expected is None:
            return None
        return LalurAaDependencyMapper._values_equal(cached_value, expected)

    @staticmethod
    def _simple_expected_value(formula: str, return_value: Any) -> Any:
        if len(LalurAaDependencyMapper._vlookup_args(formula)) != 1:
            return None
        compact = str(formula or "").replace(" ", "").upper()
        if compact.startswith(("=IFERROR(VLOOKUP", "=-IFERROR(VLOOKUP")):
            return -return_value if compact.startswith("=-") else return_value
        if compact.startswith("=-IF("):
            try:
                return -float(return_value)
            except (TypeError, ValueError):
                return None
        if compact.startswith("=VLOOKUP("):
            return return_value
        return None

    @staticmethod
    def _values_equal(left: Any, right: Any) -> bool:
        if left in (None, "") and right in (None, ""):
            return True
        try:
            return abs(float(left) - float(right)) <= 0.01
        except (TypeError, ValueError):
            return str(left or "").strip() == str(right or "").strip()

    @staticmethod
    def _risk(key_count: int, return_value: Any, exact_match: bool, zero_by_iferror: bool, cache_compatible: bool | None) -> str:
        if not exact_match or key_count == 0 or key_count > 1 or return_value in (None, "") or zero_by_iferror or cache_compatible is False:
            return "alto"
        return "medio"

    @staticmethod
    def _recommendation(key_count: int, return_value: Any, exact_match: bool, zero_by_iferror: bool, cache_compatible: bool | None) -> str:
        if not exact_match:
            return "Não promover: VLOOKUP sem busca exata."
        if key_count == 0:
            return "Manter pendente: chave não encontrada na AA viva."
        if key_count > 1:
            return "Validar duplicidade na AA antes de calcular automaticamente."
        if return_value in (None, ""):
            return "Validar coluna de retorno vazia antes de promover."
        if zero_by_iferror:
            return "Confirmar se zero por IFERROR é esperado."
        if cache_compatible is False:
            return "Não promover: valor da AA diverge do cache atual da LALUR."
        return "Candidato a compare_only depois de validar a fonte AA."

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no mapeamento AA durante {stage}.")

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
            index, remainder = divmod(index - 1, 26)
            name = chr(65 + remainder) + name
        return name

    @staticmethod
    def _coordinate_parts(coordinate: str) -> tuple[int, int]:
        match = re.fullmatch(r"([A-Z]{1,3})(\d+)", str(coordinate or "").upper())
        if not match:
            raise ValueError(f"Célula inválida: {coordinate}")
        return int(match.group(2)), LalurAaDependencyMapper._column_index(match.group(1))

    def _pending_csv_path(self) -> Path:
        if self.pending_csv:
            return self.pending_csv
        candidates = sorted(
            self.exports_dir.glob("lalur_compare_only_pending_formulas_*.csv"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError("Nenhum lalur_compare_only_pending_formulas_*.csv encontrado para descoberta leve.")
        return candidates[0]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Mapeia VLOOKUPs da LALUR que usam AA sem promover cálculo.")
    parser.add_argument("base_file")
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--pending-csv")
    args = parser.parse_args()
    result = LalurAaDependencyMapper(args.base_file, args.exports_dir, args.timeout, args.pending_csv).run()
    print(json.dumps({
        "report_file": result["report_file"],
        "records_file": result["records_file"],
        "summary": result["summary"],
        "execution_time_seconds": result["execution_time_seconds"],
        "timed_out": result["timed_out"],
    }, ensure_ascii=False, indent=2))
