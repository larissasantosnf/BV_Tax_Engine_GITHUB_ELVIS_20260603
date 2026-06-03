from __future__ import annotations

from copy import copy
from datetime import datetime
from pathlib import Path
import re
from typing import Any

from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
from openpyxl.styles import PatternFill

from config import LEAD_GROUPS
from core.workbook_loader import WorkbookLoader


class ExportEngine:
    def export_xlsx(self, session_id: str, session: dict[str, Any], exports_dir: Path) -> dict[str, Any]:
        base_file = session.get("base_workbook", {}).get("file_path")
        if not base_file:
            raise ValueError("Planilha base não carregada.")
        exports_dir.mkdir(parents=True, exist_ok=True)
        source_suffix = Path(base_file).suffix.lower()
        output_suffix = ".xlsm" if source_suffix == ".xlsm" else ".xlsx"
        output_name = f"{session_id}_bv_tax_engine_simulado{output_suffix}"
        output_path = exports_dir / output_name

        workbook = load_workbook(base_file, keep_vba=source_suffix == ".xlsm")
        simulation = session.get("simulation") or {}
        fill = PatternFill("solid", fgColor="DDEBFF")
        reference_fill = PatternFill("solid", fgColor="E6EDFF")
        for sheet_name, sheet_result in simulation.get("sheets", {}).items():
            matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, sheet_name)
            if not matched:
                matched = sheet_name
                workbook.create_sheet(matched)
            sheet = workbook[matched]
            if sheet.max_row == 1 and not sheet["A1"].value:
                sheet.append(["Conta", "Descrição", "Saldo", "Destino", "Grupo", "Origem"])
            if WorkbookLoader.canonical_key_for_sheet(sheet_name) == "LEAD":
                self._insert_lead_rows(sheet, sheet_result.get("inserted_accounts", []), fill)
                continue
            for item in sheet_result.get("inserted_accounts", []):
                row = [
                    item.get("account"),
                    item.get("description"),
                    item.get("balance"),
                    item.get("destination"),
                    item.get("group"),
                    "BV Tax Engine",
                ]
                sheet.append(row)
                for cell in sheet[sheet.max_row]:
                    cell.fill = fill
        self._apply_reference_updates(workbook, session, reference_fill)
        workbook.save(output_path)
        workbook.close()

        return {
            "file_name": output_name,
            "path": str(output_path),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "kind": output_suffix.lstrip("."),
            "period_context": (session.get("simulation") or {}).get("period_context"),
            "monthly_export_gaps": [
                "periodo_oficial_ainda_nao_materializado_no_export",
                "aplicacao_01_02_no_export_ainda_pendente",
                "tratamentos_no_export_dependem_dos_inserts_por_destino",
                "hidden_sheets_com_persistencia_parcial_a_validar",
                "aa_reconstruida_em_memoria_materializacao_no_export_pendente",
                "iss_insercao_validada_materializacao_no_export_pendente",
                "pc_insercao_validada_materializacao_no_export_pendente",
            ],
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _apply_reference_updates(self, workbook, session: dict[str, Any], fill: PatternFill) -> None:
        pending_by_account = {
            item.get("account"): item
            for item in session.get("detection", {}).get("pending_accounts", [])
        }
        plano_rows: list[dict[str, Any]] = []
        ignored_rows: list[dict[str, Any]] = []
        for account, decision in (session.get("treatments") or {}).items():
            destination = decision.get("destination") or ""
            if not destination:
                continue
            source = pending_by_account.get(account, {})
            row = {
                "account": account,
                "description": source.get("description") or decision.get("notes") or "",
                "destination": destination,
                "group": decision.get("group") or "",
                "notes": decision.get("notes") or "",
            }
            if destination == "Ignorar":
                ignored_rows.append(row)
            else:
                plano_rows.append(row)

        if plano_rows:
            sheet = self._reference_sheet(workbook, "PLANO_CONTAS", "Plano de Contas", ["Conta", "Descrição", "Destino", "Grupo", "Origem"])
            self._append_reference_rows(sheet, plano_rows, fill, include_destination=True)
        if ignored_rows:
            sheet = self._reference_sheet(workbook, "CONTAS_IGNORADAS", "Contas Ignorar", ["Conta", "Descrição", "Motivo", "Origem"])
            self._append_reference_rows(sheet, ignored_rows, fill, include_destination=False)

    def _reference_sheet(self, workbook, canonical_name: str, fallback_name: str, headers: list[str]):
        matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, canonical_name)
        if matched:
            sheet = workbook[matched]
        else:
            sheet = workbook.create_sheet(fallback_name)
        if sheet.max_row == 1 and not any(cell.value for cell in sheet[1]):
            for index, value in enumerate(headers, start=1):
                sheet.cell(row=1, column=index, value=value)
        sheet.sheet_state = "hidden"
        return sheet

    def _append_reference_rows(self, sheet, rows: list[dict[str, Any]], fill: PatternFill, include_destination: bool) -> None:
        existing = self._existing_accounts(sheet)
        for item in rows:
            account = WorkbookLoader._normalize_account(item.get("account"))
            if not account or account in existing:
                continue
            if include_destination:
                values = [account, item.get("description"), item.get("destination"), item.get("group"), "BV Tax Engine"]
            else:
                values = [account, item.get("description"), item.get("notes") or "Ignorada no tratamento", "BV Tax Engine"]
            sheet.append(values)
            existing.add(account)
            for cell in sheet[sheet.max_row]:
                cell.fill = fill

    @staticmethod
    def _existing_accounts(sheet) -> set[str]:
        existing: set[str] = set()
        for row in sheet.iter_rows(values_only=True):
            for value in list(row or [])[:4]:
                account = WorkbookLoader._normalize_account(value)
                if account:
                    existing.add(account)
                    break
        return existing

    def _insert_lead_rows(self, sheet, rows: list[dict[str, Any]], fill: PatternFill) -> None:
        existing = self._existing_accounts(sheet)
        for item in rows:
            account = WorkbookLoader._normalize_account(item.get("account"))
            if not account or account in existing or item.get("account_type") != "A":
                continue
            group_code = self._group_code(item)
            target_row = self._lead_target_row(sheet, group_code)
            if not target_row:
                target_row = sheet.max_row
            insert_at = target_row + 1
            sheet.insert_rows(insert_at)
            self._copy_row_structure(sheet, target_row, insert_at)
            sheet.cell(insert_at, 2, account)
            sheet.cell(insert_at, 3, item.get("description") or "")
            for column in (5, 7, 9):
                source = sheet.cell(target_row, column)
                target = sheet.cell(insert_at, column)
                if isinstance(source.value, str) and source.value.startswith("="):
                    target.value = Translator(source.value, origin=source.coordinate).translate_formula(target.coordinate)
            for cell in sheet[insert_at]:
                cell.fill = fill
            existing.add(account)

    def _lead_target_row(self, sheet, group_code: str) -> int | None:
        if not group_code:
            return None
        group_codes = {item["code"] for item in LEAD_GROUPS}
        group_row = None
        for row in range(1, sheet.max_row + 1):
            if WorkbookLoader._normalize_account(sheet.cell(row, 2).value) == group_code:
                group_row = row
                break
        if group_row is None:
            return None
        target_row = group_row
        for row in range(group_row + 1, sheet.max_row + 1):
            code = WorkbookLoader._normalize_account(sheet.cell(row, 2).value)
            if code in group_codes:
                break
            if code:
                target_row = row
        return target_row

    @staticmethod
    def _group_code(item: dict[str, Any]) -> str:
        text = str(item.get("group") or item.get("lead_group_suggestion") or "")
        match = re.search(r"\d{20,30}", text)
        return match.group(0) if match else ""

    @staticmethod
    def _copy_row_structure(sheet, source_row: int, target_row: int) -> None:
        sheet.row_dimensions[target_row].height = sheet.row_dimensions[source_row].height
        for column in range(1, sheet.max_column + 1):
            source = sheet.cell(source_row, column)
            target = sheet.cell(target_row, column)
            target.value = source.value
            if source.has_style:
                target.font = copy(source.font)
                target.fill = copy(source.fill)
                target.border = copy(source.border)
                target.alignment = copy(source.alignment)
                target.number_format = source.number_format
                target.protection = copy(source.protection)
            if isinstance(source.value, str) and source.value.startswith("="):
                target.value = Translator(source.value, origin=source.coordinate).translate_formula(target.coordinate)
            ExportEngine._copy_data_validation(sheet, source.coordinate, target.coordinate)

    @staticmethod
    def _copy_data_validation(sheet, source_coordinate: str, target_coordinate: str) -> None:
        try:
            validations = sheet.data_validations.dataValidation
        except AttributeError:
            return
        for validation in validations:
            if source_coordinate in validation:
                validation.add(target_coordinate)
