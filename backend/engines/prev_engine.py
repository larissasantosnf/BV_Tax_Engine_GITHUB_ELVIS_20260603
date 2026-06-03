from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from engines.partial_formula_engine import PartialFormulaSheetEngine, to_number


PREV_INPUT_FIELDS = [
    {"field": "remuneracao_janeiro", "month": 1, "label": "Janeiro", "cell": "C8", "limit_cell": "D8"},
    {"field": "remuneracao_fevereiro", "month": 2, "label": "Fevereiro", "cell": "C9", "limit_cell": "D9"},
    {"field": "remuneracao_marco", "month": 3, "label": "Março", "cell": "C10", "limit_cell": "D10"},
    {"field": "remuneracao_abril", "month": 4, "label": "Abril", "cell": "C11", "limit_cell": "D11"},
    {"field": "remuneracao_maio", "month": 5, "label": "Maio", "cell": "C12", "limit_cell": "D12"},
    {"field": "remuneracao_junho", "month": 6, "label": "Junho", "cell": "C13", "limit_cell": "D13"},
    {"field": "remuneracao_julho", "month": 7, "label": "Julho", "cell": "C14", "limit_cell": "D14"},
    {"field": "remuneracao_agosto", "month": 8, "label": "Agosto", "cell": "C15", "limit_cell": "D15"},
    {"field": "remuneracao_setembro", "month": 9, "label": "Setembro", "cell": "C16", "limit_cell": "D16"},
    {"field": "remuneracao_outubro", "month": 10, "label": "Outubro", "cell": "C17", "limit_cell": "D17"},
    {"field": "remuneracao_novembro", "month": 11, "label": "Novembro", "cell": "C18", "limit_cell": "D18"},
    {"field": "remuneracao_dezembro", "month": 12, "label": "Dezembro", "cell": "C19", "limit_cell": "D19"},
]


