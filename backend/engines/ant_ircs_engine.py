from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.worksheet.formula import ArrayFormula

from engines.partial_formula_engine import PartialFormulaSheetEngine, SafeFormulaEvaluator, compatible, formula_dependencies


ANT_IRPJ_OPTION_FIELDS = [
    {"field": f"irpj_opcao_{month:02d}", "month": month, "suggested_cell": f"G{row}", "selected_cell": f"H{row}"}
    for month, row in enumerate(range(14, 26), start=1)
]
ANT_CSLL_OPTION_FIELDS = [
    {"field": f"csll_opcao_{month:02d}", "month": month, "suggested_cell": f"H{row}", "selected_cell": f"I{row}"}
    for month, row in enumerate(range(48, 60), start=1)
]
ANT_OPTION_FIELDS = ANT_IRPJ_OPTION_FIELDS + ANT_CSLL_OPTION_FIELDS


class Engine(PartialFormulaSheetEngine):
    status = "ANT_IRCS_ENGINE_DIAGNOSED"
    partial_status = "ANT_IRCS_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "ANT_IRCS_ENGINE_DIAGNOSED"
    not_treatment_message = (
        "ANT-IRCS nao esta liberada como destino de tratamento; "
        "a sheet calcula antecipacoes IRPJ/CSLL e preserva opcao manual mensal."
    )

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        result = super().simulate(base_file, balancete_file, treatments, session)
        fast_mode = self._fast_metadata_mode(session)
        flow = (
            self._manual_option_flow_without_workbook(self._session_inputs(session), self._session_month(session))
            if fast_mode
            else self._manual_option_flow(base_file, session)
        )
        diagnostic = (
            self._skipped_formula_diagnostic("ANT_IRCS_DIAGNOSTIC_SKIPPED_IN_FAST_VIEW_MODE", fast_mode)
            if fast_mode
            else self._formula_diagnostic(base_file)
        )
        result["updated_totals"]["manual_option_flow"] = flow
        result["updated_totals"]["manual_option_status"] = (
            "ANT_IRCS_MANUAL_OPTION_FLOW_VALIDATED"
            if flow["applied_count"] > 0
            else "ANT_IRCS_MANUAL_OPTION_FLOW_MAPPED"
        )
        result["updated_totals"]["manual_option_fields_pending"] = "ANT_IRCS_UI_OPTION_FIELDS_PENDING"
        result["updated_totals"]["export_materialization_pending"] = "ANT_IRCS_EXPORT_MATERIALIZATION_PENDING"
        result["updated_totals"]["formula_diagnostic"] = diagnostic
        result["updated_totals"]["calculation_nature"] = "CALCULATION_ENGINE + MANUAL_OPTION_INPUT"
        result["updated_totals"]["treatment_destination_enabled"] = False
        result["updated_totals"]["pis_cofins_scope"] = "OUT_OF_SCOPE_FOR_ANT_IRCS"
        self._apply_flow_to_rows(result.get("rows", []), flow)
        self._reconcile_status(result, diagnostic)
        return result

    @staticmethod
    def _fast_metadata_mode(session: dict[str, Any]) -> bool:
        summary_only = not session.get("_include_rows", True) and not session.get("_evaluate_partial_formulas")
        return bool(session.get("_viewer_mode")) or summary_only

    @staticmethod
    def _skipped_formula_diagnostic(status: str, fast_mode: bool) -> dict[str, Any]:
        return {
            "status": status,
            "fast_metadata_mode": fast_mode,
            "array_formula_count": 0,
            "array_formula_cells": [],
            "text_formula_count": 0,
            "array_validated_count": 0,
            "array_pending_count": 0,
            "array_divergent_count": 0,
        }

    def _reconcile_status(self, result: dict[str, Any], diagnostic: dict[str, Any]) -> None:
        partial = result.get("updated_totals", {}).get("partial_formula_validation") or {}
        if not partial.get("enabled"):
            return
        divergences = int(partial.get("divergent_count") or 0)
        pending = int(partial.get("pending_count") or 0)
        array_pending = int(diagnostic.get("array_pending_count") or diagnostic.get("array_formula_count") or 0)
        array_validated = int(diagnostic.get("array_validated_count") or 0)
        array_total = int(diagnostic.get("array_formula_count") or 0)
        total = int(partial.get("total_formulas") or 0)
        validated = int(partial.get("validated") or 0)
        if total and validated == total and array_validated == array_total and divergences == 0 and pending == 0 and array_pending == 0:
            result["status"] = "ANT_IRCS_COMPARE_ONLY_COMPLETE"
        elif divergences == 0 and validated:
            result["status"] = "ANT_IRCS_COMPARE_ONLY_PENDING_DEPENDENCY" if array_pending else "ANT_IRCS_PARTIAL_ENGINE_VALIDATED"
        result["updated_totals"]["module_status"] = result["status"]

    def _manual_option_flow(self, base_file: str | Path, session: dict[str, Any]) -> dict[str, Any]:
        inputs = self._session_inputs(session)
        if not Path(base_file).exists():
            return self._manual_option_flow_without_workbook(inputs, self._session_month(session))
        workbook = load_workbook(base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            sheet_name = self.loader.find_sheet_name(workbook.sheetnames, self.sheet_name)
            if not sheet_name:
                return self._manual_option_flow_without_workbook(inputs, self._session_month(session))
            ws = workbook[sheet_name]
            period_month = self._session_month(session)
            options = []
            for field in ANT_OPTION_FIELDS:
                provided, new_value = self._provided_value(inputs, field)
                old_value = ws[field["selected_cell"]].value
                suggested = ws[field["suggested_cell"]].value
                selected = new_value if provided else old_value
                options.append(self._option_payload(sheet_name, field, suggested, old_value, new_value if provided else None, selected, provided, period_month))
            return self._flow_payload(options)
        finally:
            workbook.close()

    def _manual_option_flow_without_workbook(self, inputs: dict[str, Any], active_month: int | None = None) -> dict[str, Any]:
        options = []
        for field in ANT_OPTION_FIELDS:
            provided, new_value = self._provided_value(inputs, field)
            options.append(self._option_payload("ANT-IRCS", field, None, None, new_value if provided else None, new_value if provided else None, provided, active_month))
        return self._flow_payload(options)

    @staticmethod
    def _option_payload(
        sheet_name: str,
        field: dict[str, Any],
        suggested: Any,
        old_value: Any,
        new_value: Any,
        selected: Any,
        provided: bool,
        active_month: int | None,
    ) -> dict[str, Any]:
        return {
            "field": field["field"],
            "tax": "IRPJ" if field["field"].startswith("irpj_") else "CSLL",
            "month": field["month"],
            "is_active_month": field["month"] == active_month if active_month else None,
            "suggested_option_cell": f"{sheet_name}!{field['suggested_cell']}",
            "selected_option_cell": f"{sheet_name}!{field['selected_cell']}",
            "suggested_option": suggested,
            "old_selected_option": old_value,
            "new_selected_option": new_value,
            "selected_option": selected,
            "rule": "opcao mensal; input informado substitui em memoria; input ausente preserva a planilha base",
            "status": "manual_option_applied" if provided else "manual_option_preserved",
        }

    @staticmethod
    def _flow_payload(options: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "status": "ANT_IRCS_MANUAL_OPTION_FLOW_VALIDATED" if any(item["status"] == "manual_option_applied" for item in options) else "ANT_IRCS_MANUAL_OPTION_FLOW_MAPPED",
            "input_contract": "session.manual_inputs.ANT_IRCS or session.ant_ircs_options",
            "field_count": len(options),
            "applied_count": sum(1 for item in options if item["status"] == "manual_option_applied"),
            "preserved_count": sum(1 for item in options if item["status"] == "manual_option_preserved"),
            "options": options,
            "ui_pending_status": "ANT_IRCS_UI_OPTION_FIELDS_PENDING",
            "export_pending_status": "ANT_IRCS_EXPORT_MATERIALIZATION_PENDING",
            "official_workbook_written": False,
            "export_generated": False,
        }

    def _formula_diagnostic(self, base_file: str | Path) -> dict[str, Any]:
        if not Path(base_file).exists():
            return {"array_formula_count": 0, "array_formula_cells": [], "text_formula_count": 0}
        formula_wb = load_workbook(base_file, data_only=False, read_only=False, keep_vba=False)
        values_wb = load_workbook(base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            sheet_name = self.loader.find_sheet_name(formula_wb.sheetnames, self.sheet_name)
            if not sheet_name:
                return {"array_formula_count": 0, "array_formula_cells": [], "text_formula_count": 0, "array_validated_count": 0, "array_pending_count": 0}
            ws = formula_wb[sheet_name]
            values_ws = values_wb[sheet_name]
            evaluator = SafeFormulaEvaluator(values_wb, sheet_name)
            array_cells = []
            array_validated = []
            array_pending = []
            array_divergences = []
            text_formula_count = 0
            for row in ws.iter_rows():
                for cell in row:
                    value = cell.value
                    if isinstance(value, str) and value.startswith("="):
                        text_formula_count += 1
                    elif isinstance(value, ArrayFormula):
                        payload = {
                            "cell": cell.coordinate,
                            "ref": value.ref,
                            "formula": value.text,
                            "dependencies": sorted(formula_dependencies(value.text)),
                            "cache_value": values_ws[cell.coordinate].value,
                            "array_type": self._array_formula_type(value.text),
                        }
                        array_cells.append(payload)
                        try:
                            calculated = evaluator.evaluate(value.text)
                        except Exception as exc:
                            array_pending.append({**payload, "reason": type(exc).__name__, "message": str(exc)})
                            continue
                        if compatible(calculated, values_ws[cell.coordinate].value):
                            array_validated.append({**payload, "calculated_value": calculated, "status": "validated"})
                        else:
                            array_divergences.append({
                                **payload,
                                "calculated_value": calculated,
                                "reason": "cache_mismatch",
                            })
            return {
                "text_formula_count": text_formula_count,
                "array_formula_count": len(array_cells),
                "array_formula_cells": array_cells[:50],
                "array_validated_count": len(array_validated),
                "array_pending_count": len(array_pending),
                "array_divergent_count": len(array_divergences),
                "array_validated_cells": array_validated[:50],
                "array_pending_cells": array_pending[:50],
                "array_divergences": array_divergences[:50],
                "array_formula_pending_status": "PENDING_ARRAY_FORMULA_SUPPORT" if array_pending or array_divergences else None,
            }
        finally:
            formula_wb.close()
            values_wb.close()

    @staticmethod
    def _array_formula_type(formula: str) -> str:
        upper = formula.upper()
        flags = []
        if "IF(" in upper:
            flags.append("IF")
        if "INDIRECT" in upper:
            flags.append("INDIRECT_DYNAMIC_REFERENCE")
        if "SUM(" in upper:
            flags.append("SUM")
        if "ROUND" in upper:
            flags.append("ROUND")
        if "ROW(" in upper:
            flags.append("ROW")
        if "CHAR(" in upper:
            flags.append("CHAR")
        return "+".join(flags) if flags else "ARRAY_FORMULA"

    @staticmethod
    def _session_inputs(session: dict[str, Any]) -> dict[str, Any]:
        manual_inputs = session.get("manual_inputs") or {}
        ant_inputs = (
            manual_inputs.get("ANT_IRCS")
            or manual_inputs.get("ANT-IRCS")
            or manual_inputs.get("ANT IRCS")
            or manual_inputs.get("ant_ircs")
            or {}
        )
        direct = session.get("ant_ircs_options") or {}
        return {**ant_inputs, **direct}

    @staticmethod
    def _session_month(session: dict[str, Any]) -> int | None:
        for key in ("month", "mes"):
            if session.get(key):
                try:
                    return int(session[key])
                except Exception:
                    return None
        return None

    @staticmethod
    def _provided_value(inputs: dict[str, Any], field: dict[str, Any]) -> tuple[bool, Any]:
        keys = [
            field["field"],
            field["selected_cell"],
            field["selected_cell"].lower(),
            f"{field['tax'].lower()}_{field['month']:02d}" if "tax" in field else "",
            str(field["month"]),
        ]
        for key in keys:
            if key in inputs and inputs[key] not in (None, ""):
                return True, inputs[key]
        return False, None

    @staticmethod
    def _apply_flow_to_rows(rows: list[list[dict[str, Any]]], flow: dict[str, Any]) -> None:
        values_by_cell = {}
        for item in flow.get("options", []):
            cell = str(item["selected_option_cell"]).split("!")[-1]
            values_by_cell[cell] = item
        for row in rows:
            for cell in row:
                item = values_by_cell.get(cell.get("address"))
                if not item:
                    continue
                cell["value"] = item["selected_option"]
                cell["origin"] = item["status"]
