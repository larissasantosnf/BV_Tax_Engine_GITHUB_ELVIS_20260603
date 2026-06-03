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
from engine.lalur.lalur_dependencies import detect_dependencies, pending_formula_record
from engine.lalur.lalur_expected_catalog import EXPECTED_LALUR_FORMULA_TOTAL
from engine.lalur.lalur_formula_catalog import FormulaRecord, LalurFormulaCatalog
from engine.lalur.lalur_formula_evaluator import LalurFormulaContext, LalurFormulaEvaluator
from engine.lalur.lalur_structure_monitor import LalurStructureMonitor
from engine.lalur.rules.dependency_rules import DependencyRules


SUPPORTED_FUNCTIONS = {
    "IF",
    "IFERROR",
    "VLOOKUP",
    "INDIRECT",
    "SUM",
    "SUMIF",
    "ROUND",
    "ROUNDUP",
    "YEAR",
    "DATE",
    "MONTH",
    "TEXT",
    "EOMONTH",
    "ISERROR",
    "CONCATENATE",
}

class LalurAuditRunner:
    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        max_column: int = 80,
        mode: str = "audit_only",
        session: dict[str, Any] | None = None,
        timeout_seconds: int = 60,
        aa_dependency_map_file: str | Path | None = None,
        aa_missing_key_report_file: str | Path | None = None,
        check_pdd_map_file: str | Path | None = None,
        ct_map_file: str | Path | None = None,
        final_pending_map_file: str | Path | None = None,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.max_column = max_column
        self.mode = mode
        self.session = session or {}
        self.timeout_seconds = timeout_seconds
        self.aa_dependency_map_file = Path(aa_dependency_map_file) if aa_dependency_map_file else None
        self.aa_missing_key_report_file = Path(aa_missing_key_report_file) if aa_missing_key_report_file else None
        self.check_pdd_map_file = Path(check_pdd_map_file) if check_pdd_map_file else None
        self.ct_map_file = Path(ct_map_file) if ct_map_file else None
        self.final_pending_map_file = Path(final_pending_map_file) if final_pending_map_file else None
        self._aa_compare_only_scope: dict[str, Any] | None = None
        self._check_pdd_compare_only_scope: dict[str, Any] | None = None
        self._ct_compare_only_scope: dict[str, Any] | None = None
        self._final_pending_compare_only_scope: dict[str, Any] | None = None
        self._started = 0.0

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_workbook = self.exports_dir / f"lalur_{self.mode}_preserved_{timestamp}{self.base_file.suffix}"
        output_report = self.exports_dir / f"lalur_{self.mode}_report_{timestamp}.json"
        output_divergences = self.exports_dir / f"lalur_{self.mode}_divergences_{timestamp}.csv"
        output_pending = self.exports_dir / f"lalur_{self.mode}_pending_formulas_{timestamp}.csv"
        output_pending_summary = self.exports_dir / f"lalur_{self.mode}_pending_summary_{timestamp}.json"
        output_no_rule_patterns = self.exports_dir / f"lalur_{self.mode}_no_rule_patterns_{timestamp}.json"

        rows, max_row, max_col, formula_map, style_map = self._read_lalur()
        catalog = LalurFormulaCatalog.from_rows(rows)
        structure_report = LalurStructureMonitor(rows, catalog, max_row).inspect()
        formula_audit = self._audit_formula_support(catalog)
        comparison = self._compare_safe_formulas(rows, catalog, formula_audit) if self.mode == "compare_only" else self._empty_comparison()
        pending_table = formula_audit["pending_formula_table"]
        shutil.copy2(self.base_file, output_workbook)
        export_validation = self._validate_export(output_workbook, formula_map, style_map, pending_table)
        if comparison.get("mode") == "compare_only":
            self._attach_sumif_preservation_status(comparison, export_validation)
        self._write_divergence_table(output_divergences, comparison["divergences"])
        pending_summary = self._summarize_pending(pending_table)
        self._write_pending_table(output_pending, pending_table)
        output_pending_summary.write_text(json.dumps(pending_summary, ensure_ascii=False, indent=2), encoding="utf-8")
        no_rule_pattern_report = self._no_rule_pattern_report(pending_table)
        output_no_rule_patterns.write_text(json.dumps(no_rule_pattern_report, ensure_ascii=False, indent=2), encoding="utf-8")
        validation_layer_status = self._validation_layer_status(comparison, export_validation)
        coverage_milestone = self._coverage_milestone(formula_audit, comparison, export_validation, validation_layer_status)
        lalur_compare_only_module_status = self._lalur_compare_only_module_status(catalog, comparison, export_validation)

        report = {
            "mode": self.mode,
            "validation_layer_status": validation_layer_status,
            "lalur_compare_only_module_status": lalur_compare_only_module_status,
            "external_sheet_engines_status": "EXTERNAL_SHEET_ENGINES_PENDING",
            "coverage_milestone": coverage_milestone,
            "source_file": str(self.base_file),
            "exported_file": str(output_workbook),
            "report_file": str(output_report),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "sheet": "LALUR",
            "total_rows_found": max_row,
            "max_column_scanned": max_col,
            "formula_count_note": (
                "total_physical_formulas_found conta cada célula com fórmula na LALUR viva. "
                "expected_functional_formula_total vem do catálogo funcional mapeado e pode agrupar fórmulas repetidas por bloco/família."
            ),
            "expected_functional_formula_total": EXPECTED_LALUR_FORMULA_TOTAL,
            "total_functional_unique_formulas": self._unique_formula_signatures(catalog),
            "total_physical_formulas": catalog.total_formulas,
            "total_physical_formulas_found": catalog.total_formulas,
            "total_formulas_found": catalog.total_formulas,
            "live_unique_formula_signatures": self._unique_formula_signatures(catalog),
            "classified_formulas": formula_audit["classified_formulas"],
            "classification_only_formulas": formula_audit["classification_only_formulas"],
            "python_calculable_formulas": formula_audit["python_calculable_formulas"],
            "calculated_formulas": comparison["calculated_formulas"],
            "excel_compared_formulas": comparison["excel_compared_formulas"],
            "validated_formulas": comparison["validated_formulas"],
            "pending_formulas": len(pending_table),
            "pending_external_dependency_formulas": formula_audit["pending_external_dependency_formulas"],
            "unknown_formulas": formula_audit["unknown_formulas"],
            "preserved_formulas_checked": export_validation["formulas_checked"],
            "unknown_formulas_preserved": export_validation["unknown_formulas_preserved"],
            "preserved_formulas": export_validation["formulas_checked"],
            "formulas_replaced_by_values": export_validation["formulas_replaced_by_values"],
            "style_samples_checked": export_validation["style_samples_checked"],
            "structure_alerts": structure_report.get("alerts", []),
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
            "structure_report": structure_report,
            "formula_families": catalog.family_totals(),
            "formula_audit": {key: value for key, value in formula_audit.items() if key != "pending_formula_table"},
            "aa_compare_only_validation": formula_audit.get("aa_compare_only_validation"),
            "check_pdd_compare_only_validation": formula_audit.get("check_pdd_compare_only_validation"),
            "ct_compare_only_validation": formula_audit.get("ct_compare_only_validation"),
            "final_pending_compare_only_validation": formula_audit.get("final_pending_compare_only_validation"),
            "comparison": comparison,
            "divergence_table_file": str(output_divergences) if comparison["divergences"] else None,
            "pending_formula_table_file": str(output_pending),
            "pending_summary_file": str(output_pending_summary),
            "no_rule_pattern_report_file": str(output_no_rule_patterns),
            "no_rule_pattern_report": no_rule_pattern_report,
            "pending_summary": pending_summary,
            "pending_formula_table": pending_table[:500],
            "pending_formula_table_truncated": len(pending_table) > 500,
            "export_validation": export_validation,
        }

        output_report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _read_lalur(self) -> tuple[list[list[dict[str, Any]]], int, int, dict[str, str], dict[str, int]]:
        workbook = load_workbook(self.base_file, data_only=False, read_only=True, keep_vba=False)
        values_workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, "LALUR")
            if not matched:
                raise ValueError("Sheet LALUR não encontrada.")
            sheet = workbook[matched]
            values_sheet = values_workbook[matched] if matched in values_workbook.sheetnames else None
            max_row = sheet.max_row or 0
            max_col = min(sheet.max_column or 0, self.max_column)
            rows: list[list[dict[str, Any]]] = []
            formula_map: dict[str, str] = {}
            style_map: dict[str, int] = {}
            value_rows = values_sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col) if values_sheet is not None else None
            formula_rows = sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col)
            for row_index, row in enumerate(formula_rows, start=1):
                self._check_timeout(f"leitura LALUR linha {row_index}")
                value_row = next(value_rows, None) if value_rows is not None else None
                row_payload = []
                for col_index, cell in enumerate(row, start=1):
                    value = getattr(cell, "value", None)
                    cached_value = getattr(value_row[col_index - 1], "value", None) if value_row is not None and col_index <= len(value_row) else None
                    is_formula = isinstance(value, str) and value.startswith("=")
                    address = getattr(cell, "coordinate", f"{self._column_name(col_index)}{row_index}")
                    if is_formula:
                        formula_map[address] = value
                    if row_index in {8, 9, 10, 11, 17, 239, 1775, 2303} or is_formula:
                        style_id = getattr(cell, "style_id", None)
                        if style_id not in (None, 0):
                            style_map[address] = int(style_id)
                    row_payload.append({
                        "address": address,
                        "value": self._clean_value(cached_value if is_formula else value),
                        "cached_value": self._clean_value(cached_value) if is_formula else None,
                        "formula": is_formula,
                        "formula_text": value if is_formula else None,
                        "origin": "base",
                    })
                rows.append(row_payload)
            return rows, max_row, max_col, formula_map, style_map
        finally:
            workbook.close()
            values_workbook.close()

    def _audit_formula_support(self, catalog: LalurFormulaCatalog) -> dict[str, Any]:
        pending = []
        calculable = set()
        external_pending = 0
        unknown_pending = 0
        safe_by_cell: dict[str, str] = {}
        aa_scope = self._load_aa_compare_only_scope()
        check_pdd_scope = self._load_check_pdd_compare_only_scope()
        ct_scope = self._load_ct_compare_only_scope()
        final_pending_scope = self._load_final_pending_compare_only_scope()
        for record in catalog.records:
            ok, reason = self._is_supported_record(record, aa_scope, check_pdd_scope, ct_scope, final_pending_scope)
            if ok:
                calculable.add(record.cell)
                safe_by_cell[record.cell] = record.family
            else:
                item = pending_formula_record(record.cell, record.formula, reason)
                item["familia"] = record.family
                pending.append(item)
                if "Dependência externa" in reason:
                    external_pending += 1
                else:
                    unknown_pending += 1
        return {
            "classified_formulas": catalog.total_formulas,
            "classification_only_formulas": catalog.total_formulas - len(calculable),
            "python_calculable_formulas": len(calculable),
            "calculated_formulas": 0,
            "excel_compared_formulas": 0,
            "validated_formulas": 0,
            "pending_external_dependency_formulas": external_pending,
            "unknown_formulas": unknown_pending,
            "safe_cells": sorted(calculable),
            "safe_cells_by_family": safe_by_cell,
            "aa_compare_only_validation": aa_scope["summary"],
            "check_pdd_compare_only_validation": check_pdd_scope["summary"],
            "ct_compare_only_validation": ct_scope["summary"],
            "final_pending_compare_only_validation": final_pending_scope["summary"],
            "pending_formula_table": pending,
        }

    def _is_supported_record(
        self,
        record: FormulaRecord,
        aa_scope: dict[str, Any],
        check_pdd_scope: dict[str, Any],
        ct_scope: dict[str, Any],
        final_pending_scope: dict[str, Any],
    ) -> tuple[bool, str]:
        aa_decision = self._aa_compare_only_decision(record, aa_scope)
        if aa_decision is not None:
            return aa_decision
        check_pdd_decision = self._check_pdd_compare_only_decision(record, check_pdd_scope)
        if check_pdd_decision is not None:
            return check_pdd_decision
        ct_decision = self._ct_compare_only_decision(record, ct_scope)
        if ct_decision is not None:
            return ct_decision
        final_pending_decision = self._final_pending_compare_only_decision(record, final_pending_scope)
        if final_pending_decision is not None:
            return final_pending_decision
        decision = DependencyRules.decide(record)
        if decision.calculable:
            return True, ""
        dependencies = detect_dependencies(record.formula)
        if decision.category == "external_dependency":
            return False, decision.reason
        functions = set(re.findall(r"\b([A-Z][A-Z0-9\.]*)\s*\(", record.formula.upper()))
        unsupported_functions = sorted(functions - SUPPORTED_FUNCTIONS)
        if unsupported_functions:
            return False, "Função ainda não reconhecida pelo motor: " + ", ".join(unsupported_functions)
        return False, decision.reason

    def _ct_compare_only_decision(self, record: FormulaRecord, ct_scope: dict[str, Any]) -> tuple[bool, str] | None:
        cell = record.cell.upper()
        if cell in ct_scope["safe_cells"]:
            return True, ""
        if cell in ct_scope["pending_cells"]:
            return False, ct_scope["pending_cells"][cell]
        return None

    def _final_pending_compare_only_decision(self, record: FormulaRecord, final_pending_scope: dict[str, Any]) -> tuple[bool, str] | None:
        cell = record.cell.upper()
        if cell in final_pending_scope["safe_cells"]:
            return True, ""
        if cell in final_pending_scope["pending_cells"]:
            return False, final_pending_scope["pending_cells"][cell]
        return None

    def _check_pdd_compare_only_decision(self, record: FormulaRecord, check_pdd_scope: dict[str, Any]) -> tuple[bool, str] | None:
        cell = record.cell.upper()
        if cell in check_pdd_scope["safe_cells"]:
            return True, ""
        if cell in check_pdd_scope["pending_cells"]:
            return False, check_pdd_scope["pending_cells"][cell]
        return None

    def _aa_compare_only_decision(self, record: FormulaRecord, aa_scope: dict[str, Any]) -> tuple[bool, str] | None:
        cell = record.cell.upper()
        if cell in aa_scope["safe_cells"]:
            return True, ""
        if cell in aa_scope["pending_cells"]:
            return False, aa_scope["pending_cells"][cell]
        if cell in aa_scope["unsafe_cells"]:
            return False, aa_scope["unsafe_cells"][cell]
        return None

    def _load_aa_compare_only_scope(self) -> dict[str, Any]:
        if self._aa_compare_only_scope is not None:
            return self._aa_compare_only_scope
        path = self._aa_dependency_map_path()
        empty = {
            "source_file": None,
            "safe_cells": set(),
            "pending_cells": {},
            "unsafe_cells": {},
            "missing_zero_cells": {},
            "summary": {
                "enabled": False,
                "source_file": None,
                "missing_key_report_file": None,
                "total_aa_vlookups": 0,
                "total_key_found": 0,
                "total_promoted_to_compare_only": 0,
                "total_missing_promoted_to_compare_only": 0,
                "total_missing_validated_zero_expected": 0,
                "total_missing_validated_zero_with_structural_warning": 0,
                "total_pending_missing_key": 0,
                "total_duplicate_key": 0,
                "total_blank_return": 0,
                "total_cache_mismatch": 0,
            },
        }
        if path is None:
            self._aa_compare_only_scope = empty
            return empty

        by_cell: dict[str, list[dict[str, str]]] = {}
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if not cell:
                    continue
                by_cell.setdefault(cell, []).append(row)

        safe_cells: set[str] = set()
        pending_cells: dict[str, str] = {}
        unsafe_cells: dict[str, str] = {}
        missing_zero_cells: dict[str, list[dict[str, Any]]] = {}
        missing_report = self._load_aa_missing_key_classification()
        total_key_found = 0
        total_pending_missing_key = 0
        total_duplicate_key = 0
        total_blank_return = 0
        total_cache_mismatch = 0
        total_promoted_occurrences = 0
        total_missing_promoted = 0
        total_missing_zero_expected = 0
        total_missing_zero_structural_warning = 0
        for cell, rows in by_cell.items():
            safe_rows = []
            missing_rows = []
            promotable_missing_rows = []
            for row in rows:
                key_exists = self._truthy(row.get("key_exists_in_aa"))
                duplicate = self._truthy(row.get("has_duplicate_key_in_aa"))
                blank_return = self._truthy(row.get("aa_return_empty")) and key_exists
                cache_mismatch = str(row.get("cache_compatible_with_aa_value") or "").strip().lower() == "false"
                iferror_masks_missing = self._truthy(row.get("iferror_masks_missing_key"))
                cache_zero = self._values_match(row.get("excel_cached_value"), 0)
                if key_exists:
                    total_key_found += 1
                else:
                    total_pending_missing_key += 1
                    missing_rows.append(row)
                if duplicate:
                    total_duplicate_key += 1
                if blank_return:
                    total_blank_return += 1
                if cache_mismatch:
                    total_cache_mismatch += 1
                if key_exists and not duplicate and not blank_return and not cache_mismatch:
                    safe_rows.append(row)
                if not key_exists and iferror_masks_missing and cache_zero:
                    promotable_missing_rows.append(row)
            if (safe_rows or promotable_missing_rows) and len(safe_rows) + len(promotable_missing_rows) == len(rows):
                safe_cells.add(cell)
                total_promoted_occurrences += len(rows)
                if promotable_missing_rows:
                    missing_payloads = []
                    for row in promotable_missing_rows:
                        classification = self._aa_missing_zero_classification(missing_report.get(cell, []), row)
                        if classification["risk_class"] == "validated_zero_expected":
                            total_missing_zero_expected += 1
                        else:
                            total_missing_zero_structural_warning += 1
                        total_missing_promoted += 1
                        missing_payloads.append(classification)
                    missing_zero_cells[cell] = missing_payloads
            elif missing_rows and len(missing_rows) == len(rows):
                pending_cells[cell] = "AA pendente: chave ausente na AA viva, mascarada por IFERROR(...,0)."
            elif missing_rows:
                unsafe_cells[cell] = "AA pendente: célula contém múltiplos VLOOKUPs com pelo menos uma chave ausente."
            else:
                unsafe_cells[cell] = "AA pendente: duplicidade, retorno vazio ou incompatibilidade com cache."

        self._aa_compare_only_scope = {
            "source_file": str(path),
            "safe_cells": safe_cells,
            "pending_cells": pending_cells,
            "unsafe_cells": unsafe_cells,
            "missing_zero_cells": missing_zero_cells,
            "summary": {
                "enabled": True,
                "source_file": str(path),
                "missing_key_report_file": str(self._aa_missing_key_report_path()) if self._aa_missing_key_report_path() else None,
                "total_aa_vlookups": sum(len(rows) for rows in by_cell.values()),
                "total_aa_cells": len(by_cell),
                "total_key_found": total_key_found,
                "total_promoted_to_compare_only": total_promoted_occurrences,
                "total_promoted_cells_to_compare_only": len(safe_cells),
                "total_missing_promoted_to_compare_only": total_missing_promoted,
                "total_missing_validated_zero_expected": total_missing_zero_expected,
                "total_missing_validated_zero_with_structural_warning": total_missing_zero_structural_warning,
                "total_pending_missing_key": total_pending_missing_key,
                "total_pending_missing_key_after_zero_promotion": 0 if total_missing_promoted == total_pending_missing_key else total_pending_missing_key - total_missing_promoted,
                "total_pending_missing_key_cells": len(pending_cells) + len(unsafe_cells),
                "total_duplicate_key": total_duplicate_key,
                "total_blank_return": total_blank_return,
                "total_cache_mismatch": total_cache_mismatch,
                "write_validated_released": False,
                "missing_keys_kept_pending": False,
                "missing_keys_promoted_as_iferror_zero_compare_only": True,
                "structural_warning_required": total_missing_zero_structural_warning > 0,
            },
        }
        return self._aa_compare_only_scope

    def _load_aa_missing_key_classification(self) -> dict[str, list[dict[str, str]]]:
        path = self._aa_missing_key_report_path()
        if path is None:
            return {}
        rows: dict[str, list[dict[str, str]]] = {}
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if cell:
                    rows.setdefault(cell, []).append(row)
        return rows

    def _aa_missing_zero_classification(self, rows: list[dict[str, str]], aa_map_row: dict[str, str]) -> dict[str, Any]:
        lookup_key = str(aa_map_row.get("lookup_key") or "").strip()
        matching = None
        for row in rows:
            if str(row.get("lookup_key") or "").strip() == lookup_key:
                matching = row
                break
        matching = matching or (rows[0] if rows else {})
        reason = str(matching.get("probable_reason") or "outro")
        structural_reasons = {
            "conta não encontrada no balancete/AA",
            "conta existe em 01/02, mas não chegou na AA",
            "possível problema de montagem da AA",
        }
        risk_class = "validated_zero_with_structural_warning" if reason in structural_reasons else "validated_zero_expected"
        return {
            "lookup_key": lookup_key,
            "lookup_source_cell": aa_map_row.get("lookup_source_cell"),
            "probable_reason": reason,
            "risk_class": risk_class,
            "lalur_description": matching.get("lalur_description"),
            "lalur_block": matching.get("lalur_block"),
            "appears_in_01": self._truthy(matching.get("appears_in_01")),
            "appears_in_02": self._truthy(matching.get("appears_in_02")),
            "recommendation": matching.get("recommendation") or (
                "Validado tecnicamente como zero por IFERROR; manter alerta estrutural para revisão da AA."
                if risk_class == "validated_zero_with_structural_warning"
                else "Validado tecnicamente como zero esperado por IFERROR."
            ),
        }

    def _aa_dependency_map_path(self) -> Path | None:
        if self.aa_dependency_map_file:
            return self.aa_dependency_map_file
        candidates = sorted(
            self.exports_dir.glob("lalur_aa_vlookup_dependency_map_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _aa_missing_key_report_path(self) -> Path | None:
        if self.aa_missing_key_report_file:
            return self.aa_missing_key_report_file
        candidates = sorted(
            self.exports_dir.glob("lalur_aa_missing_keys_report_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _load_check_pdd_compare_only_scope(self) -> dict[str, Any]:
        if self._check_pdd_compare_only_scope is not None:
            return self._check_pdd_compare_only_scope
        path = self._check_pdd_map_path()
        empty = {
            "source_file": None,
            "safe_cells": set(),
            "pending_cells": {},
            "summary": {
                "enabled": False,
                "source_file": None,
                "total_check_pdd_formulas": 0,
                "total_promoted_to_compare_only": 0,
                "total_pending_risky_pattern": 0,
                "write_validated_released": False,
            },
        }
        if path is None:
            self._check_pdd_compare_only_scope = empty
            return empty

        safe_cells: set[str] = set()
        pending_cells: dict[str, str] = {}
        by_pattern: Counter[str] = Counter()
        by_range: Counter[str] = Counter()
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if not cell:
                    continue
                by_pattern[str(row.get("formula_pattern") or "")] += 1
                by_range[str(row.get("check_pdd_range") or "")] += 1
                if str(row.get("risk") or "").strip().lower() == "baixo":
                    safe_cells.add(cell)
                else:
                    pending_cells[cell] = "Check PDD pendente: padrão fora da lista segura."
        self._check_pdd_compare_only_scope = {
            "source_file": str(path),
            "safe_cells": safe_cells,
            "pending_cells": pending_cells,
            "summary": {
                "enabled": True,
                "source_file": str(path),
                "total_check_pdd_formulas": len(safe_cells) + len(pending_cells),
                "total_promoted_to_compare_only": len(safe_cells),
                "total_pending_risky_pattern": len(pending_cells),
                "by_pattern": dict(sorted(by_pattern.items())),
                "by_range": dict(sorted(by_range.items())),
                "write_validated_released": False,
            },
        }
        return self._check_pdd_compare_only_scope

    def _check_pdd_map_path(self) -> Path | None:
        if self.check_pdd_map_file:
            return self.check_pdd_map_file
        candidates = sorted(
            self.exports_dir.glob("lalur_check_pdd_map_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _load_ct_compare_only_scope(self) -> dict[str, Any]:
        if self._ct_compare_only_scope is not None:
            return self._ct_compare_only_scope
        path = self._ct_map_path()
        empty = {
            "source_file": None,
            "safe_cells": set(),
            "pending_cells": {},
            "summary": {
                "enabled": False,
                "source_file": None,
                "total_ct_formulas": 0,
                "total_promoted_to_compare_only": 0,
                "total_pending_risky_pattern": 0,
                "mixed_ct_ofd_excluded": True,
                "write_validated_released": False,
            },
        }
        if path is None:
            self._ct_compare_only_scope = empty
            return empty

        safe_cells: set[str] = set()
        pending_cells: dict[str, str] = {}
        by_pattern: Counter[str] = Counter()
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if not cell:
                    continue
                by_pattern[str(row.get("formula_pattern") or "")] += 1
                if str(row.get("risk") or "").strip().lower() in {"baixo", "médio", "medio"}:
                    safe_cells.add(cell)
                else:
                    pending_cells[cell] = "CT pendente: padrão fora da lista segura."
        self._ct_compare_only_scope = {
            "source_file": str(path),
            "safe_cells": safe_cells,
            "pending_cells": pending_cells,
            "summary": {
                "enabled": True,
                "source_file": str(path),
                "total_ct_formulas": len(safe_cells) + len(pending_cells),
                "total_promoted_to_compare_only": len(safe_cells),
                "total_pending_risky_pattern": len(pending_cells),
                "mixed_ct_ofd_excluded": True,
                "by_pattern": dict(sorted(by_pattern.items())),
                "write_validated_released": False,
            },
        }
        return self._ct_compare_only_scope

    def _ct_map_path(self) -> Path | None:
        if self.ct_map_file:
            return self.ct_map_file
        candidates = sorted(
            self.exports_dir.glob("lalur_ct_map_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _load_final_pending_compare_only_scope(self) -> dict[str, Any]:
        if self._final_pending_compare_only_scope is not None:
            return self._final_pending_compare_only_scope
        path = self._final_pending_map_path()
        empty = {
            "source_file": None,
            "safe_cells": set(),
            "pending_cells": {},
            "summary": {
                "enabled": False,
                "source_file": None,
                "total_final_pending_formulas": 0,
                "total_promoted_to_compare_only": 0,
                "total_pending_risky_pattern": 0,
                "by_group": {},
                "write_validated_released": False,
                "external_sheet_engines_status": "EXTERNAL_SHEET_ENGINES_PENDING",
            },
        }
        if path is None:
            self._final_pending_compare_only_scope = empty
            return empty

        safe_cells: set[str] = set()
        pending_cells: dict[str, str] = {}
        by_group: Counter[str] = Counter()
        by_attack_order: Counter[str] = Counter()
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                cell = str(row.get("cell") or "").strip().upper()
                if not cell:
                    continue
                group = str(row.get("dependency_group") or "outras")
                by_group[group] += 1
                by_attack_order[str(row.get("attack_order") or "")] += 1
                if self._truthy(row.get("safe_compare_only_candidate")):
                    safe_cells.add(cell)
                else:
                    pending_cells[cell] = str(row.get("recommendation") or "Pendência final fora do escopo seguro.")
        self._final_pending_compare_only_scope = {
            "source_file": str(path),
            "safe_cells": safe_cells,
            "pending_cells": pending_cells,
            "summary": {
                "enabled": True,
                "source_file": str(path),
                "total_final_pending_formulas": len(safe_cells) + len(pending_cells),
                "total_promoted_to_compare_only": len(safe_cells),
                "total_pending_risky_pattern": len(pending_cells),
                "by_group": dict(sorted(by_group.items())),
                "by_attack_order": dict(sorted(by_attack_order.items())),
                "write_validated_released": False,
                "external_sheet_engines_status": "EXTERNAL_SHEET_ENGINES_PENDING",
            },
        }
        return self._final_pending_compare_only_scope

    def _final_pending_map_path(self) -> Path | None:
        if self.final_pending_map_file:
            return self.final_pending_map_file
        candidates = sorted(
            self.exports_dir.glob("lalur_final_pending_map_*.csv"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    @staticmethod
    def _truthy(value: Any) -> bool:
        return str(value or "").strip().lower() in {"true", "1", "sim", "yes"}

    def _compare_safe_formulas(
        self,
        rows: list[list[dict[str, Any]]],
        catalog: LalurFormulaCatalog,
        formula_audit: dict[str, Any],
    ) -> dict[str, Any]:
        safe_cells = set(formula_audit.get("safe_cells", []))
        records = [record for record in catalog.records if record.cell in safe_cells]
        cached_values = {record.cell: self._cell_by_address(rows, record.cell).get("cached_value") for record in records}
        context = LalurFormulaContext(
            self.base_file,
            self.base_file,
            {**self.session, "_simulate_semester_lookup": False},
            rows,
            WorkbookLoader(),
        )
        evaluator = LalurFormulaEvaluator(context)
        calculated = 0
        compared = 0
        validated = 0
        divergences: list[dict[str, Any]] = []
        not_calculated: list[dict[str, Any]] = []
        aa_scope = self._load_aa_compare_only_scope()
        aa_safe_cells = set(aa_scope["safe_cells"])
        aa_missing_zero_cells = aa_scope.get("missing_zero_cells") or {}
        aa_records = {record.cell for record in records if record.cell in aa_safe_cells}
        check_pdd_scope = self._load_check_pdd_compare_only_scope()
        check_pdd_records = {record.cell for record in records if record.cell in set(check_pdd_scope["safe_cells"])}
        ct_scope = self._load_ct_compare_only_scope()
        ct_records = {record.cell for record in records if record.cell in set(ct_scope["safe_cells"])}
        final_pending_scope = self._load_final_pending_compare_only_scope()
        final_pending_records = {record.cell for record in records if record.cell in set(final_pending_scope["safe_cells"])}
        aa_validation = {
            **aa_scope["summary"],
            "total_calculated": 0,
            "total_compared": 0,
            "total_validated": 0,
            "total_divergent": 0,
            "total_missing_zero_validated": 0,
            "total_validated_zero_expected": 0,
            "total_validated_zero_with_structural_warning": 0,
            "structural_warning_01_cases": [],
            "divergences": [],
        }
        check_pdd_validation = {
            **check_pdd_scope["summary"],
            "total_calculated": 0,
            "total_compared": 0,
            "total_validated": 0,
            "total_divergent": 0,
            "divergences": [],
            "status": "NOT_APPLICABLE",
        }
        ct_validation = {
            **ct_scope["summary"],
            "total_calculated": 0,
            "total_compared": 0,
            "total_validated": 0,
            "total_divergent": 0,
            "divergences": [],
            "status": "NOT_APPLICABLE",
        }
        final_pending_validation = {
            **final_pending_scope["summary"],
            "total_calculated": 0,
            "total_compared": 0,
            "total_validated": 0,
            "total_divergent": 0,
            "divergences": [],
            "status": "NOT_APPLICABLE",
        }
        sumif_cells = {record.cell for record in records if "SUMIF(" in record.formula.upper()}
        sumif_validation = {
            "status": "NOT_APPLICABLE",
            "total_sumif_mapped": len(sumif_cells),
            "total_sumif_calculated": 0,
            "total_sumif_validated": 0,
            "total_sumif_divergent": 0,
            "total_sumif_preserved": 0,
            "divergences": [],
        }
        try:
            for record in records:
                self._check_timeout(f"comparação {record.cell}")
                result = evaluator.evaluate(record.formula)
                if not result.supported:
                    not_calculated.append({"cell": record.cell, "formula": record.formula, "reason": result.reason})
                    continue
                calculated += 1
                if record.cell in aa_records:
                    aa_validation["total_calculated"] += 1
                if record.cell in check_pdd_records:
                    check_pdd_validation["total_calculated"] += 1
                if record.cell in ct_records:
                    ct_validation["total_calculated"] += 1
                if record.cell in final_pending_records:
                    final_pending_validation["total_calculated"] += 1
                cell = self._cell_by_address(rows, record.cell)
                cell["python_value"] = self._clean_value(result.value)
                cell["compare_only_status"] = "calculated_in_memory"
                cached = cached_values.get(record.cell)
                if cached is not None:
                    compared += 1
                    if record.cell in aa_records:
                        aa_validation["total_compared"] += 1
                    if record.cell in check_pdd_records:
                        check_pdd_validation["total_compared"] += 1
                    if record.cell in ct_records:
                        ct_validation["total_compared"] += 1
                    if record.cell in final_pending_records:
                        final_pending_validation["total_compared"] += 1
                    if self._values_match(result.value, cached):
                        validated += 1
                        if record.cell in aa_records:
                            aa_validation["total_validated"] += 1
                            for classification in aa_missing_zero_cells.get(record.cell, []):
                                aa_validation["total_missing_zero_validated"] += 1
                                if classification["risk_class"] == "validated_zero_expected":
                                    aa_validation["total_validated_zero_expected"] += 1
                                else:
                                    aa_validation["total_validated_zero_with_structural_warning"] += 1
                                if classification.get("appears_in_01") and len(aa_validation["structural_warning_01_cases"]) < 50:
                                    aa_validation["structural_warning_01_cases"].append({
                                        "cell": record.cell,
                                        **classification,
                                    })
                        if record.cell in check_pdd_records:
                            check_pdd_validation["total_validated"] += 1
                        if record.cell in ct_records:
                            ct_validation["total_validated"] += 1
                        if record.cell in final_pending_records:
                            final_pending_validation["total_validated"] += 1
                        cell["compare_only_status"] = "validated_against_excel_cache"
                        if record.cell in sumif_cells:
                            sumif_validation["total_sumif_validated"] += 1
                    else:
                        divergence = {
                            "cell": record.cell,
                            "celula": record.cell,
                            "family": record.family,
                            "familia": record.family,
                            "formula": record.formula,
                            "formula_original": record.formula,
                            "python_value": self._clean_value(result.value),
                            "valor_calculado_python": self._clean_value(result.value),
                            "excel_cached_value": self._clean_value(cached),
                            "valor_cache_excel": self._clean_value(cached),
                            "diferenca": self._difference(result.value, cached),
                            "range_usado": self._extract_lookup_range(record.formula),
                            "sheet_fonte": self._extract_source_sheet(record.formula),
                            "dependencias_detectadas": list(record.dependencies),
                            "motivo_provavel": self._probable_reason(record, result.value, cached),
                            "classificacao_erro": self._error_classification(record, result.value, cached),
                            "recomendacao_correcao": self._correction_recommendation(record, result.value, cached),
                        }
                        divergences.append(divergence)
                        if record.cell in aa_records:
                            aa_validation["total_divergent"] += 1
                            if len(aa_validation["divergences"]) < 200:
                                aa_validation["divergences"].append(divergence)
                        if record.cell in check_pdd_records:
                            check_pdd_validation["total_divergent"] += 1
                            if len(check_pdd_validation["divergences"]) < 200:
                                check_pdd_validation["divergences"].append(divergence)
                        if record.cell in ct_records:
                            ct_validation["total_divergent"] += 1
                            if len(ct_validation["divergences"]) < 200:
                                ct_validation["divergences"].append(divergence)
                        if record.cell in final_pending_records:
                            final_pending_validation["total_divergent"] += 1
                            if len(final_pending_validation["divergences"]) < 200:
                                final_pending_validation["divergences"].append(divergence)
                        if record.cell in sumif_cells:
                            sumif_validation["total_sumif_divergent"] += 1
                            if len(sumif_validation["divergences"]) < 200:
                                sumif_validation["divergences"].append(divergence)
                if record.cell in sumif_cells:
                    sumif_validation["total_sumif_calculated"] += 1
                cell["value"] = self._clean_value(result.value)
        finally:
            context.close()

        if sumif_validation["total_sumif_mapped"]:
            sumif_validation["status"] = (
                "VALIDATED_COMPARE_ONLY"
                if sumif_validation["total_sumif_calculated"] == sumif_validation["total_sumif_validated"]
                and sumif_validation["total_sumif_divergent"] == 0
                else "COMPARE_ONLY_WITH_PENDING_DIVERGENCES"
            )
        if check_pdd_validation["total_check_pdd_formulas"]:
            check_pdd_validation["status"] = (
                "VALIDATED_COMPARE_ONLY"
                if check_pdd_validation["total_calculated"] == check_pdd_validation["total_compared"] == check_pdd_validation["total_validated"]
                and check_pdd_validation["total_divergent"] == 0
                and check_pdd_validation["total_calculated"] == check_pdd_validation["total_promoted_to_compare_only"]
                else "COMPARE_ONLY_WITH_PENDING_DIVERGENCES"
            )
        if ct_validation["total_ct_formulas"]:
            ct_validation["status"] = (
                "VALIDATED_COMPARE_ONLY"
                if ct_validation["total_calculated"] == ct_validation["total_compared"] == ct_validation["total_validated"]
                and ct_validation["total_divergent"] == 0
                and ct_validation["total_calculated"] == ct_validation["total_promoted_to_compare_only"]
                else "COMPARE_ONLY_WITH_PENDING_DIVERGENCES"
            )
        if final_pending_validation["total_final_pending_formulas"]:
            final_pending_validation["status"] = (
                "VALIDATED_COMPARE_ONLY"
                if final_pending_validation["total_calculated"] == final_pending_validation["total_compared"] == final_pending_validation["total_validated"]
                and final_pending_validation["total_divergent"] == 0
                and final_pending_validation["total_calculated"] == final_pending_validation["total_promoted_to_compare_only"]
                else "COMPARE_ONLY_WITH_PENDING_DIVERGENCES"
            )

        return {
            "mode": "compare_only",
            "calculated_formulas": calculated,
            "excel_compared_formulas": compared,
            "validated_formulas": validated,
            "divergent_formulas": len(divergences),
            "divergences": divergences[:200],
            "not_calculated_safe_candidates": not_calculated[:200],
            "aa_compare_only_validation": aa_validation,
            "check_pdd_validation": check_pdd_validation,
            "ct_validation": ct_validation,
            "final_pending_validation": final_pending_validation,
            "sumif_validation": sumif_validation,
            "note": "compare_only calcula em memória e preserva todas as fórmulas no arquivo exportado.",
        }

    @staticmethod
    def _empty_comparison() -> dict[str, Any]:
        return {
            "mode": "audit_only",
            "calculated_formulas": 0,
            "excel_compared_formulas": 0,
            "validated_formulas": 0,
            "divergent_formulas": 0,
            "divergences": [],
            "not_calculated_safe_candidates": [],
            "sumif_validation": {
                "status": "NOT_APPLICABLE",
                "total_sumif_mapped": 0,
                "total_sumif_calculated": 0,
                "total_sumif_validated": 0,
                "total_sumif_divergent": 0,
                "total_sumif_preserved": 0,
                "divergences": [],
            },
            "note": "audit_only não calcula fórmulas em Python.",
        }

    @staticmethod
    def _looks_like_simple_formula(formula: str) -> bool:
        text = formula.upper().replace(" ", "")
        text = re.sub(r"'[^']+'!", "", text)
        text = re.sub(r"[A-Z0-9_ .&/ÇÃÁÉÍÓÚ-]+!", "", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"\d+(?:\.\d+)?", "NUM", text)
        return re.fullmatch(r"=[A-Z0-9_,+\-*/().:&<>=\"]+", text) is not None

    def _validate_export(
        self,
        output_workbook: Path,
        formula_map: dict[str, str],
        style_map: dict[str, int],
        pending_table: list[dict[str, Any]],
    ) -> dict[str, Any]:
        workbook = load_workbook(output_workbook, data_only=False, read_only=False, keep_vba=output_workbook.suffix.lower() == ".xlsm")
        try:
            matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, "LALUR")
            if not matched:
                raise ValueError("Sheet LALUR não encontrada no arquivo exportado.")
            sheet = workbook[matched]
            formula_mismatches = []
            formulas_replaced_by_values = 0
            for address, original_formula in formula_map.items():
                exported_formula = sheet[address].value
                if exported_formula != original_formula:
                    if not (isinstance(exported_formula, str) and exported_formula.startswith("=")):
                        formulas_replaced_by_values += 1
                    formula_mismatches.append({
                        "cell": address,
                        "original": original_formula,
                        "exported": exported_formula,
                    })
                    if len(formula_mismatches) >= 20:
                        break

            pending_cells = {item["cell"] for item in pending_table}
            unknown_preserved = sum(
                1
                for address in pending_cells
                if address in formula_map and sheet[address].value == formula_map[address]
            )
            style_mismatches = []
            checked_styles = 0
            for address, original_style in list(style_map.items())[:300]:
                checked_styles += 1
                if int(sheet[address].style_id) != original_style:
                    style_mismatches.append({
                        "cell": address,
                        "original_style_id": original_style,
                        "exported_style_id": int(sheet[address].style_id),
                    })
                    if len(style_mismatches) >= 20:
                        break

            return {
                "openpyxl_opened_without_error": True,
                "excel_repair_confirmed": False,
                "excel_repair_note": "Validação automática confirmou abertura técnica por openpyxl. Confirmação visual do Excel exige abrir o arquivo no Excel.",
                "formulas_checked": len(formula_map),
                "formula_mismatches": formula_mismatches,
                "formulas_replaced_by_values": formulas_replaced_by_values,
                "unknown_formulas_preserved": unknown_preserved,
                "pending_unknown_formula_count": len(pending_cells),
                "style_samples_checked": checked_styles,
                "style_mismatches": style_mismatches,
            }
        finally:
            workbook.close()

    @staticmethod
    def _attach_sumif_preservation_status(comparison: dict[str, Any], export_validation: dict[str, Any]) -> None:
        sumif_validation = comparison.get("sumif_validation") or {}
        mapped = int(sumif_validation.get("total_sumif_mapped") or 0)
        sumif_validation["total_sumif_preserved"] = mapped if export_validation.get("formulas_replaced_by_values") == 0 else 0
        if mapped and sumif_validation.get("status") == "VALIDATED_COMPARE_ONLY" and sumif_validation["total_sumif_preserved"] == mapped:
            sumif_validation["status"] = "VALIDATED_COMPARE_ONLY"
        comparison["sumif_validation"] = sumif_validation

    @staticmethod
    def _unique_formula_signatures(catalog: LalurFormulaCatalog) -> int:
        signatures = {LalurAuditRunner._formula_signature(record.formula) for record in catalog.records}
        return len(signatures)

    @staticmethod
    def _formula_signature(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?![A-Z])", "NUM", text)
        return text

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout na auditoria LALUR durante {stage}.")

    @staticmethod
    def _cell_by_address(rows: list[list[dict[str, Any]]], address: str) -> dict[str, Any]:
        row_number = int("".join(char for char in address if char.isdigit()) or 0)
        column_name = "".join(char for char in address if char.isalpha()).upper()
        column = 0
        for char in column_name:
            column = column * 26 + (ord(char) - 64)
        return rows[row_number - 1][column - 1]

    @staticmethod
    def _values_match(left: Any, right: Any) -> bool:
        if left in (None, "") and right in (None, ""):
            return True
        left_date = LalurAuditRunner._date_key(left)
        right_date = LalurAuditRunner._date_key(right)
        if left_date and right_date:
            return left_date == right_date
        try:
            return abs(float(left) - float(right)) <= 0.01
        except (TypeError, ValueError):
            return str(left).strip() == str(right).strip()

    @staticmethod
    def _date_key(value: Any) -> str | None:
        if hasattr(value, "date") and callable(value.date):
            try:
                return value.date().isoformat()
            except (TypeError, ValueError):
                return None
        if hasattr(value, "isoformat") and not isinstance(value, str):
            try:
                return value.isoformat()
            except (TypeError, ValueError):
                return None
        if isinstance(value, str):
            text = value.strip()
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(text, fmt).date().isoformat()
                except ValueError:
                    pass
        return None

    @staticmethod
    def _clean_value(value: Any) -> Any:
        return WorkbookLoader._clean_value(value)

    @staticmethod
    def _difference(left: Any, right: Any) -> Any:
        try:
            return float(left) - float(right)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _extract_lookup_range(formula: str) -> str | None:
        match = re.search(r"VLOOKUP\([^,]+,\s*([^,]+),", str(formula or ""), re.IGNORECASE)
        return match.group(1).strip() if match else None

    @staticmethod
    def _extract_source_sheet(formula: str) -> str | None:
        lookup_range = LalurAuditRunner._extract_lookup_range(formula)
        if not lookup_range:
            return "LALUR" if "!" not in str(formula or "") else None
        if "!" not in lookup_range:
            return lookup_range
        return lookup_range.split("!", 1)[0].strip("'")

    @staticmethod
    def _probable_reason(record: FormulaRecord, python_value: Any, cached: Any) -> str:
        if record.family.startswith("busca_semestre") and python_value in (0, 0.0) and cached not in (0, 0.0, None, ""):
            return "Lookup de semestre não encontrou a conta no range carregado pelo Python."
        if str(cached).startswith("#DIV/0"):
            return "Excel mantém erro de divisão por zero no cache."
        if record.family == "soma_subtotal":
            return "Diferença provavelmente propagada de célula dependente divergente."
        if record.family == "soma_condicional":
            return "Diferença provável em critério/range de SUMIF ou célula-fonte divergente."
        return "Diferença de cálculo em família segura precisa de inspeção pontual."

    @staticmethod
    def _error_classification(record: FormulaRecord, python_value: Any, cached: Any) -> str:
        if record.family.startswith("busca_semestre") and python_value in (0, 0.0) and cached not in (0, 0.0, None, ""):
            return "lookup não encontrado"
        if str(cached).startswith("#DIV/0"):
            return "cache do Excel com erro"
        if record.family == "soma_subtotal":
            return "efeito cascata"
        if record.family == "soma_condicional":
            return "SUMIF divergente"
        return "diferença não classificada"

    @staticmethod
    def _correction_recommendation(record: FormulaRecord, python_value: Any, cached: Any) -> str:
        if record.family.startswith("busca_semestre"):
            return "Usar leitura viva completa da sheet 01/02, sem limite de linhas do viewer."
        if str(cached).startswith("#DIV/0"):
            return "Reproduzir erro #DIV/0! quando o denominador for zero."
        if record.family == "soma_subtotal":
            return "Recalcular após corrigir células-fonte divergentes."
        if record.family == "soma_condicional":
            return "Inspecionar ranges e critério do SUMIF; manter preservado até bater com cache."
        return "Manter em divergência até análise específica."

    @staticmethod
    def _write_divergence_table(path: Path, divergences: list[dict[str, Any]]) -> None:
        if not divergences:
            return
        fields = [
            "celula",
            "formula_original",
            "familia",
            "valor_calculado_python",
            "valor_cache_excel",
            "diferenca",
            "range_usado",
            "sheet_fonte",
            "dependencias_detectadas",
            "motivo_provavel",
            "classificacao_erro",
            "recomendacao_correcao",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for item in divergences:
                row = {field: item.get(field) for field in fields}
                if isinstance(row["dependencias_detectadas"], list):
                    row["dependencias_detectadas"] = ", ".join(row["dependencias_detectadas"])
                writer.writerow(row)

    @staticmethod
    def _validation_layer_status(comparison: dict[str, Any], export_validation: dict[str, Any]) -> str:
        if (
            comparison.get("mode") == "compare_only"
            and comparison.get("calculated_formulas") == comparison.get("excel_compared_formulas") == comparison.get("validated_formulas")
            and comparison.get("divergent_formulas") == 0
            and export_validation.get("formulas_replaced_by_values") == 0
        ):
            return "VALIDATED_COMPARE_ONLY"
        if comparison.get("mode") == "compare_only":
            return "COMPARE_ONLY_WITH_PENDING_DIVERGENCES"
        return "AUDIT_ONLY"

    @staticmethod
    def _lalur_compare_only_module_status(
        catalog: LalurFormulaCatalog,
        comparison: dict[str, Any],
        export_validation: dict[str, Any],
    ) -> str:
        if (
            comparison.get("mode") == "compare_only"
            and comparison.get("validated_formulas") == catalog.total_formulas
            and comparison.get("divergent_formulas") == 0
            and export_validation.get("formulas_replaced_by_values") == 0
        ):
            return "LALUR_COMPARE_ONLY_COMPLETE"
        if comparison.get("mode") == "compare_only":
            return "LALUR_COMPARE_ONLY_IN_PROGRESS"
        return "AUDIT_ONLY"

    @staticmethod
    def _coverage_milestone(
        formula_audit: dict[str, Any],
        comparison: dict[str, Any],
        export_validation: dict[str, Any],
        validation_layer_status: str,
    ) -> dict[str, Any]:
        return {
            "status": validation_layer_status,
            "python_calculable_formulas": formula_audit.get("python_calculable_formulas", 0),
            "calculated_formulas": comparison.get("calculated_formulas", 0),
            "excel_compared_formulas": comparison.get("excel_compared_formulas", 0),
            "validated_formulas": comparison.get("validated_formulas", 0),
            "divergent_formulas": comparison.get("divergent_formulas", 0),
            "formulas_replaced_by_values": export_validation.get("formulas_replaced_by_values", 0),
            "write_validated_released": False,
        }

    @classmethod
    def _summarize_pending(cls, pending_table: list[dict[str, Any]]) -> dict[str, Any]:
        groups: dict[str, dict[str, Any]] = {}
        requested_category_totals = {
            "dependência externa": 0,
            "fórmula ainda sem regra Python": 0,
            "função Excel não suportada": 0,
            "referência a sheet ainda não migrada": 0,
            "fórmula especial de alto risco": 0,
        }
        for item in pending_table:
            primary_group = cls._pending_primary_group(item)
            if cls._has_unmigrated_sheet_reference(item):
                requested_category_totals["referência a sheet ainda não migrada"] += 1
                requested_category_totals["dependência externa"] += 1
            elif "Função ainda não reconhecida" in str(item.get("motivo") or ""):
                requested_category_totals["função Excel não suportada"] += 1
            elif primary_group == "fórmula especial de alto risco":
                requested_category_totals["fórmula especial de alto risco"] += 1
            else:
                requested_category_totals["fórmula ainda sem regra Python"] += 1
            group = groups.setdefault(primary_group, {
                "quantidade": 0,
                "exemplos_celulas": [],
                "familias": {},
                "sheets_envolvidas": set(),
                "risco": cls._pending_risk(primary_group),
                "recomendacao_proxima_acao": cls._pending_recommendation(primary_group),
            })
            group["quantidade"] += 1
            if len(group["exemplos_celulas"]) < 12:
                group["exemplos_celulas"].append(item.get("cell"))
            family = item.get("familia") or "sem_familia"
            group["familias"][family] = group["familias"].get(family, 0) + 1
            for sheet in cls._pending_sheets(item):
                group["sheets_envolvidas"].add(sheet)

        normalized_groups = {}
        for group_name, payload in groups.items():
            normalized_groups[group_name] = {
                **payload,
                "sheets_envolvidas": sorted(payload["sheets_envolvidas"]),
                "familias": dict(sorted(payload["familias"].items())),
            }

        return {
            "total_pendencias": len(pending_table),
            "requested_category_totals": requested_category_totals,
            "groups": dict(sorted(normalized_groups.items())),
            "next_step_recommendation": "Priorizar fórmulas ainda sem regra Python nas famílias internas antes de liberar qualquer write_validated.",
        }

    @staticmethod
    def _pending_primary_group(item: dict[str, Any]) -> str:
        reason = str(item.get("motivo") or "")
        family = str(item.get("familia") or "")
        if "Função ainda não reconhecida" in reason:
            return "função Excel não suportada"
        if LalurAuditRunner._has_unmigrated_sheet_reference(item):
            return "referência a sheet ainda não migrada"
        if family in {"vlookup_contabil", "soma_condicional", "dependencia_especial", "conciliacao", "iferror"}:
            return "fórmula especial de alto risco"
        return "fórmula ainda sem regra Python"

    @staticmethod
    def _has_unmigrated_sheet_reference(item: dict[str, Any]) -> bool:
        reason = str(item.get("motivo") or "")
        if reason.startswith("Dependência externa"):
            return True
        dependencies = set(item.get("dependencias_detectadas") or [])
        allowed = {"SEMESTRE01", "SEMESTRE02", "AA"}
        return bool(dependencies - allowed)

    @staticmethod
    def _pending_sheets(item: dict[str, Any]) -> list[str]:
        dependencies = list(item.get("dependencias_detectadas") or [])
        sheets = set(dep for dep in dependencies if dep not in {"SEMESTRE01", "SEMESTRE02"})
        reason = str(item.get("motivo") or "")
        if reason.startswith("Dependência externa"):
            _, _, raw_deps = reason.partition(":")
            sheets.update(dep.strip() for dep in raw_deps.split(",") if dep.strip())
        return sorted(sheet for sheet in sheets if sheet)

    @staticmethod
    def _pending_risk(group: str) -> str:
        if group in {"referência a sheet ainda não migrada", "fórmula especial de alto risco"}:
            return "alto"
        if group == "função Excel não suportada":
            return "médio"
        return "médio"

    @staticmethod
    def _pending_recommendation(group: str) -> str:
        if group == "referência a sheet ainda não migrada":
            return "Migrar primeiro a sheet de origem ou manter a fórmula preservada até existir motor próprio validado."
        if group == "função Excel não suportada":
            return "Implementar a função Excel isoladamente com testes pequenos antes de habilitar cálculo em bloco."
        if group == "fórmula especial de alto risco":
            return "Mapear caso a caso, validar dependências e só então promover para família calculável."
        return "Criar regra Python para a família, rodar compare_only e exigir divergência zero."

    @staticmethod
    def _write_pending_table(path: Path, pending_table: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "familia",
            "grupo_pendencia",
            "formula_original",
            "motivo",
            "dependencias_detectadas",
            "sheets_envolvidas",
            "impacto_estimado",
            "status",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for item in pending_table:
                row = {field: item.get(field) for field in fields}
                row["grupo_pendencia"] = LalurAuditRunner._pending_primary_group(item)
                dependencies = item.get("dependencias_detectadas") or []
                row["dependencias_detectadas"] = ", ".join(dependencies)
                row["sheets_envolvidas"] = ", ".join(LalurAuditRunner._pending_sheets(item))
                writer.writerow(row)

    @classmethod
    def _no_rule_pattern_report(cls, pending_table: list[dict[str, Any]]) -> dict[str, Any]:
        target = [item for item in pending_table if cls._pending_primary_group(item) == "fórmula ainda sem regra Python"]
        groups: dict[str, dict[str, Any]] = {}
        for item in target:
            formula = str(item.get("formula_original") or "")
            pattern = cls._formula_pattern(formula)
            group = groups.setdefault(pattern, {
                "padrao_formula": pattern,
                "quantidade": 0,
                "funcoes_excel_usadas": set(),
                "usa_so_lalur": True,
                "depende_outra_sheet": False,
                "usa_referencia_simples": False,
                "usa_range": False,
                "usa_sinal_negativo": False,
                "usa_arredondamento": False,
                "usa_condicional": False,
                "familias": {},
                "exemplos_celulas": [],
            })
            group["quantidade"] += 1
            functions = cls._formula_functions(formula)
            group["funcoes_excel_usadas"].update(functions)
            depends_sheet = "!" in formula
            group["usa_so_lalur"] = group["usa_so_lalur"] and not depends_sheet
            group["depende_outra_sheet"] = group["depende_outra_sheet"] or depends_sheet
            group["usa_referencia_simples"] = group["usa_referencia_simples"] or bool(re.search(r"\$?[A-Z]{1,3}\$?\d+", formula.upper()))
            group["usa_range"] = group["usa_range"] or bool(re.search(r"\$?[A-Z]{1,3}\$?\d+\s*:\s*\$?[A-Z]{1,3}\$?\d+|\$?[A-Z]{1,3}\s*:\s*\$?[A-Z]{1,3}", formula.upper()))
            compact = formula.replace(" ", "")
            group["usa_sinal_negativo"] = group["usa_sinal_negativo"] or compact.startswith("=-") or bool(re.search(r"[(,+\-*/]-\$?[A-Z]{1,3}\$?\d+", compact))
            group["usa_arredondamento"] = group["usa_arredondamento"] or "ROUND" in formula.upper()
            group["usa_condicional"] = group["usa_condicional"] or bool(re.search(r"\bIF\s*\(", formula.upper()))
            family = str(item.get("familia") or "sem_familia")
            group["familias"][family] = group["familias"].get(family, 0) + 1
            if len(group["exemplos_celulas"]) < 12:
                group["exemplos_celulas"].append(item.get("cell"))

        normalized = []
        for payload in groups.values():
            functions = sorted(payload.pop("funcoes_excel_usadas"))
            risk, recommendation = cls._pattern_risk_recommendation(payload, functions)
            normalized.append({
                **payload,
                "funcoes_excel_usadas": functions,
                "risco": risk,
                "recomendacao": recommendation,
            })
        normalized.sort(key=lambda item: ({"baixo": 0, "médio": 1, "alto": 2}.get(item["risco"], 9), -item["quantidade"], item["padrao_formula"]))
        return {
            "total_formulas_sem_regra_python": len(target),
            "total_padroes": len(normalized),
            "groups": normalized,
        }

    @staticmethod
    def _formula_pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"'[^']+'!", "SHEET!", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?(?![A-Z])", "NUM", text)
        return text

    @staticmethod
    def _formula_functions(formula: str) -> list[str]:
        return sorted(set(re.findall(r"\b([A-Z][A-Z0-9\.]*)\s*\(", str(formula or "").upper())))

    @staticmethod
    def _pattern_risk_recommendation(payload: dict[str, Any], functions: list[str]) -> tuple[str, str]:
        if payload["depende_outra_sheet"] or any(function in {"VLOOKUP", "INDIRECT", "SUMIF", "IFERROR"} for function in functions):
            return "alto", "Manter pendente até mapear dependência/risco específico."
        if payload["usa_condicional"] or payload["usa_range"] or any(function not in {"ROUND"} for function in functions):
            return "médio", "Promover em subgrupo pequeno no compare_only com divergência zero."
        return "baixo", "Subgrupo candidato para próxima promoção segura no compare_only."

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name
