from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from openpyxl.formula.translate import Translator

from engine.lalur.lalur_coverage_report import LalurCoverageReport
from engine.lalur.lalur_dependencies import LALUR_DEPENDENCIES, LALUR_RULESET_VERSION, detect_dependencies, pending_formula_record
from engine.lalur.lalur_formula_catalog import LalurFormulaCatalog
from engine.lalur.lalur_formula_evaluator import LalurFormulaContext, LalurFormulaEvaluator
from engine.lalur.lalur_structure_monitor import LalurStructureMonitor
from engine.lalur.rules.period_rules import LalurPeriodService
from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "PARTIAL"
    treatment_status = "LALUR_TREATMENT_FLOW_INTEGRATED"
    ACCOUNT_COLUMN = 2
    DESCRIPTION_COLUMN = 3

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        lalur_treatments = [
            item for item in treatments
            if self._same_destination(item.get("destination"), self.sheet_name)
        ]
        formula_calc_requested = session.get("_include_rows", True)
        load_rows_for_treatment = bool(lalur_treatments)
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None or formula_calc_requested or (load_rows_for_treatment and not model.get("rows")):
            model = self.loader.load_sheet_model(base_file, self.sheet_name)

        include_rows = formula_calc_requested or load_rows_for_treatment
        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after = [[dict(cell) for cell in row] for row in model.get("rows", [])] if include_rows else []
        insertion_payload = self._apply_manual_group_insertions(rows_after, lalur_treatments) if include_rows else self._empty_insertion_payload(lalur_treatments)
        period_payload: dict[str, Any] = {}
        covered_cells: set[str] = set()
        pending_formula_table: list[dict[str, Any]] = []
        catalog = LalurFormulaCatalog.from_rows(rows_after)
        structure_report = LalurStructureMonitor(rows_after, catalog, rows_before).inspect()

        if formula_calc_requested:
            context = LalurFormulaContext(base_file, balancete_file, session, rows_after, self.loader)
            try:
                period_payload = LalurPeriodService(context).apply(rows_after)
                catalog = LalurFormulaCatalog.from_rows(rows_after)
                structure_report = LalurStructureMonitor(rows_after, catalog, rows_before).inspect()
                covered_cells, pending_formula_table = self._calculate_formulas(rows_after, catalog, LalurFormulaEvaluator(context))
            finally:
                context.close()

        coverage_report = LalurCoverageReport(catalog, covered_cells, pending_formula_table).to_dict()
        pending_rules = []
        if pending_formula_table:
            pending_rules.append(
                f"LALUR com {len(pending_formula_table)} fórmula(s) pendente(s). Fórmulas não cobertas foram preservadas."
            )
        pending_rules.append(
            "Exportação preserva fórmulas originais da LALUR quando o motor ainda não cobre a regra."
        )
        if structure_report.get("alerts"):
            pending_rules.append(
                f"LALUR com {len(structure_report['alerts'])} alerta(s) de diferença estrutural contra o catálogo esperado."
            )

        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before,
            "rows": rows_after,
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "lalur_family_engine",
                "ruleset_version": LALUR_RULESET_VERSION,
                "coverage_report": coverage_report,
                "structure_report": structure_report,
                "period": period_payload,
                "dependencies": LALUR_DEPENDENCIES,
                "treatment_insertion": insertion_payload,
                "pending_formula_table": pending_formula_table[:250],
                "pending_formula_count": len(pending_formula_table),
            },
            "pending_formula_table": pending_formula_table,
            "validations": self._validate(model, []),
            "pending_rules": pending_rules,
            "status": self._status(coverage_report, pending_formula_table, insertion_payload),
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _status(
        self,
        coverage_report: dict[str, Any],
        pending_formula_table: list[dict[str, Any]],
        insertion_payload: dict[str, Any],
    ) -> str:
        if insertion_payload.get("processed_count"):
            return self.treatment_status if insertion_payload.get("inserted_count") and not insertion_payload.get("pending_count") else "LALUR_TREATMENT_INSERTION_PENDING"
        return "SIMULATED" if coverage_report["total_formulas"] and not pending_formula_table else self.status

    def _apply_manual_group_insertions(self, rows: list[list[dict[str, Any]]], treatments: list[dict[str, Any]]) -> dict[str, Any]:
        groups = self._map_groups(rows)
        inserted: list[dict[str, Any]] = []
        pending: list[dict[str, Any]] = []
        reports: list[dict[str, Any]] = []

        for treatment in treatments:
            group_name = self._group_name(treatment)
            if not group_name:
                pending.append(self._pending_record(treatment, "LALUR_GROUP_REQUIRED"))
                continue
            matches = groups.get(self._norm(group_name), [])
            if not matches:
                pending.append(self._pending_record(treatment, "LALUR_GROUP_NOT_FOUND", group_name))
                continue
            if len(matches) > 1:
                pending.append(self._pending_record(treatment, "LALUR_GROUP_AMBIGUOUS", group_name))
                continue
            group = matches[0]
            insert_at = self._target_row(rows, treatment.get("account"), group)
            reference_row = self._reference_row(rows, insert_at - 1, group)
            if reference_row is None:
                pending.append(self._pending_record(treatment, "LALUR_GROUP_WITHOUT_TEMPLATE_ROW", group_name))
                continue
            rows.insert(insert_at - 1, self._inserted_row(rows[reference_row - 1], insert_at, reference_row, treatment))
            self._renumber_addresses(rows)
            self._shift_groups_after_insert(groups, insert_at)
            inserted.append(treatment)
            reports.append(
                {
                    "account": self._account_text(treatment.get("account")),
                    "description": treatment.get("description") or "",
                    "grupo_lalur": group_name,
                    "group_row": group["title_row"],
                    "insert_row": insert_at,
                    "reference_row": reference_row,
                    "formula_columns_copied": self._formula_columns(rows[insert_at - 1]),
                    "style_copied": True,
                    "structure_preserved": True,
                    "subtotal_total_preservation": "in_memory_only_export_materialization_pending",
                }
            )

        return {
            "status": self.treatment_status if inserted and not pending else ("LALUR_TREATMENT_INSERTION_PENDING" if treatments else "NO_LALUR_TREATMENTS"),
            "mode": "manual_lalur_group_controlled_insertion",
            "processed_count": len(treatments),
            "inserted_count": len(inserted),
            "pending_count": len(pending),
            "inserted_accounts": inserted,
            "pending_accounts": pending,
            "insertion_reports": reports,
            "groups_mapped_count": sum(len(items) for items in groups.values()),
            "manual_group_required": True,
            "auto_suggestion_status": "LALUR_GROUP_AUTO_SUGGESTION_FUTURE",
            "formula_copied": bool(inserted),
            "style_copied": bool(inserted),
            "structure_preserved": True,
            "export_materialization_status": "EXPORT_LALUR_MATERIALIZATION_PENDING",
            "official_workbook_written": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    @staticmethod
    def _empty_insertion_payload(treatments: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "status": "LALUR_TREATMENT_INSERTION_PENDING" if treatments else "NO_LALUR_TREATMENTS",
            "processed_count": len(treatments),
            "inserted_count": 0,
            "pending_count": len(treatments),
            "inserted_accounts": [],
            "pending_accounts": [],
            "insertion_reports": [],
            "manual_group_required": True,
            "auto_suggestion_status": "LALUR_GROUP_AUTO_SUGGESTION_FUTURE",
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _map_groups(self, rows: list[list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
        title_rows: list[dict[str, Any]] = []
        for row_number, row in enumerate(rows, start=1):
            text = str(self._cell_value(row, self.ACCOUNT_COLUMN) or "").strip()
            description = str(self._cell_value(row, self.DESCRIPTION_COLUMN) or "").strip()
            if text and not self._looks_like_account(text) and not description and not text.startswith("="):
                title_rows.append({"title": text, "title_row": row_number})
        for index, group in enumerate(title_rows):
            next_row = title_rows[index + 1]["title_row"] if index + 1 < len(title_rows) else len(rows) + 1
            group["end_row"] = max(group["title_row"], next_row - 1)
        mapped: dict[str, list[dict[str, Any]]] = {}
        for group in title_rows:
            mapped.setdefault(self._norm(group["title"]), []).append(group)
        return mapped

    def _target_row(self, rows: list[list[dict[str, Any]]], account: Any, group: dict[str, Any]) -> int:
        account_text = self._account_text(account)
        last_account_row: int | None = None
        for row_number in range(group["title_row"] + 1, group["end_row"] + 1):
            current = self._account_text(self._cell_value(rows[row_number - 1], self.ACCOUNT_COLUMN))
            if not self._looks_like_account(current):
                continue
            last_account_row = row_number
            if account_text and account_text < current:
                return row_number
        if last_account_row:
            return last_account_row + 1
        return group["title_row"] + 1

    def _reference_row(self, rows: list[list[dict[str, Any]]], start_at: int, group: dict[str, Any]) -> int | None:
        for row_number in range(start_at, group["title_row"], -1):
            if self._row_has_formula(rows[row_number - 1]) or self._looks_like_account(self._cell_value(rows[row_number - 1], self.ACCOUNT_COLUMN)):
                return row_number
        for row_number in range(group["title_row"] + 1, group["end_row"] + 1):
            if self._row_has_formula(rows[row_number - 1]) or self._looks_like_account(self._cell_value(rows[row_number - 1], self.ACCOUNT_COLUMN)):
                return row_number
        return None

    def _inserted_row(
        self,
        reference: list[dict[str, Any]],
        target_row_number: int,
        reference_row_number: int,
        treatment: dict[str, Any],
    ) -> list[dict[str, Any]]:
        row = [dict(cell) for cell in reference]
        for column_index, cell in enumerate(row, start=1):
            cell["address"] = f"{self._column_name(column_index)}{target_row_number}"
            cell["origin"] = "inserida"
            formula_text = cell.get("formula_text")
            if formula_text:
                try:
                    cell["formula_text"] = Translator(
                        formula_text,
                        origin=f"{self._column_name(column_index)}{reference_row_number}",
                    ).translate_formula(cell["address"])
                except Exception:
                    cell["formula_text"] = self._translate_row_references(formula_text, reference_row_number, target_row_number)
                cell["formula"] = True
                cell["formula_display"] = "simulated_value"
                cell["value"] = 0
            elif column_index not in (self.ACCOUNT_COLUMN, self.DESCRIPTION_COLUMN):
                cell["value"] = 0 if isinstance(cell.get("value"), int | float) else ""
        self._set_value(row, self.ACCOUNT_COLUMN, self._account_text(treatment.get("account")), target_row_number, formula=False)
        self._set_value(row, self.DESCRIPTION_COLUMN, treatment.get("description") or "", target_row_number, formula=False)
        return row

    def _pending_record(self, treatment: dict[str, Any], reason: str, group_name: str | None = None) -> dict[str, Any]:
        messages = {
            "LALUR_GROUP_REQUIRED": "Destino LALUR exige grupo_lalur escolhido manualmente pela usuaria.",
            "LALUR_GROUP_NOT_FOUND": f"grupo_lalur informado nao foi localizado na coluna B da LALUR: {group_name}.",
            "LALUR_GROUP_AMBIGUOUS": f"grupo_lalur informado aparece mais de uma vez na coluna B da LALUR: {group_name}.",
            "LALUR_GROUP_WITHOUT_TEMPLATE_ROW": f"grupo_lalur localizado sem linha de referencia/template segura: {group_name}.",
        }
        return {
            "account": treatment.get("account"),
            "description": treatment.get("description"),
            "destination": treatment.get("destination"),
            "grupo_lalur": group_name or self._group_name(treatment),
            "reason_code": reason,
            "reason": messages.get(reason, reason),
        }

    @staticmethod
    def _shift_groups_after_insert(groups: dict[str, list[dict[str, Any]]], insert_at: int) -> None:
        for entries in groups.values():
            for group in entries:
                if group["title_row"] >= insert_at:
                    group["title_row"] += 1
                if group["end_row"] >= insert_at:
                    group["end_row"] += 1

    def _renumber_addresses(self, rows: list[list[dict[str, Any]]]) -> None:
        for row_number, row in enumerate(rows, start=1):
            for column, cell in enumerate(row, start=1):
                cell["address"] = f"{self._column_name(column)}{row_number}"

    @staticmethod
    def _group_name(treatment: dict[str, Any]) -> str:
        return str(treatment.get("grupo_lalur") or treatment.get("lalur_group") or treatment.get("group") or "").strip()

    @staticmethod
    def _cell_value(row: list[dict[str, Any]], column: int) -> Any:
        if column - 1 >= len(row):
            return None
        return row[column - 1].get("value")

    @staticmethod
    def _set_value(row: list[dict[str, Any]], column: int, value: Any, row_number: int, formula: bool) -> None:
        while len(row) < column:
            row.append(GenericSheetEngine._cell("", ""))
        row[column - 1].update({
            "address": f"{Engine._column_name(column)}{row_number}",
            "value": value if value is not None else "",
            "formula": formula,
            "formula_text": None if not formula else row[column - 1].get("formula_text"),
            "origin": "inserida",
        })

    @staticmethod
    def _formula_columns(row: list[dict[str, Any]]) -> list[str]:
        return [Engine._column_name(index) for index, cell in enumerate(row, start=1) if cell.get("formula") or cell.get("formula_text")]

    @staticmethod
    def _row_has_formula(row: list[dict[str, Any]]) -> bool:
        return any(cell.get("formula") or cell.get("formula_text") for cell in row)

    @staticmethod
    def _looks_like_account(value: Any) -> bool:
        return bool(re.fullmatch(r"\d{12,}", Engine._account_text(value)))

    @staticmethod
    def _account_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip().replace(" ", "")

    @staticmethod
    def _translate_row_references(formula: str, source_row: int, target_row: int) -> str:
        return re.sub(rf"(?<!\$){source_row}\b", str(target_row), formula)

    @staticmethod
    def _norm(value: Any) -> str:
        text = str(value or "").strip().casefold()
        return " ".join(text.split())

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            name = chr(65 + remainder) + name
        return name

    def _calculate_formulas(
        self,
        rows: list[list[dict[str, Any]]],
        catalog: LalurFormulaCatalog,
        evaluator: LalurFormulaEvaluator,
    ) -> tuple[set[str], list[dict[str, Any]]]:
        by_cell = {record.cell: record for record in catalog.records}
        formula_cells = [
            cell
            for row in rows
            for cell in row
            if cell.get("formula_text")
        ]
        covered: set[str] = set()
        unsupported: dict[str, dict[str, Any]] = {}

        for _ in range(4):
            changed = False
            for cell in formula_cells:
                address = str(cell.get("address") or "")
                formula = str(cell.get("formula_text") or "")
                dependencies = detect_dependencies(formula)
                unsupported_external = [dep for dep in dependencies if dep not in {"SEMESTRE01", "SEMESTRE02", "AA"}]
                if unsupported_external:
                    record = pending_formula_record(
                        address,
                        formula,
                        "Dependência externa ainda não migrada para motor próprio: " + ", ".join(unsupported_external),
                    )
                    if address in by_cell:
                        record["familia"] = by_cell[address].family
                    unsupported[address] = record
                    continue
                result = evaluator.evaluate(formula)
                if result.supported:
                    old_value = cell.get("value")
                    cell["value"] = self.loader._clean_value(result.value)
                    cell["formula"] = True
                    cell["formula_text"] = formula
                    cell["formula_display"] = "simulated_value"
                    cell["origin"] = "alterada"
                    covered.add(address)
                    unsupported.pop(address, None)
                    if old_value != cell.get("value"):
                        changed = True
                elif address not in covered:
                    record = pending_formula_record(address, formula, result.reason)
                    if address in by_cell:
                        record["familia"] = by_cell[address].family
                    unsupported[address] = record
            if not changed:
                break

        return covered, list(unsupported.values())
