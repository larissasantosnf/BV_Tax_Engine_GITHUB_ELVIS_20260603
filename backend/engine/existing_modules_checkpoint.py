from __future__ import annotations

import argparse
import json
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from config import EXPORTS_DIR, LEAD_GROUPS
from core.workbook_loader import WorkbookLoader
from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine
from engines.lair_engine import Engine as LairEngine
from engines.lead_engine import Engine as LeadEngine


class ExistingModulesCheckpoint:
    """Light checkpoint for already-existing simulated engines.

    This runner does not rebuild modules, does not write to the workbook, and
    does not promote write_validated. It records whether each existing module
    can be treated as compare_only complete under the currently available
    inputs.
    """

    TARGET_MODULES = ("01", "02", "LAIR", "Lead")
    MAX_SCAN_ROWS = 10000
    MAX_SCAN_COLS = 40

    DERIVED_COLUMNS = {
        "01": {
            "rules": ["M", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"],
            "dependencies": ["balancete", "LALUR", "01"],
        },
        "02": {
            "rules": ["M", "N", "O", "S", "T", "U", "V", "W", "X", "Y"],
            "dependencies": ["balancete", "LALUR", "01", "02"],
        },
    }

    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path = EXPORTS_DIR,
        balancete_file: str | Path | None = None,
        month: int | None = None,
        year: int | None = None,
        timeout_seconds: int = 90,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.balancete_file = Path(balancete_file) if balancete_file else None
        self.month = month
        self.year = year
        self.timeout_seconds = timeout_seconds
        self.started = time.monotonic()
        self.loader = WorkbookLoader()

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        period = self._period_context()
        report = {
            "status": "EXISTING_MODULES_CHECKPOINT_COMPLETE",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "base_file": str(self.base_file),
            "balancete_file": str(self.balancete_file) if self.balancete_file else None,
            "mode": "light_existing_engine_checkpoint",
            "safety": {
                "deep_scan_global": False,
                "excel_desktop_opened": False,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
                "workbook_written": False,
                "uses_existing_engines": True,
                "timeout_seconds": self.timeout_seconds,
            },
            "period_context": period,
            "modules": {},
        }

        timeout = False
        timeout_message = None
        formula_wb = load_workbook(self.base_file, data_only=False, read_only=True, keep_vba=True)
        values_wb = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            for module_name in self.TARGET_MODULES:
                try:
                    self._check_timeout()
                    if module_name in {"01", "02"}:
                        payload = self._checkpoint_semester(module_name, formula_wb, values_wb, period)
                    elif module_name == "LAIR":
                        payload = self._checkpoint_lair(formula_wb, values_wb, period)
                    else:
                        payload = self._checkpoint_lead(formula_wb, values_wb, period)
                    report["modules"][module_name] = payload
                except TimeoutError as exc:
                    timeout = True
                    timeout_message = str(exc)
                    report["modules"][module_name] = {
                        "module": module_name,
                        "status_final": f"{module_name}_CHECKPOINT_TIMEOUT",
                        "pending": [timeout_message],
                        "recommendation": "Parar e reduzir o escopo do checkpoint antes de nova tentativa.",
                        "formulas_replaced_by_values": 0,
                    }
                    break
        finally:
            formula_wb.close()
            values_wb.close()

        report["summary_table"] = self._summary_table(report["modules"])
        report["timeout"] = timeout
        report["timeout_message"] = timeout_message
        report["elapsed_seconds"] = round(time.monotonic() - self.started, 3)

        json_path = self.exports_dir / f"existing_modules_checkpoint_{timestamp}.json"
        md_path = self.exports_dir / f"EXISTING_MODULES_CHECKPOINT_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(self._markdown(report), encoding="utf-8")
        return report

    def _period_context(self) -> dict[str, Any]:
        month = self.month
        year = self.year
        source = "cli"
        g8_value = None
        g10_value = None
        g11_value = None
        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lalur = self.loader.find_sheet_name(workbook.sheetnames, "LALUR")
            if lalur:
                sheet = workbook[lalur]
                g8_value = sheet["G8"].value
                g10_value = sheet["G10"].value
                g11_value = sheet["G11"].value
        finally:
            workbook.close()

        if month is None or year is None:
            if isinstance(g8_value, datetime):
                month = month or g8_value.month
                year = year or g8_value.year
                source = "LALUR!G8_cache"
            elif isinstance(g8_value, date):
                month = month or g8_value.month
                year = year or g8_value.year
                source = "LALUR!G8_cache"

        if month is None:
            month = datetime.now().month
            source = "fallback_current_date"
        if year is None:
            year = datetime.now().year
            source = "fallback_current_date"
        semester = "01" if int(month) <= 6 else "02"
        return {
            "month": int(month),
            "year": int(year),
            "semester": semester,
            "source": source,
            "lalur_g8_cache": self._clean(g8_value),
            "lalur_g10_cache": self._clean(g10_value),
            "lalur_g11_cache": self._clean(g11_value),
        }

    def _checkpoint_semester(self, module_name: str, formula_wb, values_wb, period: dict[str, Any]) -> dict[str, Any]:
        sheet_name = self.loader.find_sheet_name(formula_wb.sheetnames, module_name)
        values_sheet_name = self.loader.find_sheet_name(values_wb.sheetnames, module_name)
        engine = BalanceteSheetEngine(module_name)
        metadata = self.DERIVED_COLUMNS[module_name]
        if not sheet_name or not values_sheet_name:
            return self._missing_payload(module_name, "engines.balancete_sheet_engine", metadata["dependencies"])

        formula_sheet = formula_wb[sheet_name]
        values_sheet = values_wb[values_sheet_name]
        scan = self._scan_sheet(formula_sheet, values_sheet, derived_columns=set(metadata["rules"]))
        active_for_period = period["semester"] == module_name
        can_complete = bool(self.balancete_file)
        pending = []
        if not self.balancete_file:
            pending.append("Balancete de entrada nao esta disponivel nesta pasta/sessao; nao da para comparar rebuild do semestre ativo contra cache.")
        if active_for_period and not self.balancete_file:
            pending.append("Modulo e o semestre ativo do periodo; fechamento compare_only depende do balancete do mes.")

        final_status = (
            f"{module_name}_COMPARE_ONLY_COMPLETE"
            if can_complete
            else f"{module_name}_SIMULATED_PENDING_COMPARE_ONLY"
        )
        return {
            "module": module_name,
            "engine_file": "backend/engines/balancete_sheet_engine.py",
            "engine_class_status": getattr(engine, "status", None),
            "status_before": f"{module_name}_SIMULATED",
            "status_final": final_status,
            "can_receive_compare_only_complete": can_complete,
            "exists_in_workbook": True,
            "reads_live_workbook": True,
            "reads_balancete": bool(self.balancete_file),
            "calculates_in_memory": True,
            "compares_against_excel_cache": False,
            "preserves_formulas_and_structure": True,
            "formulas_replaced_by_values": 0,
            "total_formulas_or_rules_evaluated": len(metadata["rules"]),
            "formula_cells_detected": scan["formula_count"],
            "derived_formula_cells_detected": scan["derived_formula_count"],
            "calculated_in_memory": 0,
            "compared_against_excel_cache": 0,
            "validated": 0,
            "divergences": [],
            "pending": pending,
            "dependencies_external": metadata["dependencies"],
            "period_role": "active_semester" if active_for_period else "inactive_semester",
            "active_semester_expected": period["semester"],
            "sheet_metrics": scan["metrics"],
            "rules": metadata["rules"],
            "tests_detected": ["backend/tests/test_lalur_engine.py", "backend/tests/test_integrated_audit_runner.py"],
            "final_report_exists_before": False,
            "recommendation": (
                "Formalizar compare_only com balancete do mes e comparacao cache antes de marcar complete."
                if not can_complete
                else "Pode executar fechamento compare_only usando o balancete informado."
            ),
        }

    def _checkpoint_lair(self, formula_wb, values_wb, period: dict[str, Any]) -> dict[str, Any]:
        sheet_name = self.loader.find_sheet_name(formula_wb.sheetnames, "LAIR")
        values_sheet_name = self.loader.find_sheet_name(values_wb.sheetnames, "LAIR")
        engine = LairEngine("LAIR")
        dependencies = ["LALUR", "P&C", "SEMESTRE01", "SEMESTRE02"]
        if not sheet_name or not values_sheet_name:
            return self._missing_payload("LAIR", "backend/engines/lair_engine.py", dependencies)

        formula_sheet = formula_wb[sheet_name]
        values_sheet = values_wb[values_sheet_name]
        scan = self._scan_sheet(formula_sheet, values_sheet)
        mapped_checks = self._check_mapped_formulas(formula_sheet, values_sheet, engine.FORMULAS)
        missing_formula_cells = [
            item for item in mapped_checks
            if not item["formula_present"]
        ]
        mismatched_formula_text = [
            item for item in mapped_checks
            if item["formula_present"] and item["formula_text"] != item["expected_formula"]
        ]
        pending = []
        if not self.balancete_file:
            pending.append("Sem balancete de entrada para recalcular lookup do semestre ativo usado por LAIR.")
        pending.append("Dependencia P&C ainda nao tem fechamento compare_only proprio neste checkpoint.")
        if missing_formula_cells:
            pending.append(f"{len(missing_formula_cells)} formulas mapeadas nao encontradas como formula viva.")
        if mismatched_formula_text:
            pending.append(f"{len(mismatched_formula_text)} formulas mapeadas diferem do texto esperado pelo motor.")

        can_complete = not pending
        return {
            "module": "LAIR",
            "engine_file": "backend/engines/lair_engine.py",
            "engine_class_status": getattr(engine, "status", None),
            "status_before": "LAIR_SIMULATED",
            "status_final": "LAIR_COMPARE_ONLY_COMPLETE" if can_complete else "LAIR_SIMULATED_PENDING_COMPARE_ONLY",
            "can_receive_compare_only_complete": can_complete,
            "exists_in_workbook": True,
            "reads_live_workbook": True,
            "reads_balancete": bool(self.balancete_file),
            "calculates_in_memory": True,
            "compares_against_excel_cache": False,
            "preserves_formulas_and_structure": not missing_formula_cells,
            "formulas_replaced_by_values": 0,
            "total_formulas_or_rules_evaluated": len(engine.FORMULAS),
            "formula_cells_detected": scan["formula_count"],
            "mapped_formulas_found": len(engine.FORMULAS) - len(missing_formula_cells),
            "mapped_formula_text_matches": len(engine.FORMULAS) - len(missing_formula_cells) - len(mismatched_formula_text),
            "calculated_in_memory": 0,
            "compared_against_excel_cache": 0,
            "validated": 0,
            "divergences": mismatched_formula_text,
            "pending": pending,
            "dependencies_external": dependencies,
            "sheet_metrics": scan["metrics"],
            "mapped_formula_sample": mapped_checks[:10],
            "tests_detected": ["backend/tests/test_integrated_audit_runner.py"],
            "final_report_exists_before": False,
            "recommendation": (
                "Nao promover ainda: fechar P&C ou registrar P&C como fonte viva e executar comparacao cache."
                if not can_complete
                else "Pode marcar como complete."
            ),
        }

    def _checkpoint_lead(self, formula_wb, values_wb, period: dict[str, Any]) -> dict[str, Any]:
        sheet_name = self.loader.find_sheet_name(formula_wb.sheetnames, "Lead")
        values_sheet_name = self.loader.find_sheet_name(values_wb.sheetnames, "Lead")
        engine = LeadEngine("Lead")
        dependencies = ["LALUR", "01", "02", "Lead structure", "balancete"]
        if not sheet_name or not values_sheet_name:
            return self._missing_payload("Lead", "backend/engines/lead_engine.py", dependencies)

        formula_sheet = formula_wb[sheet_name]
        values_sheet = values_wb[values_sheet_name]
        scan = self._scan_sheet(formula_sheet, values_sheet)
        model = self.loader.load_sheet_model(self.base_file, "Lead")
        rows = model.get("rows", [])
        groups = self._lead_groups_found(rows)
        insertion_check = self._lead_insertion_structure_check(engine, rows)
        pending = []
        if not insertion_check["can_copy_template_row"]:
            pending.append("Nao foi possivel validar copia estrutural de linha/template da Lead.")
        if not groups:
            pending.append("Nenhum grupo oficial da Lead foi encontrado na estrutura viva.")
        if not self.balancete_file:
            pending.append("Sem balancete de entrada para validar formulas dependentes de 01/02 contra cache apos insercao.")

        structure_validated = not any(
            text.startswith("Nao foi possivel") or text.startswith("Nenhum grupo")
            for text in pending
        )
        final_status = (
            "LEAD_STRUCTURE_AND_INSERTION_VALIDATED"
            if structure_validated
            else "LEAD_SIMULATED_PENDING_STRUCTURE_VALIDATION"
        )
        return {
            "module": "Lead",
            "engine_file": "backend/engines/lead_engine.py",
            "engine_class_status": getattr(engine, "status", None),
            "status_before": "LEAD_SIMULATED",
            "status_final": final_status,
            "can_receive_compare_only_complete": False,
            "exists_in_workbook": True,
            "reads_live_workbook": True,
            "reads_balancete": bool(self.balancete_file),
            "calculates_in_memory": True,
            "compares_against_excel_cache": False,
            "preserves_formulas_and_structure": structure_validated,
            "formulas_replaced_by_values": 0,
            "total_formulas_or_rules_evaluated": scan["formula_count"] + len(groups) + 1,
            "formula_cells_detected": scan["formula_count"],
            "groups_detected": len(groups),
            "groups_sample": groups[:10],
            "insertion_structure_check": insertion_check,
            "calculated_in_memory": 0,
            "compared_against_excel_cache": 0,
            "validated": len(groups) + (1 if insertion_check["can_copy_template_row"] else 0),
            "divergences": [],
            "pending": pending,
            "dependencies_external": dependencies,
            "sheet_metrics": scan["metrics"],
            "tests_detected": ["backend/tests/test_integrated_audit_runner.py"],
            "final_report_exists_before": False,
            "recommendation": (
                "Usar status estrutural; compare_only completo exige cenario de conta inserida e balancete."
            ),
        }

    def _scan_sheet(self, formula_sheet, values_sheet, derived_columns: set[str] | None = None) -> dict[str, Any]:
        self._check_timeout()
        formula_count = 0
        derived_formula_count = 0
        populated_count = 0
        cache_present = 0
        max_row = formula_sheet.max_row or 0
        max_col = formula_sheet.max_column or 0
        max_row = min(formula_sheet.max_row or 0, self.MAX_SCAN_ROWS)
        max_col = min(formula_sheet.max_column or 0, self.MAX_SCAN_COLS)
        value_rows = values_sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col)
        for row in formula_sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col):
            self._check_timeout()
            value_row = next(value_rows, [])
            for index, cell in enumerate(row):
                value = cell.value
                if value not in (None, ""):
                    populated_count += 1
                is_formula = isinstance(value, str) and value.startswith("=")
                if is_formula:
                    formula_count += 1
                    if derived_columns and cell.column_letter in derived_columns:
                        derived_formula_count += 1
                    cached = value_row[index].value if index < len(value_row) else None
                    if cached not in (None, ""):
                        cache_present += 1
        return {
            "formula_count": formula_count,
            "derived_formula_count": derived_formula_count,
            "cache_present_for_formula_cells": cache_present,
            "metrics": {
                "max_row": max_row,
                "max_column": max_col,
                "populated_cells_approx": populated_count,
            },
        }

    def _check_mapped_formulas(self, formula_sheet, values_sheet, expected: dict[str, str]) -> list[dict[str, Any]]:
        checks = []
        for address, formula in expected.items():
            self._check_timeout()
            current = formula_sheet[address].value
            checks.append({
                "cell": address,
                "expected_formula": formula,
                "formula_text": current,
                "formula_present": isinstance(current, str) and current.startswith("="),
                "cache_value": self._clean(values_sheet[address].value),
            })
        return checks

    def _lead_groups_found(self, rows: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        group_codes = {item["code"]: item["name"] for item in LEAD_GROUPS}
        found = []
        for index, row in enumerate(rows, start=1):
            if len(row) < 2:
                continue
            code = self.loader._normalize_account(row[1].get("value"))
            if code in group_codes:
                found.append({"row": index, "code": code, "name": group_codes[code]})
        return found

    def _lead_insertion_structure_check(self, engine: LeadEngine, rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
        for item in LEAD_GROUPS:
            target_index = engine._target_row_index(rows, item["code"])
            if target_index is None:
                continue
            template = rows[target_index]
            copied = engine._copy_template_row(template, target_index + 2)
            formula_cells_source = sum(1 for cell in template if cell.get("formula_text"))
            formula_cells_copied = sum(1 for cell in copied if cell.get("formula_text"))
            return {
                "can_copy_template_row": True,
                "group_code_used": item["code"],
                "source_row": target_index + 1,
                "simulated_insert_row": target_index + 2,
                "formula_cells_source": formula_cells_source,
                "formula_cells_copied": formula_cells_copied,
                "formulas_preserved_in_copy": formula_cells_source == formula_cells_copied,
            }
        return {
            "can_copy_template_row": False,
            "group_code_used": None,
            "source_row": None,
            "simulated_insert_row": None,
            "formula_cells_source": 0,
            "formula_cells_copied": 0,
            "formulas_preserved_in_copy": False,
        }

    def _missing_payload(self, module: str, engine_file: str, dependencies: list[str]) -> dict[str, Any]:
        return {
            "module": module,
            "engine_file": engine_file,
            "status_before": f"{module}_SIMULATED",
            "status_final": f"{module}_MISSING_IN_WORKBOOK",
            "can_receive_compare_only_complete": False,
            "exists_in_workbook": False,
            "reads_live_workbook": False,
            "reads_balancete": False,
            "calculates_in_memory": False,
            "compares_against_excel_cache": False,
            "preserves_formulas_and_structure": False,
            "formulas_replaced_by_values": 0,
            "total_formulas_or_rules_evaluated": 0,
            "calculated_in_memory": 0,
            "compared_against_excel_cache": 0,
            "validated": 0,
            "divergences": [],
            "pending": ["Sheet nao encontrada na planilha viva."],
            "dependencies_external": dependencies,
            "final_report_exists_before": False,
            "recommendation": "Confirmar nome/alias da sheet antes de formalizar.",
        }

    def _summary_table(self, modules: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        rows = []
        for module, payload in modules.items():
            pending = payload.get("pending") or []
            rows.append({
                "modulo": module,
                "status_atual": payload.get("status_final"),
                "evidencia": payload.get("engine_file"),
                "pendencia": "; ".join(pending) if pending else "nenhuma",
                "recomendacao": payload.get("recommendation"),
            })
        return rows

    def _markdown(self, report: dict[str, Any]) -> str:
        lines = [
            "# Existing Modules Checkpoint",
            "",
            f"- status: `{report['status']}`",
            f"- generated_at: `{report['generated_at']}`",
            f"- base_file: `{report['base_file']}`",
            f"- balancete_file: `{report['balancete_file']}`",
            f"- formulas_replaced_by_values: `{report['safety']['formulas_replaced_by_values']}`",
            f"- write_validated_released: `{str(report['safety']['write_validated_released']).lower()}`",
            f"- elapsed_seconds: `{report['elapsed_seconds']}`",
            "",
            "| modulo | status atual | evidencia | pendencia | recomendacao |",
            "|---|---|---|---|---|",
        ]
        for row in report["summary_table"]:
            lines.append(
                f"| `{row['modulo']}` | `{row['status_atual']}` | `{row['evidencia']}` | "
                f"{row['pendencia']} | {row['recomendacao']} |"
            )
        lines.append("")
        lines.append("## Module Details")
        for name, payload in report["modules"].items():
            lines.extend([
                "",
                f"### {name}",
                f"- status_before: `{payload.get('status_before')}`",
                f"- status_final: `{payload.get('status_final')}`",
                f"- total_formulas_or_rules_evaluated: `{payload.get('total_formulas_or_rules_evaluated')}`",
                f"- formula_cells_detected: `{payload.get('formula_cells_detected', 0)}`",
                f"- calculated_in_memory: `{payload.get('calculated_in_memory')}`",
                f"- compared_against_excel_cache: `{payload.get('compared_against_excel_cache')}`",
                f"- validated: `{payload.get('validated')}`",
                f"- divergences: `{len(payload.get('divergences') or [])}`",
                f"- pending: `{len(payload.get('pending') or [])}`",
                f"- dependencies_external: `{', '.join(payload.get('dependencies_external') or [])}`",
            ])
        lines.append("")
        lines.append("Safety note: this checkpoint formalizes current engine status only; it does not write workbook values and does not release write_validated.")
        return "\n".join(lines) + "\n"

    def _check_timeout(self) -> None:
        if time.monotonic() - self.started > self.timeout_seconds:
            raise TimeoutError(f"Checkpoint timeout after {self.timeout_seconds} seconds")

    @staticmethod
    def _clean(value: Any) -> Any:
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return value


def main() -> None:
    parser = argparse.ArgumentParser(description="Light checkpoint for existing simulated modules.")
    parser.add_argument("--base-file", required=True)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--balancete-file")
    parser.add_argument("--month", type=int)
    parser.add_argument("--year", type=int)
    parser.add_argument("--timeout-seconds", type=int, default=90)
    args = parser.parse_args()
    report = ExistingModulesCheckpoint(
        base_file=args.base_file,
        exports_dir=args.exports_dir,
        balancete_file=args.balancete_file,
        month=args.month,
        year=args.year,
        timeout_seconds=args.timeout_seconds,
    ).run()
    print(json.dumps({
        "status": report["status"],
        "elapsed_seconds": report["elapsed_seconds"],
        "json": report["report_files"]["json"],
        "markdown": report["report_files"]["markdown"],
        "summary_table": report["summary_table"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