class Engine(PartialFormulaSheetEngine):
    status = "PREV_ENGINE_DIAGNOSED"
    partial_status = "PREV_PARTIAL_ENGINE_VALIDATED"
    diagnostic_status = "PREV_ENGINE_DIAGNOSED"
    not_treatment_message = (
        "PREV nao esta liberada como destino de tratamento; "
        "a sheet calcula limite de previdencia por formulas e preserva input manual/RH."
    )

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        result = super().simulate(base_file, balancete_file, treatments, session)
        flow = self._manual_input_flow(base_file, session)
        result["updated_totals"]["manual_input_flow"] = flow
        result["updated_totals"]["manual_input_status"] = (
            "PREV_MANUAL_INPUT_FLOW_VALIDATED"
            if flow["applied_count"] > 0
            else "PREV_MANUAL_INPUT_FLOW_MAPPED"
        )
        result["updated_totals"]["manual_input_fields_pending"] = "PREV_UI_INPUT_FIELDS_PENDING"
        result["updated_totals"]["export_materialization_pending"] = "PREV_EXPORT_MATERIALIZATION_PENDING"
        if session.get("_include_rows", True) and result.get("rows"):
            self._apply_flow_to_rows(result["rows"], flow)
        return result

    def _manual_input_flow(self, base_file: str | Path, session: dict[str, Any]) -> dict[str, Any]:
        inputs = self._session_inputs(session)
        if not Path(base_file).exists():
            return self._manual_input_flow_without_workbook(inputs)
        workbook = load_workbook(base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            sheet_name = self.loader.find_sheet_name(workbook.sheetnames, self.sheet_name)
            if not sheet_name:
                return self._manual_input_flow_without_workbook(inputs)
            ws = workbook[sheet_name]
            fields = []
            remuneration_values = []
            for field in PREV_INPUT_FIELDS:
                old_value = ws[field["cell"]].value
                provided, new_value = self._provided_value(inputs, field)
                effective_value = new_value if provided else old_value
                numeric_effective = self._safe_number(effective_value)
                remuneration_values.append(numeric_effective)
                fields.append({
                    "field": field["field"],
                    "interface_field": field["field"],
                    "origin": "RH_manual_input",
                    "month": field["month"],
                    "label": field["label"],
                    "destination_cell": f"{sheet_name}!{field['cell']}",
                    "limit_cell": f"{sheet_name}!{field['limit_cell']}",
                    "rule": "mensal; valor informado substitui em memoria; valor ausente preserva a planilha base; limite = remuneracao * 20%",
                    "old_value": old_value,
                    "new_value": new_value if provided else None,
                    "effective_value": effective_value,
                    "calculated_limit_20_percent": numeric_effective * 0.2,
                    "status": "manual_input_applied" if provided else "manual_input_preserved",
                })
            total_remuneration = sum(remuneration_values)
            total_limit = total_remuneration * 0.2
            prev_expense = self._safe_number(ws["D24"].value)
            excess = prev_expense - total_limit if prev_expense > total_limit else 0.0
            return {
                "status": "PREV_MANUAL_INPUT_FLOW_VALIDATED" if any(item["status"] == "manual_input_applied" for item in fields) else "PREV_MANUAL_INPUT_FLOW_MAPPED",
                "input_contract": "session.manual_inputs.PREV or session.prev_inputs",
                "field_count": len(fields),
                "applied_count": sum(1 for item in fields if item["status"] == "manual_input_applied"),
                "preserved_count": sum(1 for item in fields if item["status"] == "manual_input_preserved"),
                "fields": fields,
                "before_after": {
                    "total_remuneration_cell": f"{sheet_name}!C21",
                    "total_remuneration_after": total_remuneration,
                    "total_limit_cell": f"{sheet_name}!D21",
                    "total_limit_after": total_limit,
                    "prev_expense_cell": f"{sheet_name}!D24",
                    "prev_expense_preserved_from_workbook": prev_expense,
                    "excess_cell": f"{sheet_name}!D27",
                    "excess_after": excess,
                },
                "ui_pending_status": "PREV_UI_INPUT_FIELDS_PENDING",
                "export_pending_status": "PREV_EXPORT_MATERIALIZATION_PENDING",
                "official_workbook_written": False,
                "export_generated": False,
            }
        finally:
            workbook.close()

    def _manual_input_flow_without_workbook(self, inputs: dict[str, Any]) -> dict[str, Any]:
        fields = []
        for field in PREV_INPUT_FIELDS:
            provided, new_value = self._provided_value(inputs, field)
            fields.append({
                "field": field["field"],
                "interface_field": field["field"],
                "origin": "RH_manual_input",
                "month": field["month"],
                "label": field["label"],
                "destination_cell": f"PREV!{field['cell']}",
                "limit_cell": f"PREV!{field['limit_cell']}",
                "rule": "mensal; valor informado substitui em memoria; valor ausente preserva a planilha base; limite = remuneracao * 20%",
                "old_value": None,
                "new_value": new_value if provided else None,
                "effective_value": new_value if provided else None,
                "calculated_limit_20_percent": self._safe_number(new_value) * 0.2 if provided else None,
                "status": "manual_input_applied" if provided else "manual_input_preserved",
            })
        return {
            "status": "PREV_MANUAL_INPUT_FLOW_VALIDATED" if any(item["status"] == "manual_input_applied" for item in fields) else "PREV_MANUAL_INPUT_FLOW_MAPPED",
            "input_contract": "session.manual_inputs.PREV or session.prev_inputs",
            "field_count": len(fields),
            "applied_count": sum(1 for item in fields if item["status"] == "manual_input_applied"),
            "preserved_count": sum(1 for item in fields if item["status"] == "manual_input_preserved"),
            "fields": fields,
            "before_after": {},
            "ui_pending_status": "PREV_UI_INPUT_FIELDS_PENDING",
            "export_pending_status": "PREV_EXPORT_MATERIALIZATION_PENDING",
            "official_workbook_written": False,
            "export_generated": False,
        }

    @staticmethod
    def _session_inputs(session: dict[str, Any]) -> dict[str, Any]:
        manual_inputs = session.get("manual_inputs") or {}
        prev_inputs = manual_inputs.get("PREV") or manual_inputs.get("Prev") or manual_inputs.get("prev") or {}
        direct = session.get("prev_inputs") or {}
        return {**prev_inputs, **direct}

    @staticmethod
    def _provided_value(inputs: dict[str, Any], field: dict[str, Any]) -> tuple[bool, Any]:
        keys = [
            field["field"],
            field["cell"],
            field["cell"].lower(),
            field["label"].lower(),
            str(field["month"]),
            field["month"],
        ]
        for key in keys:
            if key in inputs and inputs[key] not in (None, ""):
                return True, inputs[key]
        return False, None

    @staticmethod
    def _safe_number(value: Any) -> float:
        try:
            return to_number(value)
        except Exception:
            return 0.0

    @staticmethod
    def _apply_flow_to_rows(rows: list[list[dict[str, Any]]], flow: dict[str, Any]) -> None:
        values_by_cell: dict[str, dict[str, Any]] = {}
        for item in flow.get("fields", []):
            cell = str(item["destination_cell"]).split("!")[-1]
            values_by_cell[cell] = {
                "value": item["effective_value"],
                "origin": item["status"],
                "status": item["status"],
            }
            limit_cell = str(item["limit_cell"]).split("!")[-1]
            values_by_cell[limit_cell] = {
                "value": item["calculated_limit_20_percent"],
                "origin": "manual_input_recalculated_formula" if item["status"] == "manual_input_applied" else "base_formula_preserved",
                "status": item["status"],
            }
        after = flow.get("before_after", {})
        for key, address_key in (
            ("total_remuneration_after", "total_remuneration_cell"),
            ("total_limit_after", "total_limit_cell"),
            ("excess_after", "excess_cell"),
        ):
            cell = str(after.get(address_key, "")).split("!")[-1]
            if cell:
                values_by_cell[cell] = {"value": after.get(key), "origin": "manual_input_recalculated_formula", "status": flow.get("status")}
        for row in rows:
            for cell in row:
                payload = values_by_cell.get(cell.get("address"))
                if not payload:
                    continue
                cell["value"] = payload["value"]
                cell["origin"] = payload["origin"]
                if cell.get("formula"):
                    cell["formula_display"] = "simulated_value"
