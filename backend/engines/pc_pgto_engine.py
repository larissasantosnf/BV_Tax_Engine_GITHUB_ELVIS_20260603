from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.worksheet.formula import ArrayFormula

from engines.partial_formula_engine import (
    PartialFormulaSheetEngine,
    SafeFormulaEvaluator,
    as_datetime,
    compatible,
    formula_dependencies,
)


def _payment_fields_for_month(month: int) -> list[dict[str, Any]]:
    return [
        {
            "field": f"pis_fonte_{month:02d}",
            "tax": "PIS",
            "kind": "fonte",
            "label": "PIS Fonte / retencao",
            "month": month,
            "cell": f"F{13 + month}",
        },
        {
            "field": f"pis_dcomp_{month:02d}",
            "tax": "PIS",
            "kind": "dcomp",
            "label": "PIS DCOMP",
            "month": month,
            "cell": f"G{13 + month}",
        },
        {
            "field": f"pis_darf_{month:02d}",
            "tax": "PIS",
            "kind": "darf",
            "label": "PIS DARF",
            "month": month,
            "cell": f"H{13 + month}",
        },
        {
            "field": f"cofins_fonte_{month:02d}",
            "tax": "COFINS",
            "kind": "fonte",
            "label": "COFINS Fonte / retencao",
            "month": month,
            "cell": f"F{45 + month}",
        },
        {
            "field": f"cofins_dcomp_{month:02d}",
            "tax": "COFINS",
            "kind": "dcomp",
            "label": "COFINS DCOMP",
            "month": month,
            "cell": f"G{45 + month}",
        },
        {
            "field": f"cofins_darf_{month:02d}",
            "tax": "COFINS",
            "kind": "darf",
            "label": "COFINS DARF",
            "month": month,
            "cell": f"H{45 + month}",
        },
    ]


PC_PGTO_INPUT_CATALOG = [
    field
    for month in range(1, 13)
    for field in _payment_fields_for_month(month)
]
PC_PGTO_PRIOR_YEAR_PENDING_CELLS = ["F37", "F69"]


