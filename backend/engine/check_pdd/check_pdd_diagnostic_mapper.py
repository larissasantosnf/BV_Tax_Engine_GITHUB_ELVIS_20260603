from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import time
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from core.workbook_loader import WorkbookLoader


class CheckPddDiagnosticMapper:
    SHEET_NAME = "Check PDD"
    SHEET_CLASSIFICATION = "AUTO_FORMULA_SHEET"
    LALUR_SCAN_MAX_COLUMN = 80

    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        timeout_seconds: int = 60,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self._started = 0.0

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.exports_dir / f"check_pdd_diagnostic_map_{timestamp}.json"
        csv_path = self.exports_dir / f"check_pdd_formula_map_{timestamp}.csv"
        markdown_path = self.exports_dir / f"check_pdd_diagnostic_summary_{timestamp}.md"

        workbook = load_workbook(self.base_file, data_only=False, read_only=False, keep_vba=True)
        values_workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, self.SHEET_NAME)
            if not sheet_name:
                raise ValueError("Sheet Check PDD nao encontrada.")
            value_sheet_name = WorkbookLoader.find_sheet_name(values_workbook.sheetnames, self.SHEET_NAME)
            sheet = workbook[sheet_name]
            values_sheet = values_workbook[value_sheet_name] if value_sheet_name else None
            named_ranges = self._named_ranges(workbook)
            formula_records, row_profiles, populated_count = self._inspect_sheet(sheet, values_sheet)
            lalur_usage = self._lalur_usage(workbook)
            structure = self._structure(sheet, row_profiles, formula_records, populated_count, named_ranges, lalur_usage)
            summary = self._summary(structure, formula_records, lalur_usage)
        finally:
            workbook.close()
            values_workbook.close()

        report = {
            "mode": "check_pdd_diagnostic_only",
            "sheet": self.SHEET_NAME,
            "sheet_classification": self.SHEET_CLASSIFICATION,
            "manual_intervention_expected": False,
            "manual_input_risk": "low",
            "formula_recalculation_risk": summary["risk"]["formula_recalculation_risk"],
            "source_file": str(self.base_file),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "workbook_written": False,
            "formulas_replaced_by_values": 0,
            "write_validated_released": False,
            "deep_scan_global": False,
            "downstream_scan_scope": "LALUR only; no global workbook formula scan.",
            "timeout_seconds": self.timeout_seconds,
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
            "summary": summary,
            "structure": structure,
            "formula_records_file": str(csv_path),
            "markdown_summary_file": str(markdown_path),
            "formula_records": formula_records,
        }
        self._write_csv(csv_path, formula_records)
        self._write_markdown(markdown_path, report)
        report["report_file"] = str(json_path)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _inspect_sheet(self, sheet: Any, values_sheet: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        formula_records: list[dict[str, Any]] = []
        row_profiles: list[dict[str, Any]] = []
        populated_count = 0
        internal_reference_counter: Counter[str] = Counter()

        for row_index in range(1, sheet.max_row + 1):
            self._check_timeout(f"leitura Check PDD linha {row_index}")
            non_empty = 0
            formulas = 0
            text_values: list[str] = []
            numeric_values = 0
            first_col = None
            last_col = None
            for col_index in range(1, sheet.max_column + 1):
                cell = sheet.cell(row=row_index, column=col_index)
                value = cell.value
                if value not in (None, ""):
                    populated_count += 1
                    non_empty += 1
                    first_col = col_index if first_col is None else min(first_col, col_index)
                    last_col = col_index if last_col is None else max(last_col, col_index)
                    if isinstance(value, str) and value.startswith("="):
                        formulas += 1
                        formula_records.append(self._formula_record(cell, values_sheet))
                        for ref in self._internal_refs(value):
                            internal_reference_counter[ref] += 1
                    elif isinstance(value, str):
                        text_values.append(value.strip())
                    elif isinstance(value, (int, float)):
                        numeric_values += 1
            if non_empty:
                row_profiles.append({
                    "row": row_index,
                    "non_empty": non_empty,
                    "formulas": formulas,
                    "text_count": len(text_values),
                    "numeric_count": numeric_values,
                    "first_col": first_col,
                    "last_col": last_col,
                    "first_col_letter": get_column_letter(first_col) if first_col else None,
                    "last_col_letter": get_column_letter(last_col) if last_col else None,
                    "title_candidates": text_values[:5],
                })

        for record in formula_records:
            record["internal_reference_count"] = sum(internal_reference_counter.get(ref, 0) for ref in record["direct_internal_refs"])
        return formula_records, row_profiles, populated_count

    def _formula_record(self, cell: Any, values_sheet: Any) -> dict[str, Any]:
        formula = str(cell.value or "")
        cache_value = values_sheet[cell.coordinate].value if values_sheet is not None else None
        functions = sorted(set(re.findall(r"\b([A-Z][A-Z0-9\.]*)\s*\(", formula.upper())))
        external_sheets = self._external_sheets(formula)
        direct_internal_refs = self._internal_refs(formula)
        family = self._formula_family(formula, functions, external_sheets)
        risk = self._formula_risk(functions, external_sheets, family)
        return {
            "cell": cell.coordinate,
            "formula_original": formula,
            "excel_cached_value": WorkbookLoader._clean_value(cache_value),
            "functions": functions,
            "formula_family": family,
            "formula_pattern": self._formula_pattern(formula),
            "is_internal_formula": not external_sheets,
            "external_sheets": external_sheets,
            "has_vlookup": "VLOOKUP" in functions,
            "has_if": "IF" in functions,
            "has_iferror": "IFERROR" in functions,
            "has_round": "ROUND" in functions or "ROUNDUP" in functions,
            "is_ok_nok_reconciliation": self._is_ok_nok_formula(formula),
            "has_period_reference": self._has_period_reference(formula),
            "direct_internal_refs": direct_internal_refs[:30],
            "risk": risk,
            "recommendation": self._formula_recommendation(family, risk, external_sheets),
        }

    def _structure(
        self,
        sheet: Any,
        row_profiles: list[dict[str, Any]],
        formula_records: list[dict[str, Any]],
        populated_count: int,
        named_ranges: list[dict[str, Any]],
        lalur_usage: dict[str, Any],
    ) -> dict[str, Any]:
        blocks = self._row_blocks(row_profiles)
        title_rows = [
            row for row in row_profiles
            if row["text_count"] > 0 and row["formulas"] == 0 and row["non_empty"] <= 8
        ][:80]
        parameter_candidates = self._parameter_candidates(sheet, formula_records)
        calculation_blocks = [block for block in blocks if block["formula_count"] > 0]
        reconciliation_records = [record for record in formula_records if record["is_ok_nok_reconciliation"]]
        return {
            "dimensions": {
                "max_row": sheet.max_row,
                "max_column": sheet.max_column,
                "max_column_letter": get_column_letter(sheet.max_column),
                "approx_filled_cells": populated_count,
                "formula_count": len(formula_records),
                "merge_count": len(list(sheet.merged_cells.ranges)),
                "merges": [str(item) for item in list(sheet.merged_cells.ranges)[:200]],
                "named_ranges_related": named_ranges,
            },
            "blocks": {
                "row_blocks": blocks,
                "titles_or_section_rows": title_rows,
                "table_like_blocks": blocks,
                "input_or_parameter_candidates": parameter_candidates,
                "calculation_blocks": calculation_blocks,
                "reconciliation_areas": self._reconciliation_areas(reconciliation_records),
                "areas_used_by_lalur": lalur_usage["ranges_used"],
            },
        }

    def _row_blocks(self, row_profiles: list[dict[str, Any]]) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
        current: list[dict[str, Any]] = []
        previous_row = None
        for profile in row_profiles:
            if previous_row is None or profile["row"] <= previous_row + 1:
                current.append(profile)
            else:
                blocks.append(self._block_payload(current))
                current = [profile]
            previous_row = profile["row"]
        if current:
            blocks.append(self._block_payload(current))
        return blocks

    @staticmethod
    def _block_payload(rows: list[dict[str, Any]]) -> dict[str, Any]:
        first_col = min(row["first_col"] for row in rows if row["first_col"])
        last_col = max(row["last_col"] for row in rows if row["last_col"])
        labels = []
        for row in rows:
            labels.extend(row["title_candidates"])
            if len(labels) >= 6:
                break
        return {
            "start_row": rows[0]["row"],
            "end_row": rows[-1]["row"],
            "row_count": rows[-1]["row"] - rows[0]["row"] + 1,
            "first_col": get_column_letter(first_col),
            "last_col": get_column_letter(last_col),
            "non_empty_cells": sum(row["non_empty"] for row in rows),
            "formula_count": sum(row["formulas"] for row in rows),
            "label_candidates": labels[:6],
        }

    def _parameter_candidates(self, sheet: Any, formula_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        referenced = Counter(ref for record in formula_records for ref in record["direct_internal_refs"])
        candidates: list[dict[str, Any]] = []
        for address, count in referenced.most_common():
            if ":" in address:
                continue
            cell = sheet[address]
            value = cell.value
            if value in (None, "") or (isinstance(value, str) and value.startswith("=")):
                continue
            candidates.append({
                "cell": address,
                "value": WorkbookLoader._clean_value(value),
                "referenced_by_formula_count": count,
                "risk": "low",
                "note": "Celula sem formula referenciada por formulas da Check PDD; candidata a parametro/base estatica.",
            })
            if len(candidates) >= 100:
                break
        return candidates

    @staticmethod
    def _reconciliation_areas(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        by_column: dict[str, list[str]] = defaultdict(list)
        for record in records:
            column = "".join(char for char in record["cell"] if char.isalpha())
            by_column[column].append(record["cell"])
        return [
            {
                "column": column,
                "cell_count": len(cells),
                "cells": cells[:80],
                "type": "OK_NOK_RECONCILIATION",
            }
            for column, cells in sorted(by_column.items())
        ]

    def _summary(
        self,
        structure: dict[str, Any],
        formula_records: list[dict[str, Any]],
        lalur_usage: dict[str, Any],
    ) -> dict[str, Any]:
        families = Counter(record["formula_family"] for record in formula_records)
        functions = Counter(function for record in formula_records for function in record["functions"])
        external_sheets = Counter(sheet for record in formula_records for sheet in record["external_sheets"])
        risk = Counter(record["risk"] for record in formula_records)
        recalculation_risk = "high" if external_sheets else ("medium" if formula_records else "low")
        formula_count = len(formula_records)
        return {
            "sheet_classification": self.SHEET_CLASSIFICATION,
            "manual_intervention_expected": False,
            "manual_input_risk": "low",
            "formula_recalculation_risk": recalculation_risk,
            "dimensions": structure["dimensions"],
            "total_formulas": formula_count,
            "formula_families": dict(sorted(families.items())),
            "functions_used": dict(sorted(functions.items())),
            "internal_formula_count": sum(1 for record in formula_records if record["is_internal_formula"]),
            "external_dependency_formula_count": sum(1 for record in formula_records if record["external_sheets"]),
            "vlookup_formula_count": sum(1 for record in formula_records if record["has_vlookup"]),
            "if_or_iferror_formula_count": sum(1 for record in formula_records if record["has_if"] or record["has_iferror"]),
            "round_formula_count": sum(1 for record in formula_records if record["has_round"]),
            "ok_nok_reconciliation_formula_count": sum(1 for record in formula_records if record["is_ok_nok_reconciliation"]),
            "period_reference_formula_count": sum(1 for record in formula_records if record["has_period_reference"]),
            "dependencies_read_by_check_pdd": dict(sorted(external_sheets.items())),
            "known_downstream_readers": lalur_usage["known_downstream_readers"],
            "lalur_usage": lalur_usage,
            "risk": {
                "by_formula_risk": dict(sorted(risk.items())),
                "manual_input_risk": "low",
                "formula_recalculation_risk": recalculation_risk,
                "main_risk": "dependencias/formulas/recalculo; nao input manual operacional.",
            },
            "recommended_attack_plan": [
                "1. Manter audit_only como camada inicial e preservar formulas/estrutura.",
                "2. Separar familias automaticas por padrao de formula.",
                "3. Confirmar celulas sem formula usadas como parametros/base estatica.",
                "4. Promover compare_only por familias internas simples.",
                "5. Promover VLOOKUP/ROUND/IF internos em blocos pequenos.",
                "6. Tratar dependencias externas por ultimo.",
                "7. Validar tudo contra cache do Excel, divergencia listada, sem write_validated.",
            ],
        }

    def _lalur_usage(self, workbook: Any) -> dict[str, Any]:
        lalur_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "LALUR")
        if not lalur_name:
            return {
                "known_downstream_readers": [],
                "ranges_used": [],
                "formula_count": 0,
                "formulas": [],
                "scope_note": "LALUR nao encontrada; nenhum scan global executado.",
            }
        lalur = workbook[lalur_name]
        formulas: list[dict[str, Any]] = []
        ranges = Counter()
        max_col = min(lalur.max_column, self.LALUR_SCAN_MAX_COLUMN)
        pattern = re.compile(r"'?Check PDD'?!\$?([A-Z]{1,3})(?:\$?(\d+))?(?::\$?([A-Z]{1,3})(?:\$?(\d+))?)?", re.IGNORECASE)
        for row in lalur.iter_rows(min_row=1, max_row=lalur.max_row, max_col=max_col):
            self._check_timeout(f"leitura LALUR consumidor linha {row[0].row if row else ''}")
            for cell in row:
                value = cell.value
                if not (isinstance(value, str) and value.startswith("=") and "CHECK PDD" in value.upper()):
                    continue
                refs = []
                for match in pattern.finditer(value):
                    start = f"{match.group(1).upper()}{match.group(2) or ''}"
                    end = f"{match.group(3).upper()}{match.group(4) or ''}" if match.group(3) else ""
                    ref = f"'Check PDD'!{start}:{end}" if end else f"'Check PDD'!{start}"
                    refs.append(ref)
                    ranges[ref] += 1
                formulas.append({
                    "consumer_sheet": "LALUR",
                    "cell": cell.coordinate,
                    "formula_original": value,
                    "check_pdd_refs": refs,
                })
        return {
            "known_downstream_readers": ["LALUR"] if formulas else [],
            "ranges_used": [
                {"range": key, "formula_count": count}
                for key, count in sorted(ranges.items())
            ],
            "formula_count": len(formulas),
            "formulas": formulas,
            "scope_note": "Consumidores externos mapeados apenas na LALUR para evitar deep scan global.",
        }

    def _named_ranges(self, workbook: Any) -> list[dict[str, Any]]:
        matches: list[dict[str, Any]] = []
        for name, defined_name in workbook.defined_names.items():
            text = str(getattr(defined_name, "attr_text", "") or "")
            if "CHECK PDD" not in text.upper():
                continue
            matches.append({
                "name": name,
                "refers_to": text,
            })
        return matches

    @classmethod
    def _external_sheets(cls, formula: str) -> list[str]:
        sheets = set()
        for match in re.finditer(r"('([^']+)'|[A-Za-z0-9_ .&/çÇãÃáÁéÉíÍóÓúÚ-]+)!", str(formula or ""), re.IGNORECASE):
            raw = match.group(2) or match.group(1)
            sheet = raw.strip("'").strip().lstrip("+-*/(")
            if WorkbookLoader._normalize_sheet_name(sheet) != WorkbookLoader._normalize_sheet_name(cls.SHEET_NAME):
                sheets.add(sheet)
        return sorted(sheets)

    @staticmethod
    def _internal_refs(formula: str) -> list[str]:
        text = re.sub(r"'[^']+'!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?", "", str(formula or ""))
        refs = []
        for match in re.finditer(r"\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?", text, re.IGNORECASE):
            ref = f"{match.group(1).upper()}{match.group(2)}"
            if match.group(3):
                ref += f":{match.group(3).upper()}{match.group(4)}"
            refs.append(ref)
        return refs

    @staticmethod
    def _formula_family(formula: str, functions: list[str], external_sheets: list[str]) -> str:
        text = str(formula or "").upper()
        fn = set(functions)
        if "VLOOKUP" in fn and "IF" in fn and '"OK"' in text and '"NOK"' in text:
            return "reconciliacao_ok_nok_vlookup"
        if "VLOOKUP" in fn and "ROUND" in fn:
            return "round_vlookup"
        if "VLOOKUP" in fn and "CONCATENATE" in fn:
            return "concat_vlookup_periodo"
        if "VLOOKUP" in fn:
            return "vlookup"
        if "IFERROR" in fn:
            return "iferror"
        if "IF" in fn:
            return "if_condicional"
        if "ROUND" in fn:
            return "round"
        if external_sheets:
            return "formula_com_dependencia_externa"
        if fn:
            return "formula_funcao_interna"
        return "aritmetica_ou_referencia"

    @staticmethod
    def _formula_risk(functions: list[str], external_sheets: list[str], family: str) -> str:
        if external_sheets:
            return "high"
        if family in {"reconciliacao_ok_nok_vlookup", "round_vlookup", "concat_vlookup_periodo", "vlookup"}:
            return "medium"
        if any(function in {"INDIRECT", "OFFSET", "INDEX", "MATCH"} for function in functions):
            return "high"
        return "low"

    @staticmethod
    def _formula_recommendation(family: str, risk: str, external_sheets: list[str]) -> str:
        if external_sheets:
            return "Mapear dependencias externas antes de promover compare_only desta familia."
        if risk == "low":
            return "Candidata a primeira camada compare_only apos confirmar parametros sem formula."
        if family in {"reconciliacao_ok_nok_vlookup", "round_vlookup", "concat_vlookup_periodo", "vlookup"}:
            return "Promover em compare_only por bloco de VLOOKUP, validando chaves/ranges e cache."
        return "Promover em bloco pequeno com divergencia zero."

    @staticmethod
    def _is_ok_nok_formula(formula: str) -> bool:
        text = str(formula or "").upper()
        return '"OK"' in text and '"NOK"' in text

    @staticmethod
    def _has_period_reference(formula: str) -> bool:
        text = str(formula or "").upper()
        return bool(re.search(r"\bG8\b|\bMONTH\(|\bYEAR\(|\bEOMONTH\(|\bDATE\(", text))

    @staticmethod
    def _formula_pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"'[^']+'!", "SHEET!", text)
        text = re.sub(r"[A-Z0-9_ .&/ÇÃÁÉÍÓÚ-]+!", "SHEET!", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?(?![A-Z])", "NUM", text)
        return text

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "excel_cached_value",
            "functions",
            "formula_family",
            "formula_pattern",
            "is_internal_formula",
            "external_sheets",
            "has_vlookup",
            "has_if",
            "has_iferror",
            "has_round",
            "is_ok_nok_reconciliation",
            "has_period_reference",
            "direct_internal_refs",
            "risk",
            "recommendation",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                output = {field: row.get(field) for field in fields}
                for key in {"functions", "external_sheets", "direct_internal_refs"}:
                    output[key] = json.dumps(output[key], ensure_ascii=False)
                writer.writerow(output)

    @staticmethod
    def _write_markdown(path: Path, report: dict[str, Any]) -> None:
        summary = report["summary"]
        dimensions = summary["dimensions"]
        lines = [
            "# Check PDD - Diagnostico tecnico",
            "",
            f"* status do diagnostico: `{report['mode']}`",
            f"* classificacao da sheet: `{report['sheet_classification']}`",
            f"* manual_intervention_expected: `{str(report['manual_intervention_expected']).lower()}`",
            f"* manual_input_risk: `{report['manual_input_risk']}`",
            f"* formula_recalculation_risk: `{report['formula_recalculation_risk']}`",
            f"* max_row: {dimensions['max_row']}",
            f"* max_column: {dimensions['max_column']} ({dimensions['max_column_letter']})",
            f"* celulas preenchidas aproximadas: {dimensions['approx_filled_cells']}",
            f"* total de formulas: {summary['total_formulas']}",
            f"* merges: {dimensions['merge_count']}",
            f"* formulas substituidas por valor: {report['formulas_replaced_by_values']}",
            f"* write_validated_released: `{str(report['write_validated_released']).lower()}`",
            f"* deep_scan_global: `{str(report['deep_scan_global']).lower()}`",
            "",
            "## Familias de formulas",
            "",
        ]
        for family, count in summary["formula_families"].items():
            lines.append(f"* `{family}`: {count}")
        lines.extend(["", "## Dependencias", ""])
        if summary["dependencies_read_by_check_pdd"]:
            for sheet, count in summary["dependencies_read_by_check_pdd"].items():
                lines.append(f"* Check PDD le `{sheet}` em {count} formula(s)")
        else:
            lines.append("* Nenhuma dependencia externa detectada nas formulas da Check PDD.")
        lines.append(f"* consumers externos mapeados: {', '.join(summary['known_downstream_readers']) or 'nenhum no escopo'}")
        lines.append("* escopo de consumidores: LALUR apenas, sem deep scan global.")
        lines.extend(["", "## Areas usadas pela LALUR", ""])
        for item in summary["lalur_usage"]["ranges_used"]:
            lines.append(f"* `{item['range']}`: {item['formula_count']} formula(s) da LALUR")
        lines.extend(["", "## Risco", ""])
        for risk, count in summary["risk"]["by_formula_risk"].items():
            lines.append(f"* `{risk}`: {count}")
        lines.extend(["", "## Plano de ataque recomendado", ""])
        for item in summary["recommended_attack_plan"]:
            lines.append(f"* {item}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no diagnostico Check PDD durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Diagnostico leve da sheet Check PDD.")
    parser.add_argument("base_file")
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    result = CheckPddDiagnosticMapper(
        args.base_file,
        args.exports_dir,
        timeout_seconds=args.timeout,
    ).run()
    print(json.dumps({
        "report_file": result["report_file"],
        "formula_records_file": result["formula_records_file"],
        "markdown_summary_file": result["markdown_summary_file"],
        "summary": {
            "sheet_classification": result["sheet_classification"],
            "manual_intervention_expected": result["manual_intervention_expected"],
            "manual_input_risk": result["manual_input_risk"],
            "formula_recalculation_risk": result["formula_recalculation_risk"],
            "dimensions": result["summary"]["dimensions"],
            "total_formulas": result["summary"]["total_formulas"],
            "formula_families": result["summary"]["formula_families"],
            "risk": result["summary"]["risk"],
        },
        "execution_time_seconds": result["execution_time_seconds"],
    }, ensure_ascii=False, indent=2))
