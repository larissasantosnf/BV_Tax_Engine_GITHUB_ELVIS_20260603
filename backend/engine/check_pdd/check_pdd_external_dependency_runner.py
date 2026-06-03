from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
import csv
import json
from pathlib import Path
import re
import time
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils.cell import column_index_from_string, get_column_letter

from core.workbook_loader import WorkbookLoader


class CheckPddExternalDependencyRunner:
    SHEET_NAME = "Check PDD"
    STATUS_LALUR_VALIDATED = "CHECK_PDD_LALUR_EXTERNAL_COMPARE_ONLY_VALIDATED"
    STATUS_LALUR_WITH_DIVERGENCES = "CHECK_PDD_LALUR_EXTERNAL_COMPARE_ONLY_WITH_DIVERGENCES"
    STATUS_COMPLETE = "CHECK_PDD_COMPARE_ONLY_COMPLETE"
    STATUS_WITH_DIVERGENCES = "CHECK_PDD_EXTERNAL_COMPARE_ONLY_WITH_DIVERGENCES"

    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        pending_csv: str | Path | None = None,
        timeout_seconds: int = 60,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.pending_csv = Path(pending_csv) if pending_csv else None
        self.timeout_seconds = timeout_seconds
        self._started = 0.0
        self.pending_rows: list[dict[str, Any]] = []
        self.value_wb = None
        self.formula_wb = None
        self.value_sheets: dict[str, Any] = {}
        self.formula_sheets: dict[str, Any] = {}
        self._cell_cache: dict[tuple[str, str], Any] = {}
        self._range_summary_cache: dict[tuple[str, str], dict[str, Any]] = {}

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        detail_path = self.exports_dir / f"check_pdd_external_dependency_map_{timestamp}.csv"
        grouped_path = self.exports_dir / f"check_pdd_external_dependency_groups_{timestamp}.json"
        markdown_path = self.exports_dir / f"check_pdd_external_dependency_summary_{timestamp}.md"
        report_path = self.exports_dir / f"check_pdd_external_compare_only_report_{timestamp}.json"
        validation_path = self.exports_dir / f"check_pdd_external_compare_only_details_{timestamp}.csv"
        divergence_path = self.exports_dir / f"check_pdd_external_compare_only_divergences_{timestamp}.csv"
        pending_path = self.exports_dir / f"check_pdd_external_remaining_pending_{timestamp}.csv"

        self._load_pending_rows()
        self._open_workbooks()
        try:
            map_records = [self._map_record(row) for row in self.pending_rows]
            validation_records = self._validate_supported_groups(map_records)
        finally:
            self._close_workbooks()

        divergences = [row for row in validation_records if row["compare_status"] == "divergent"]
        validated = [row for row in validation_records if row["compare_status"] == "validated"]
        not_calculated = [row for row in validation_records if row["compare_status"] == "not_calculated"]
        remaining_pending = [
            row for row in map_records
            if row["cell"] not in {item["cell"] for item in validated}
        ]
        groups = self._group_records(map_records)

        self._write_csv(detail_path, map_records)
        self._write_csv(validation_path, validation_records)
        self._write_csv(pending_path, remaining_pending)
        if not remaining_pending and not pending_path.exists():
            pending_path.write_text("cell,formula_original,compare_status\n", encoding="utf-8-sig")
        self._write_csv(divergence_path, divergences)
        grouped_path.write_text(json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")
        markdown_path.write_text(self._markdown_summary(groups, validation_records, remaining_pending), encoding="utf-8")

        all_supported_validated = len(validated) == len(map_records) and not divergences and not not_calculated
        only_lalur = all(row["dependency_group"] == "LALUR" for row in map_records)
        if all_supported_validated and only_lalur:
            status = self.STATUS_LALUR_VALIDATED
        elif all_supported_validated:
            status = self.STATUS_COMPLETE
        elif only_lalur:
            status = self.STATUS_LALUR_WITH_DIVERGENCES
        else:
            status = self.STATUS_WITH_DIVERGENCES
        report = {
            "mode": "compare_only",
            "sheet": self.SHEET_NAME,
            "sheet_classification": "AUTO_FORMULA_SHEET",
            "status": status,
            "source_file": str(self.base_file),
            "pending_source_file": str(self._pending_path()),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "external_dependency_map_file": str(detail_path),
            "external_dependency_group_file": str(grouped_path),
            "external_dependency_summary_file": str(markdown_path),
            "validation_detail_file": str(validation_path),
            "divergence_table_file": str(divergence_path) if divergences else None,
            "remaining_pending_file": str(pending_path),
            "total_external_formulas": len(map_records),
            "lalur_external_candidates": len([row for row in map_records if row["dependency_group"] == "LALUR"]),
            "ct_external_candidates": len([row for row in map_records if row["dependency_group"] == "CT"]),
            "mixed_01_02_lalur_candidates": len([row for row in map_records if row["dependency_group"] == "01_02_LALUR_MIXED"]),
            "calculated": len(validation_records),
            "compared": len(validation_records) - len(not_calculated),
            "validated": len(validated),
            "divergent": len(divergences),
            "not_calculated": len(not_calculated),
            "lalur_calculated": len([row for row in validation_records if row["dependency_group"] == "LALUR"]),
            "lalur_compared": len([row for row in validation_records if row["dependency_group"] == "LALUR" and row["compare_status"] != "not_calculated"]),
            "lalur_validated": len([row for row in validated if row["dependency_group"] == "LALUR"]),
            "lalur_divergent": len([row for row in divergences if row["dependency_group"] == "LALUR"]),
            "lalur_not_calculated": len([row for row in not_calculated if row["dependency_group"] == "LALUR"]),
            "remaining_pending": len(remaining_pending),
            "check_pdd_total_formulas": 2806,
            "check_pdd_internal_validated_prior": 2701,
            "check_pdd_lalur_external_validated_prior_or_current": 98,
            "check_pdd_final_external_validated": len(validated),
            "check_pdd_total_validated_after_this_run": 2701 + 98 + len(validated) if not only_lalur else 2701 + len(validated),
            "formulas_replaced_by_values": 0,
            "write_validated_released": False,
            "workbook_written": False,
            "deep_scan_global": False,
            "external_sheet_engines_pending": ["01", "02", "CT"],
            "external_sheet_engines_pending_status": "EXTERNAL_SHEET_ENGINES_PENDING",
            "validated_dependency_modules_used": ["LALUR_COMPARE_ONLY_COMPLETE"],
            "live_source_dependencies_not_engine_validated": ["01", "02", "CT"],
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
            "groups": groups,
            "divergences": divergences[:200],
            "not_calculated_samples": not_calculated[:200],
            "next_pending_recommendations": [
                "Construir motores proprios de CT, 01 e 02 em etapas separadas.",
                "Manter CT, 01 e 02 como fonte viva ate validacao modular independente.",
                "Manter write_validated bloqueado e preservar formulas.",
            ],
        }
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _load_pending_rows(self) -> None:
        with self._pending_path().open("r", newline="", encoding="utf-8-sig") as handle:
            self.pending_rows = list(csv.DictReader(handle))

    def _pending_path(self) -> Path:
        if self.pending_csv:
            return self.pending_csv
        candidates = sorted(
            self.exports_dir.glob("check_pdd_compare_only_pending_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError("Nenhum check_pdd_compare_only_pending_*.csv encontrado.")
        return candidates[0]

    def _open_workbooks(self) -> None:
        self.value_wb = load_workbook(self.base_file, data_only=True, read_only=False, keep_vba=True)
        for wanted in [self.SHEET_NAME, "LALUR", "01", "02", "CT"]:
            found = WorkbookLoader.find_sheet_name(self.value_wb.sheetnames, wanted)
            if found:
                self.value_sheets[wanted] = self.value_wb[found]

    def _close_workbooks(self) -> None:
        if self.formula_wb:
            self.formula_wb.close()
        if self.value_wb:
            self.value_wb.close()

    def _map_record(self, row: dict[str, Any]) -> dict[str, Any]:
        self._check_timeout(f"mapeamento {row.get('cell')}")
        cell = str(row.get("cell") or "").upper()
        formula = str(row.get("formula_original") or "")
        external_sheets = self._json_list(row.get("external_sheets"))
        dependency_group = self._dependency_group(external_sheets)
        external_refs = self._external_refs(formula)
        dependency_values = self._dependency_values(external_refs, formula)
        dependency_validated = self._dependency_validated(external_sheets)
        risk = self._risk_for(row, dependency_group, formula)
        cached_value = self._sheet_value(self.SHEET_NAME, cell)
        return {
            "cell": cell,
            "formula_original": formula,
            "formula_family": row.get("formula_family"),
            "dependency_group": dependency_group,
            "external_sheets": json.dumps(external_sheets, ensure_ascii=False),
            "external_refs": json.dumps(external_refs, ensure_ascii=False),
            "dependency_cache_values": json.dumps(dependency_values, ensure_ascii=False, default=str),
            "check_pdd_cached_value": WorkbookLoader._clean_value(cached_value),
            "python_rule_proposed": self._python_rule_proposed(dependency_group, formula),
            "dependency_already_validated": dependency_validated,
            "can_validate_using_live_workbook_source": dependency_group in {"LALUR", "CT", "01_02_LALUR_MIXED"},
            "risk": risk,
            "attack_order": self._attack_order(dependency_group, formula),
            "recommendation": self._recommendation(dependency_group, formula, risk),
        }

    def _validate_supported_groups(self, map_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for record in map_records:
            if record["dependency_group"] not in {"LALUR", "CT", "01_02_LALUR_MIXED"}:
                continue
            self._check_timeout(f"validacao externa {record['cell']}")
            cell = record["cell"]
            formula = record["formula_original"]
            try:
                calculated, notes = self._eval_supported_formula(formula, record["dependency_group"])
                cached = self._sheet_value(self.SHEET_NAME, cell)
                if self._values_match(calculated, cached):
                    status = "validated"
                    difference = 0
                    recommendation = "Validada em compare_only usando dependencias externas como fonte viva quando aplicavel."
                else:
                    status = "divergent"
                    difference = self._difference(calculated, cached)
                    recommendation = "Divergencia: manter pendente ate inspecao pontual."
            except Exception as exc:
                calculated = None
                cached = self._sheet_value(self.SHEET_NAME, cell)
                notes = [f"{type(exc).__name__}: {exc}"]
                status = "not_calculated"
                difference = None
                recommendation = "Nao promovida: formula externa fora do padrao seguro desta rodada."
            rows.append({
                "cell": cell,
                "formula_original": formula,
                "python_value": WorkbookLoader._clean_value(calculated),
                "excel_cached_value": WorkbookLoader._clean_value(cached),
                "difference": difference,
                "compare_status": status,
                "dependency_group": record["dependency_group"],
                "risk": record["risk"],
                "calculation_notes": json.dumps(notes, ensure_ascii=False),
                "recommendation": recommendation,
            })
        return rows

    def _eval_supported_formula(self, formula: str, dependency_group: str) -> tuple[Any, list[str]]:
        if dependency_group == "LALUR":
            return self._eval_lalur_formula(formula)
        if dependency_group == "CT":
            return self._eval_expression(self._strip_equals(formula)), [
                "Referencia direta a CT calculada em memoria.",
                "CT usada como fonte viva; motor proprio de CT segue pendente.",
            ]
        if dependency_group == "01_02_LALUR_MIXED":
            return self._eval_semester_if_vlookup(formula)
        raise ValueError(f"Grupo externo nao suportado: {dependency_group}")

    def _eval_lalur_formula(self, formula: str) -> tuple[Any, list[str]]:
        notes: list[str] = []
        text = self._strip_outer_parentheses(self._strip_equals(formula))
        if re.match(r"^IFERROR\s*\(\s*VLOOKUP\(", text, re.IGNORECASE):
            value, vlookup_notes = self._eval_iferror_vlookup(text)
            notes.extend(vlookup_notes)
            return value, notes
        return self._eval_expression(text), notes

    def _eval_semester_if_vlookup(self, formula: str) -> tuple[Any, list[str]]:
        text = self._strip_outer_parentheses(self._strip_equals(formula))
        function = re.match(r"^IF\s*\((.*)\)$", text, re.IGNORECASE)
        if not function:
            raise ValueError("Formula mista 01/02 fora do padrao IF.")
        args = self._split_args(function.group(1))
        if len(args) != 3:
            raise ValueError("IF misto 01/02 sem tres argumentos.")
        condition = self._eval_condition(args[0])
        selected_branch = args[1] if condition else args[2]
        value, notes = self._eval_signed_iferror_vlookup(selected_branch)
        selected_sheet = "01" if condition else "02"
        notes.extend([
            f"LALUR!G11 selecionou semestre {selected_sheet}.",
            f"{selected_sheet} usada como fonte viva; motor proprio de {selected_sheet} segue pendente.",
        ])
        return value, notes

    def _eval_condition(self, expression: str) -> bool:
        operator = self._split_top_level_comparison(expression)
        if not operator:
            raise ValueError(f"Condicao nao suportada: {expression}")
        left, op, right = operator
        left_value = self._eval_expression(left)
        right_value = self._eval_expression(right)
        if op == "=":
            return self._criteria_match(left_value, right_value)
        if op == "<>":
            return not self._criteria_match(left_value, right_value)
        raise ValueError(f"Operador de condicao nao suportado: {op}")

    def _eval_signed_iferror_vlookup(self, expression: str) -> tuple[Any, list[str]]:
        text = self._strip_outer_parentheses(str(expression or "").strip())
        sign = 1
        if text.startswith("-"):
            sign = -1
            text = text[1:].strip()
        value, notes = self._eval_iferror_vlookup(text)
        return sign * self._number(value), notes

    def _eval_expression(self, expression: str) -> Any:
        text = self._strip_outer_parentheses(str(expression or "").strip())
        if not text:
            return 0
        operator = self._split_top_level(text, ["+", "-"])
        if operator:
            left, op, right = operator
            if left == "" and op == "-":
                return -self._number(self._eval_expression(right))
            left_value = self._number(self._eval_expression(left))
            right_value = self._number(self._eval_expression(right))
            return left_value + right_value if op == "+" else left_value - right_value
        operator = self._split_top_level(text, ["*", "/"])
        if operator:
            left, op, right = operator
            left_value = self._number(self._eval_expression(left))
            right_value = self._number(self._eval_expression(right))
            if op == "*":
                return left_value * right_value
            return "#DIV/0!" if right_value == 0 else left_value / right_value
        if text.startswith("-"):
            return -self._number(self._eval_expression(text[1:]))
        function = re.match(r"^([A-Z][A-Z0-9\.]*)\((.*)\)$", text, re.IGNORECASE)
        if function:
            return self._eval_function(function.group(1).upper(), function.group(2))
        if self._is_number_literal(text):
            return self._number(text)
        if self._is_string_literal(text):
            return text[1:-1].replace('""', '"')
        if self._is_reference(text):
            sheet, address = self._parse_reference(text, default_sheet=self.SHEET_NAME)
            return self._sheet_value(sheet, address)
        raise ValueError(f"Formula externa nao suportada: {text}")

    def _eval_function(self, name: str, args_text: str) -> Any:
        args = self._split_args(args_text)
        if name == "SUM":
            return sum(self._number(self._eval_expression(arg)) for arg in args)
        if name == "SUMIF":
            if len(args) < 3:
                raise ValueError("SUMIF sem tres argumentos.")
            return self._eval_sumif(args[0], args[1], args[2])
        raise ValueError(f"Funcao externa nao suportada: {name}")

    def _eval_sumif(self, criteria_range_ref: str, criteria_ref: str, sum_range_ref: str) -> float:
        criteria_sheet, criteria_range = self._parse_reference(criteria_range_ref, default_sheet=self.SHEET_NAME)
        sum_sheet, sum_range = self._parse_reference(sum_range_ref, default_sheet=criteria_sheet)
        criteria_value = self._eval_expression(criteria_ref)
        criteria_cells = self._range_addresses(criteria_range)
        sum_start = self._range_start(sum_range)
        total = 0.0
        for row_offset, col_offset, criteria_address in criteria_cells:
            value = self._sheet_value(criteria_sheet, criteria_address)
            if self._criteria_match(value, criteria_value):
                sum_address = f"{get_column_letter(sum_start[1] + col_offset)}{sum_start[0] + row_offset}"
                total += self._number(self._sheet_value(sum_sheet, sum_address))
        return total

    def _eval_iferror_vlookup(self, text: str) -> tuple[Any, list[str]]:
        match = re.match(r"^IFERROR\s*\(\s*VLOOKUP\s*\((.*)\)\s*,\s*([^,]+)\s*\)$", text, re.IGNORECASE)
        if not match:
            raise ValueError("IFERROR/VLOOKUP fora do padrao.")
        vlookup_args = self._split_args(match.group(1))
        fallback = self._eval_expression(match.group(2))
        if len(vlookup_args) < 4:
            raise ValueError("VLOOKUP sem quatro argumentos.")
        lookup_value = self._eval_expression(vlookup_args[0])
        lookup_range = vlookup_args[1]
        return_index = int(self._number(vlookup_args[2]))
        exact = str(vlookup_args[3]).strip() in {"0", "FALSE", "False", "false"}
        if not exact:
            raise ValueError("Somente VLOOKUP exato e suportado.")
        sheet, range_text = self._parse_reference(lookup_range, default_sheet=self.SHEET_NAME)
        start_col, end_col = self._range_columns(range_text)
        worksheet = self.value_sheets.get(self.SHEET_NAME if sheet == self.SHEET_NAME else sheet.strip("'"))
        max_row = 127 if sheet == self.SHEET_NAME else (worksheet.max_row if worksheet is not None else 5000)
        return_col = start_col + return_index - 1
        notes = [
            f"VLOOKUP exato em {sheet}!{range_text} usando indice {return_index}.",
            "Range externo usado como fonte viva quando nao houver motor proprio validado.",
        ]
        for row in range(1, max_row + 1):
            key = self._sheet_value(sheet, f"{get_column_letter(start_col)}{row}")
            if self._lookup_match(key, lookup_value):
                return self._sheet_value(sheet, f"{get_column_letter(return_col)}{row}"), notes
        return fallback, notes + ["Chave nao encontrada; IFERROR aplicado."]

    def _dependency_values(self, refs: list[str], formula: str) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for ref in refs:
            sheet, address = self._parse_reference(ref, default_sheet=self.SHEET_NAME)
            if ":" in address or self._is_column_range(address):
                values[ref] = self._range_cache_summary(sheet, address, formula)
            else:
                values[ref] = WorkbookLoader._clean_value(self._sheet_value(sheet, address))
        if "VLOOKUP" in str(formula).upper() and "'01'!C:V" in str(formula):
            values["selected_semester_lookup_context"] = self._mixed_vlookup_context(formula)
        return values

    def _mixed_vlookup_context(self, formula: str) -> dict[str, Any]:
        try:
            text = self._strip_outer_parentheses(self._strip_equals(formula))
            args = self._split_args(re.match(r"^IF\s*\((.*)\)$", text, re.IGNORECASE).group(1))
            condition = self._eval_condition(args[0])
            selected_branch = args[1] if condition else args[2]
            branch_text = self._strip_outer_parentheses(selected_branch.strip())
            if branch_text.startswith("-"):
                branch_text = branch_text[1:].strip()
            match = re.match(r"^IFERROR\s*\(\s*VLOOKUP\s*\((.*)\)\s*,\s*([^,]+)\s*\)$", branch_text, re.IGNORECASE)
            vlookup_args = self._split_args(match.group(1))
            lookup_ref = vlookup_args[0]
            lookup_value = self._eval_expression(lookup_ref)
            selected_sheet, range_text = self._parse_reference(vlookup_args[1], default_sheet=self.SHEET_NAME)
            return_index = int(self._number(vlookup_args[2]))
            start_col, _ = self._range_columns(range_text)
            return_col = start_col + return_index - 1
            first_match_row = None
            return_value = None
            worksheet = self.value_sheets.get(selected_sheet)
            max_row = worksheet.max_row if worksheet is not None else 0
            for row in range(1, max_row + 1):
                if self._lookup_match(self._sheet_value(selected_sheet, f"{get_column_letter(start_col)}{row}"), lookup_value):
                    first_match_row = row
                    return_value = self._sheet_value(selected_sheet, f"{get_column_letter(return_col)}{row}")
                    break
            return {
                "selected_sheet": selected_sheet,
                "selected_by": "LALUR!G11",
                "selected_by_value": WorkbookLoader._clean_value(self._sheet_value("LALUR", "G11")),
                "lookup_key_expression": lookup_ref,
                "lookup_key_value": WorkbookLoader._clean_value(lookup_value),
                "range_used": f"{selected_sheet}!{range_text}",
                "return_index": return_index,
                "return_column": get_column_letter(return_col),
                "first_match_row": first_match_row,
                "return_value": WorkbookLoader._clean_value(return_value),
            }
        except Exception as exc:
            return {"status": "context_not_resolved", "error": f"{type(exc).__name__}: {exc}"}

    def _range_cache_summary(self, sheet: str, address: str, formula: str) -> dict[str, Any]:
        cache_key = (sheet, address)
        if cache_key in self._range_summary_cache:
            return self._range_summary_cache[cache_key]
        if sheet in {"01", "02"}:
            summary = {"status": "not_loaded_this_stage", "reason": "fonte viva ainda sem motor proprio; range sera tratado em etapa 01/02"}
            self._range_summary_cache[cache_key] = summary
            return summary
        if self._is_column_range(address):
            summary = {"status": "bounded_summary_only", "reason": "referencia de coluna inteira nao varrida"}
            self._range_summary_cache[cache_key] = summary
            return summary
        start, end = self._range_bounds(address)
        rows = end[0] - start[0] + 1
        cols = end[1] - start[1] + 1
        if rows * cols > 600:
            summary = {"status": "not_expanded", "cells": rows * cols}
            self._range_summary_cache[cache_key] = summary
            return summary
        numeric_count = 0
        numeric_sum = 0.0
        non_empty = 0
        for row in range(start[0], end[0] + 1):
            for col in range(start[1], end[1] + 1):
                value = self._sheet_value(sheet, f"{get_column_letter(col)}{row}")
                if value not in (None, ""):
                    non_empty += 1
                if isinstance(value, (int, float)):
                    numeric_count += 1
                    numeric_sum += float(value)
        summary = {"non_empty": non_empty, "numeric_count": numeric_count, "numeric_sum": numeric_sum}
        self._range_summary_cache[cache_key] = summary
        return summary

    def _sheet_value(self, sheet: str, address: str) -> Any:
        wanted = self.SHEET_NAME if sheet.upper() in {"CHECK PDD", "'CHECK PDD'"} else sheet.strip("'")
        normalized_address = address.replace("$", "")
        cache_key = (wanted, normalized_address)
        if cache_key in self._cell_cache:
            return self._cell_cache[cache_key]
        worksheet = self.value_sheets.get(wanted)
        if worksheet is None:
            raise ValueError(f"Sheet nao carregada: {sheet}")
        value = worksheet[normalized_address].value
        self._cell_cache[cache_key] = value
        return value

    def _external_refs(self, formula: str) -> list[str]:
        refs: list[str] = []
        pattern = re.compile(
            r"((?:'[^']+'|[A-Za-z0-9_ ]+)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?"
            r"|(?:'[^']+'|[A-Za-z0-9_ ]+)!\$?[A-Z]{1,3}:\$?[A-Z]{1,3})"
        )
        for match in pattern.finditer(formula):
            ref = match.group(1)
            if "!" in ref:
                refs.append(ref.replace("$", ""))
        return sorted(dict.fromkeys(refs))

    @staticmethod
    def _dependency_group(external_sheets: list[str]) -> str:
        normalized = set(external_sheets)
        if normalized == {"LALUR"}:
            return "LALUR"
        if normalized == {"CT"}:
            return "CT"
        if normalized <= {"01", "02", "LALUR"} and {"01", "02"} & normalized:
            return "01_02_LALUR_MIXED"
        if not normalized:
            return "sem_dependencia_externa"
        return "outras"

    @staticmethod
    def _dependency_validated(external_sheets: list[str]) -> str:
        statuses = []
        for sheet in external_sheets:
            if sheet == "LALUR":
                statuses.append("LALUR_COMPARE_ONLY_COMPLETE")
            elif sheet in {"01", "02", "CT"}:
                statuses.append(f"{sheet}=fonte_viva_sem_motor_proprio")
            else:
                statuses.append(f"{sheet}=nao_validada")
        return "; ".join(statuses)

    @staticmethod
    def _risk_for(row: dict[str, Any], dependency_group: str, formula: str) -> str:
        if dependency_group == "LALUR" and "VLOOKUP" not in formula.upper():
            return "medio"
        if dependency_group == "LALUR":
            return "medio_com_alerta_cache_local"
        if dependency_group == "CT":
            return "medio_fonte_viva_ct"
        return "alto_motor_externo_pendente"

    @staticmethod
    def _attack_order(dependency_group: str, formula: str) -> int:
        if dependency_group == "LALUR" and "VLOOKUP" not in formula.upper():
            return 1
        if dependency_group == "LALUR":
            return 2
        if dependency_group == "CT":
            return 3
        if dependency_group == "01_02_LALUR_MIXED":
            return 4
        return 9

    @staticmethod
    def _recommendation(dependency_group: str, formula: str, risk: str) -> str:
        if dependency_group == "LALUR" and "VLOOKUP" not in formula.upper():
            return "Promover agora em compare_only: LALUR ja concluida e formula direta/SUMIF."
        if dependency_group == "LALUR":
            return "Promover com alerta: VLOOKUP usa chave LALUR e faixa local Check PDD como fonte viva."
        if dependency_group == "CT":
            return "Promover em compare_only como referencia direta, registrando CT como fonte viva."
        if dependency_group == "01_02_LALUR_MIXED":
            return "Promover em compare_only se VLOOKUP do semestre selecionado bater com cache; registrar 01/02 como fonte viva."
        return "Mapear pontualmente antes de promover."

    @staticmethod
    def _python_rule_proposed(dependency_group: str, formula: str) -> str:
        if dependency_group == "CT":
            return "Ler a celula CT referenciada e comparar diretamente com o cache da Check PDD."
        if dependency_group == "01_02_LALUR_MIXED":
            return "Ler LALUR!G11, escolher 01 ou 02, executar VLOOKUP exato em C:V, aplicar IFERROR(...,0) e o sinal negativo, comparar com cache."
        if dependency_group == "LALUR":
            if "SUMIF" in formula.upper():
                return "Executar SUMIF em ranges LALUR usados pela formula e comparar com cache."
            return "Reproduzir referencia/VLOOKUP dependente da LALUR e comparar com cache."
        return "Manter pendente ate mapear padrao especifico."

    def _group_records(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        grouped: dict[str, Any] = {}
        for group, group_records_iter in self._groupby(records, "dependency_group").items():
            group_records = list(group_records_iter)
            grouped[group] = {
                "count": len(group_records),
                "cells": [row["cell"] for row in group_records],
                "formula_examples": [row["formula_original"] for row in group_records[:5]],
                "external_refs_examples": [json.loads(row["external_refs"]) for row in group_records[:5]],
                "dependency_cache_values_examples": [json.loads(row["dependency_cache_values"]) for row in group_records[:5]],
                "dependency_already_validated": sorted(set(str(row["dependency_already_validated"]) for row in group_records)),
                "risk": dict(Counter(str(row["risk"]) for row in group_records)),
                "attack_order": min(int(row["attack_order"]) for row in group_records),
                "recommendation": sorted(set(str(row["recommendation"]) for row in group_records)),
            }
        return dict(sorted(grouped.items(), key=lambda item: item[1]["attack_order"]))

    @staticmethod
    def _groupby(records: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in records:
            grouped[str(row.get(key))].append(row)
        return grouped

    @staticmethod
    def _markdown_summary(groups: dict[str, Any], validations: list[dict[str, Any]], pending: list[dict[str, Any]]) -> str:
        validated = [row for row in validations if row["compare_status"] == "validated"]
        divergent = [row for row in validations if row["compare_status"] == "divergent"]
        lines = [
            "# Check PDD - dependencias externas",
            "",
            "- modo: compare_only",
            "- write_validated_released: false",
            "- formulas substituidas por valor: 0",
            f"- total externo mapeado: {sum(group['count'] for group in groups.values())}",
            f"- formulas validadas nesta rodada: {len(validated)}",
            f"- divergencias: {len(divergent)}",
            f"- pendencias restantes: {len(pending)}",
            "",
            "## Grupos",
        ]
        for name, group in groups.items():
            lines.extend([
                f"### {name}",
                f"- quantidade: {group['count']}",
                f"- celulas: {', '.join(group['cells'])}",
                f"- risco: {json.dumps(group['risk'], ensure_ascii=False)}",
                f"- validacao dependencia: {'; '.join(group['dependency_already_validated'])}",
                f"- recomendacao: {' | '.join(group['recommendation'])}",
                "",
            ])
        return "\n".join(lines)

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        fields = sorted({key for row in rows for key in row.keys()})
        preferred = [
            "cell",
            "formula_original",
            "formula_family",
            "dependency_group",
            "external_sheets",
            "external_refs",
            "dependency_cache_values",
            "check_pdd_cached_value",
            "python_rule_proposed",
            "dependency_already_validated",
            "can_validate_using_live_workbook_source",
            "python_value",
            "excel_cached_value",
            "difference",
            "compare_status",
            "risk",
            "attack_order",
            "recommendation",
        ]
        fields = [field for field in preferred if field in fields] + [field for field in fields if field not in preferred]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def _json_list(value: Any) -> list[str]:
        try:
            loaded = json.loads(str(value or "[]"))
            return [str(item) for item in loaded] if isinstance(loaded, list) else []
        except json.JSONDecodeError:
            return []

    @staticmethod
    def _parse_reference(reference: str, default_sheet: str) -> tuple[str, str]:
        text = str(reference or "").strip().replace("$", "")
        if "!" not in text:
            return default_sheet, text.strip("'")
        sheet, address = text.split("!", 1)
        return sheet.strip("'"), address.strip("'")

    @staticmethod
    def _range_addresses(address: str) -> list[tuple[int, int, str]]:
        start, end = CheckPddExternalDependencyRunner._range_bounds(address)
        cells = []
        for row_index, row in enumerate(range(start[0], end[0] + 1)):
            for col_index, col in enumerate(range(start[1], end[1] + 1)):
                cells.append((row_index, col_index, f"{get_column_letter(col)}{row}"))
        return cells

    @staticmethod
    def _range_start(address: str) -> tuple[int, int]:
        return CheckPddExternalDependencyRunner._range_bounds(address)[0]

    @staticmethod
    def _range_bounds(address: str) -> tuple[tuple[int, int], tuple[int, int]]:
        start_text, end_text = address.replace("$", "").split(":", 1)
        start_match = re.match(r"^([A-Z]{1,3})(\d+)$", start_text, re.IGNORECASE)
        end_match = re.match(r"^([A-Z]{1,3})(\d+)$", end_text, re.IGNORECASE)
        if not start_match or not end_match:
            raise ValueError(f"Range fora do padrao: {address}")
        start = (int(start_match.group(2)), column_index_from_string(start_match.group(1)))
        end = (int(end_match.group(2)), column_index_from_string(end_match.group(1)))
        return start, end

    @staticmethod
    def _range_columns(address: str) -> tuple[int, int]:
        text = address.replace("$", "")
        if ":" not in text:
            raise ValueError(f"Range fora do padrao: {address}")
        start, end = text.split(":", 1)
        start_col = re.match(r"^([A-Z]{1,3})", start, re.IGNORECASE)
        end_col = re.match(r"^([A-Z]{1,3})", end, re.IGNORECASE)
        if not start_col or not end_col:
            raise ValueError(f"Range de colunas fora do padrao: {address}")
        return column_index_from_string(start_col.group(1)), column_index_from_string(end_col.group(1))

    @staticmethod
    def _is_column_range(address: str) -> bool:
        return bool(re.match(r"^[A-Z]{1,3}:[A-Z]{1,3}$", address.replace("$", ""), re.IGNORECASE))

    @staticmethod
    def _is_reference(text: str) -> bool:
        stripped = text.replace("$", "")
        return bool(re.match(r"^(?:(?:'[^']+'|[A-Za-z0-9_ ]+)!)?[A-Z]{1,3}\d+$", stripped))

    @staticmethod
    def _is_string_literal(text: str) -> bool:
        return len(text) >= 2 and text[0] == '"' and text[-1] == '"'

    @staticmethod
    def _is_number_literal(text: str) -> bool:
        try:
            float(str(text).replace(",", "."))
            return True
        except ValueError:
            return False

    @staticmethod
    def _number(value: Any) -> float:
        if value in (None, ""):
            return 0.0
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        if isinstance(value, (datetime, date)):
            return float(value.toordinal())
        try:
            return float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _criteria_match(left: Any, right: Any) -> bool:
        if isinstance(left, (datetime, date)) and isinstance(right, (datetime, date)):
            left_date = left.date() if isinstance(left, datetime) else left
            right_date = right.date() if isinstance(right, datetime) else right
            return left_date == right_date
        if isinstance(left, (datetime, date)) or isinstance(right, (datetime, date)):
            return str(left) == str(right)
        if left in (None, "") or right in (None, ""):
            return left in (None, "") and right in (None, "")
        if CheckPddExternalDependencyRunner._is_numeric_value(left) and CheckPddExternalDependencyRunner._is_numeric_value(right):
            return abs(CheckPddExternalDependencyRunner._number(left) - CheckPddExternalDependencyRunner._number(right)) <= 0.000001
        return str(left or "").strip() == str(right or "").strip()

    @staticmethod
    def _is_numeric_value(value: Any) -> bool:
        if isinstance(value, bool) or value in (None, ""):
            return False
        if isinstance(value, (int, float)):
            return True
        if isinstance(value, str):
            return CheckPddExternalDependencyRunner._is_number_literal(value.strip())
        return False

    @staticmethod
    def _values_match(left: Any, right: Any) -> bool:
        if isinstance(left, str) or isinstance(right, str):
            return str(left or "") == str(right or "")
        return abs(CheckPddExternalDependencyRunner._number(left) - CheckPddExternalDependencyRunner._number(right)) <= 0.01

    @staticmethod
    def _difference(left: Any, right: Any) -> Any:
        if isinstance(left, str) or isinstance(right, str):
            return None
        return CheckPddExternalDependencyRunner._number(left) - CheckPddExternalDependencyRunner._number(right)

    @staticmethod
    def _strip_equals(formula: str) -> str:
        text = str(formula or "").strip()
        return text[1:] if text.startswith("=") else text

    @staticmethod
    def _strip_outer_parentheses(text: str) -> str:
        result = text.strip()
        changed = True
        while changed and result.startswith("(") and result.endswith(")"):
            changed = False
            depth = 0
            quoted = False
            for index, char in enumerate(result):
                if char == '"':
                    quoted = not quoted
                elif not quoted:
                    if char == "(":
                        depth += 1
                    elif char == ")":
                        depth -= 1
                        if depth == 0 and index != len(result) - 1:
                            return result
            if depth == 0:
                result = result[1:-1].strip()
                changed = True
        return result

    @staticmethod
    def _split_args(text: str) -> list[str]:
        return [item.strip() for item in CheckPddExternalDependencyRunner._split_top_level_tokens(text, ",")]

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
                    if char in {"+", "-"} and (index == 0 or text[index - 1] in "+-*/("):
                        continue
                    return text[:index].strip(), char, text[index + 1:].strip()
        return None

    def _split_top_level_comparison(self, text: str) -> tuple[str, str, str] | None:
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
                    if text[index:index + 2] == "<>":
                        return text[:index].strip(), "<>", text[index + 2:].strip()
                    if char == "=":
                        return text[:index].strip(), "=", text[index + 1:].strip()
        return None

    @staticmethod
    def _lookup_match(left: Any, right: Any) -> bool:
        if isinstance(left, (datetime, date)) or isinstance(right, (datetime, date)):
            return CheckPddExternalDependencyRunner._criteria_match(left, right)
        if isinstance(left, str) or isinstance(right, str):
            return str(left or "").strip() == str(right or "").strip()
        return CheckPddExternalDependencyRunner._criteria_match(left, right)

    def _check_timeout(self, stage: str) -> None:
        if time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no Check PDD externo durante {stage}.")


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Mapeia e valida dependencias externas da Check PDD em compare_only.")
    parser.add_argument("base_file")
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--pending-csv", default=None)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    runner = CheckPddExternalDependencyRunner(
        base_file=args.base_file,
        exports_dir=args.exports_dir,
        pending_csv=args.pending_csv,
        timeout_seconds=args.timeout,
    )
    result = runner.run()
    print(json.dumps({
        "status": result["status"],
        "total_external_formulas": result["total_external_formulas"],
        "lalur_validated": result["lalur_validated"],
        "lalur_divergent": result["lalur_divergent"],
        "remaining_pending": result["remaining_pending"],
        "execution_time_seconds": result["execution_time_seconds"],
        "final_report_file": result["external_dependency_map_file"].replace("external_dependency_map", "external_compare_only_report").replace(".csv", ".json"),
        "report_file": result["external_dependency_map_file"],
        "compare_report_file": result["validation_detail_file"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