class Engine(PartialFormulaSheetEngine):
    status = "PC_PGTO_ENGINE_DIAGNOSED"
    partial_status = "PC_PGTO_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "PC_PGTO_ENGINE_DIAGNOSED"
    not_treatment_message = (
        "P&C PGTO nao esta liberada como destino de tratamento; "
        "a sheet controla pagamentos de PIS/COFINS por formulas e inputs manuais mensais."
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
        if fast_mode:
            inputs = self._session_inputs(session)
            active_month = self._session_month(session) or 1
            flow = self._flow_without_workbook(inputs, _payment_fields_for_month(active_month), active_month)
            diagnostic = self._skipped_formula_diagnostic("PC_PGTO_DIAGNOSTIC_SKIPPED_IN_FAST_VIEW_MODE", fast_mode)
        else:
            flow = self._manual_payment_flow(base_file, session)
            diagnostic = self._formula_diagnostic(base_file)
        updated = result["updated_totals"]
        updated["calculation_nature"] = "MANUAL_PAYMENT_INPUT_ENGINE + FORMULA_CALCULATION_ENGINE"
        updated["treatment_destination_enabled"] = False
        updated["append_generic_enabled"] = False
        updated["manual_payment_input_flow"] = flow
        updated["manual_payment_input_status"] = (
            "PC_PGTO_MANUAL_INPUT_FLOW_VALIDATED"
            if flow["applied_count"] > 0
            else "PC_PGTO_MANUAL_INPUTS_MAPPED"
        )
        updated["manual_input_fields_pending"] = "PC_PGTO_UI_INPUT_FIELDS_PENDING"
        updated["export_materialization_pending"] = "PC_PGTO_EXPORT_MATERIALIZATION_PENDING"
        updated["prior_year_input_pending"] = "PC_PGTO_PRIOR_YEAR_INPUT_PENDING_BUSINESS_CONFIRMATION"
        updated["formula_diagnostic"] = diagnostic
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
            result["updated_totals"]["module_status"] = result["status"]
            return
        text_total = int(partial.get("total_formulas") or 0)
        text_validated = int(partial.get("validated") or 0)
        text_pending = int(partial.get("pending_count") or 0)
        text_divergent = int(partial.get("divergent_count") or 0)
        array_total = int(diagnostic.get("array_formula_count") or 0)
        array_validated = int(diagnostic.get("array_validated_count") or 0)
        array_pending = int(diagnostic.get("array_pending_count") or 0)
        array_divergent = int(diagnostic.get("array_divergent_count") or 0)
        physical_total = text_total + array_total
        validated = text_validated + array_validated
        pending = text_pending + array_pending + array_divergent
        divergent = text_divergent + array_divergent
        if physical_total and validated == physical_total and pending == 0 and divergent == 0:
            result["status"] = "PC_PGTO_COMPARE_ONLY_COMPLETE"
        elif divergent == 0 and validated:
            result["status"] = "PC_PGTO_COMPARE_ONLY_PENDING_DEPENDENCY"
        else:
            result["status"] = "PC_PGTO_PARTIAL_ENGINE_VALIDATED"
        result["updated_totals"]["module_status"] = result["status"]

    def _manual_payment_flow(self, base_file: str | Path, session: dict[str, Any]) -> dict[str, Any]:
        inputs = self._session_inputs(session)
        active_month = self._session_month(session) or 1
        active_fields = _payment_fields_for_month(active_month)
        if not Path(base_file).exists():
            return self._flow_without_workbook(inputs, active_fields, active_month)
        workbook = load_workbook(base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            sheet_name = self.loader.find_sheet_name(workbook.sheetnames, self.sheet_name)
            if not sheet_name:
                return self._flow_without_workbook(inputs, active_fields, active_month)
            ws = workbook[sheet_name]
            fields = []
            for field in active_fields:
                old_value = ws[field["cell"]].value
                provided, new_value = self._provided_value(inputs, field)
                effective_value = new_value if provided else old_value
                fields.append(self._field_payload(sheet_name, field, old_value, new_value if provided else None, effective_value, provided))
            return self._flow_payload(fields, active_month)
        finally:
            workbook.close()

    def _flow_without_workbook(self, inputs: dict[str, Any], active_fields: list[dict[str, Any]], active_month: int) -> dict[str, Any]:
        fields = []
        for field in active_fields:
            provided, new_value = self._provided_value(inputs, field)
            fields.append(self._field_payload("P&C PGTO", field, None, new_value if provided else None, new_value if provided else None, provided))
        return self._flow_payload(fields, active_month)

    @staticmethod
    def _field_payload(
        sheet_name: str,
        field: dict[str, Any],
        old_value: Any,
        new_value: Any,
        effective_value: Any,
        provided: bool,
    ) -> dict[str, Any]:
        return {
            "field": field["field"],
            "tax": field["tax"],
            "kind": field["kind"],
            "label": field["label"],
            "month": field["month"],
            "destination_cell": f"{sheet_name}!{field['cell']}",
            "origin": "manual_payment_input",
            "rule": "mensal; input informado substitui em memoria; input ausente preserva a planilha base",
            "old_value": old_value,
            "new_value": new_value,
            "effective_value": effective_value,
            "status": "manual_payment_input_applied" if provided else "manual_payment_input_preserved",
        }

    @staticmethod
    def _flow_payload(fields: list[dict[str, Any]], active_month: int) -> dict[str, Any]:
        return {
            "status": "PC_PGTO_MANUAL_INPUT_FLOW_VALIDATED"
            if any(item["status"] == "manual_payment_input_applied" for item in fields)
            else "PC_PGTO_MANUAL_INPUTS_MAPPED",
            "input_contract": "session.manual_inputs.PC_PGTO or session.manual_inputs['P&C PGTO'] or session.pc_pgto_inputs",
            "active_month": active_month,
            "field_count": len(fields),
            "applied_count": sum(1 for item in fields if item["status"] == "manual_payment_input_applied"),
            "preserved_count": sum(1 for item in fields if item["status"] == "manual_payment_input_preserved"),
            "fields": fields,
            "full_input_catalog": [
                {
                    "field": item["field"],
                    "month": item["month"],
                    "tax": item["tax"],
                    "kind": item["kind"],
                    "destination_cell": f"P&C PGTO!{item['cell']}",
                }
                for item in PC_PGTO_INPUT_CATALOG
            ],
            "prior_year_pending_cells": [
                {"cell": f"P&C PGTO!{cell}", "status": "PC_PGTO_PRIOR_YEAR_INPUT_PENDING_BUSINESS_CONFIRMATION"}
                for cell in PC_PGTO_PRIOR_YEAR_PENDING_CELLS
            ],
            "ui_pending_status": "PC_PGTO_UI_INPUT_FIELDS_PENDING",
            "export_pending_status": "PC_PGTO_EXPORT_MATERIALIZATION_PENDING",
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
            text_formula_count = 0
            array_cells = []
            array_validated = []
            array_pending = []
            array_divergences = []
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
                            array_divergences.append({**payload, "calculated_value": calculated, "reason": "cache_mismatch"})
            return {
                "text_formula_count": text_formula_count,
                "array_formula_count": len(array_cells),
                "array_formula_cells": array_cells[:80],
                "array_validated_count": len(array_validated),
                "array_pending_count": len(array_pending),
                "array_divergent_count": len(array_divergences),
                "array_validated_cells": array_validated[:80],
                "array_pending_cells": array_pending[:80],
                "array_divergences": array_divergences[:80],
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
        if "EOMONTH" in upper:
            flags.append("EOMONTH")
        if "ROUND" in upper:
            flags.append("ROUND")
        if "INDIRECT" in upper:
            flags.append("INDIRECT_DYNAMIC_REFERENCE")
        if "COLUMN" in upper:
            flags.append("COLUMN")
        if "MONTH" in upper:
            flags.append("MONTH")
        if "CHAR" in upper:
            flags.append("CHAR")
        return "+".join(flags) if flags else "ARRAY_FORMULA"

    def _formula_reference_context(self, values_wb, sheet_name: str, session: dict[str, Any]) -> dict[str, Any]:
        today_cache = self._cached_cell(values_wb, sheet_name, "B74")
        candidates: list[dict[str, Any]] = []

        def add_candidate(source: str, value: Any, note: str) -> None:
            parsed = self._coerce_reference_date(value)
            if parsed is None:
                return
            candidates.append({
                "source": source,
                "value": parsed,
                "matches_today_cache": compatible(parsed, today_cache) if today_cache not in (None, "") else None,
                "note": note,
            })

        period = session.get("period_context") or session.get("_period_context") or {}
        expected_cells = period.get("expected_period_cells") if isinstance(period, dict) else {}
        if isinstance(expected_cells, dict):
            add_candidate(
                "SelectedMonthContext.expected_period_cells.LALUR!G8",
                expected_cells.get("LALUR!G8"),
                "fechamento oficial do mes selecionado",
            )
        if isinstance(period, dict):
            add_candidate(
                "SelectedMonthContext.official_closing_date",
                period.get("official_closing_date"),
                "fechamento oficial do contexto de apuracao",
            )

        month = self._session_month(session)
        year = self._session_year(session)
        if month and year:
            add_candidate(
                "session.month_year_end",
                datetime(year, month, monthrange(year, month)[1]),
                "ultimo dia do mes/ano selecionado na sessao",
            )

        lalur_sheet = self.loader.find_sheet_name(values_wb.sheetnames, "LALUR")
        if lalur_sheet:
            add_candidate(
                "workbook_cache.LALUR!G8",
                values_wb[lalur_sheet]["G8"].value,
                "referencia viva da planilha base",
            )

        add_candidate(
            f"workbook_cache.{sheet_name}!B74",
            today_cache,
            "cache Excel da formula volatil TODAY(); usado somente se explica o proprio cache da planilha",
        )

        selected = next(
            (candidate for candidate in candidates if candidate.get("matches_today_cache") is True),
            candidates[0] if candidates else None,
        )
        return {
            "today": selected.get("value") if selected else None,
            "today_source": selected.get("source") if selected else None,
            "today_formula_cell": f"{sheet_name}!B74",
            "today_formula": "=TODAY()",
            "today_cache_value": today_cache,
            "selection_rule": "prefer_apuracao_context_when_it_matches_excel_cache_else_use_documented_workbook_volatile_cache",
            "candidates": candidates,
        }

    @staticmethod
    def _coerce_reference_date(value: Any) -> datetime | None:
        if value in (None, ""):
            return None
        if isinstance(value, datetime):
            return datetime(value.year, value.month, value.day)
        if isinstance(value, date):
            return datetime(value.year, value.month, value.day)
        try:
            return as_datetime(value)
        except Exception:
            pass
        try:
            parsed = datetime.fromisoformat(str(value))
            return datetime(parsed.year, parsed.month, parsed.day)
        except Exception:
            return None

    @staticmethod
    def _cached_cell(values_wb, sheet_name: str, cell_ref: str) -> Any:
        matched = values_wb[sheet_name] if sheet_name in values_wb.sheetnames else None
        if not matched:
            return None
        return matched[cell_ref].value

    @staticmethod
    def _session_inputs(session: dict[str, Any]) -> dict[str, Any]:
        manual_inputs = session.get("manual_inputs") or {}
        pc_inputs = (
            manual_inputs.get("PC_PGTO")
            or manual_inputs.get("P&C PGTO")
            or manual_inputs.get("PC PGTO")
            or manual_inputs.get("pc_pgto")
            or {}
        )
        direct = session.get("pc_pgto_inputs") or {}
        return {**pc_inputs, **direct}

    @staticmethod
    def _session_month(session: dict[str, Any]) -> int | None:
        period = session.get("period_context") or session.get("_period_context") or {}
        for value in (session.get("month"), session.get("mes"), period.get("official_month")):
            if value:
                try:
                    month = int(value)
                    if 1 <= month <= 12:
                        return month
                except Exception:
                    continue
        return None

    @staticmethod
    def _session_year(session: dict[str, Any]) -> int | None:
        period = session.get("period_context") or session.get("_period_context") or {}
        for value in (session.get("year"), session.get("ano"), period.get("official_year")):
            if value:
                try:
                    year = int(value)
                    if 1900 <= year <= 9999:
                        return year
                except Exception:
                    continue
        return None

    @staticmethod
    def _provided_value(inputs: dict[str, Any], field: dict[str, Any]) -> tuple[bool, Any]:
        keys = [
            field["field"],
            field["field"].replace(f"_{field['month']:02d}", f"_{field['month']}"),
            field["cell"],
            field["cell"].lower(),
            f"{field['tax'].lower()}_{field['kind']}",
            f"{field['tax'].lower()}_{field['kind']}_{field['month']:02d}",
            f"{field['tax'].lower()}_{field['kind']}_{field['month']}",
        ]
        for key in keys:
            if key in inputs and inputs[key] not in (None, ""):
                return True, inputs[key]
        return False, None

    @staticmethod
    def _apply_flow_to_rows(rows: list[list[dict[str, Any]]], flow: dict[str, Any]) -> None:
        values_by_cell = {}
        for item in flow.get("fields", []):
            cell = str(item.get("destination_cell", "")).split("!")[-1]
            if cell:
                values_by_cell[cell] = item
        for row in rows:
            for cell in row:
                item = values_by_cell.get(cell.get("address"))
                if not item:
                    continue
                cell["value"] = item["effective_value"]
                cell["origin"] = item["status"]
