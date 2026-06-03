from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from config import SHEET_NAMES
from core.apuracao_period import ApuracaoPeriodService
from core.workbook_loader import WorkbookLoader


ENGINE_MODULES = {
    "SHEET_01": "engines.balancete_sheet_engine",
    "SHEET_02": "engines.balancete_sheet_engine",
    "LAIR": "engines.lair_engine",
    "LEAD": "engines.lead_engine",
    "LALUR": "engines.lalur_engine",
    "CHECK_PDD": "engines.check_pdd_engine",
    "ISS": "engines.iss_engine",
    "PC": "engines.pc_engine",
    "CESSAO": "engines.cessao_engine",
    "CT": "engines.ct_engine",
    "OFD": "engines.ofd_engine",
    "IRPJ": "engines.irpj_engine",
    "CSLL": "engines.csll_engine",
    "GOODWILL": "engines.goodwill_engine",
    "EST_IRCS": "engines.est_ircs_engine",
    "CONT": "engines.cont_engine",
    "VC1": "engines.vc1_engine",
    "VC2": "engines.vc2_engine",
    "PREV": "engines.prev_engine",
    "ANT_IRCS": "engines.ant_ircs_engine",
    "PC_PGTO": "engines.pc_pgto_engine",
    "AA": "engines.aa_engine",
}


class SimulationOrchestrator:
    EXPORT_MONTHLY_GAPS = [
        "periodo_oficial_ainda_nao_materializado_no_export",
        "aplicacao_01_02_no_export_ainda_pendente",
        "tratamentos_no_export_dependem_dos_inserts_por_destino",
        "sheets_ocultas_tem_persistencia_parcial_e_precisam_validacao_roundtrip",
        "aa_reconstruida_em_memoria_materializacao_no_export_pendente",
        "iss_insercao_validada_materializacao_no_export_pendente",
        "pc_insercao_validada_materializacao_no_export_pendente",
    ]

    def run(self, base_file: str | Path, balancete_file: str | Path, session: dict[str, Any]) -> dict[str, Any]:
        period_context = ApuracaoPeriodService().build(
            month=session.get("month"),
            year=session.get("year"),
            base_file=base_file,
            base_workbook_info=session.get("base_workbook"),
        ).to_dict()
        treatments = session.get("treatments", {})
        pending_accounts = session.get("detection", {}).get("pending_accounts", [])
        treated_accounts = []
        ignored_accounts = []
        pending_without_rule = []
        for account in pending_accounts:
            decision = treatments.get(account["account"], {})
            if decision.get("destination") == "Ignorar":
                ignored_accounts.append({**account, **decision})
            elif decision.get("destination"):
                treated_accounts.append({**account, **decision})
            else:
                pending_without_rule.append(account)

        loader = WorkbookLoader()
        try:
            sheet_models = loader.load_sheet_summaries_fast(base_file, SHEET_NAMES)
        except Exception:
            workbook = load_workbook(base_file, data_only=False, read_only=True)
            try:
                sheet_models = {
                    sheet_name: loader.load_sheet_summary_from_workbook(workbook, sheet_name)
                    for sheet_name in SHEET_NAMES
                }
            finally:
                workbook.close()
        engine_session = {
            **session,
            "month": period_context["official_month"],
            "year": period_context["official_year"],
            "period_context": period_context,
            "_period_context": period_context,
            "_sheet_models": sheet_models,
            "_include_rows": False,
        }

        sheets = {}
        validations = []
        for sheet_name in SHEET_NAMES:
            engine = self._load_engine(sheet_name)
            result = engine.simulate(
                base_file=base_file,
                balancete_file=balancete_file,
                treatments=treated_accounts,
                session=engine_session,
            )
            sheets[sheet_name] = result
            validations.extend(result.get("validations", []))

        manual_inputs_report = self._manual_inputs_report(session.get("manual_inputs") or {}, sheets)

        inactive_sheet = period_context["inactive_sheet"]
        inactive_result = sheets.get(inactive_sheet, {})
        inactive_preserved = inactive_result.get("active") is False or inactive_result.get("status") == "NOT_ACTIVE"

        return {
            "status": "SIMULATION_ORCHESTRATOR_PERIOD_CONTEXT_INTEGRATED",
            "message": "Simulação mensal orientada por contexto de apuração. Export mensal completo ainda pendente de evolução.",
            "period_context": period_context,
            "official_period": {
                "month": period_context["official_month"],
                "year": period_context["official_year"],
                "closing_date": period_context["official_closing_date"],
            },
            "active_semester": period_context["active_semester"],
            "active_sheet": period_context["active_sheet"],
            "inactive_sheet": inactive_sheet,
            "execution_mode": period_context["execution_mode"],
            "period_alerts": period_context["period_alerts"],
            "inactive_sheet_preserved": inactive_preserved,
            "validated_compare_only_modules_used": {
                "LALUR": "LALUR_COMPARE_ONLY_COMPLETE",
                "Check PDD": sheets.get("Check PDD", {}).get("status", "CHECK_PDD_COMPARE_ONLY_COMPLETE"),
            },
            "export_monthly_gaps": list(self.EXPORT_MONTHLY_GAPS),
            "treatment_flow": {
                "Ignorar": self._ignored_treatment_flow(ignored_accounts),
                "Lead": self._lead_treatment_flow(sheets.get("Lead", {})),
                "ISS": self._iss_treatment_flow(sheets.get("ISS", {})),
                "P&C": self._pc_treatment_flow(sheets.get("P&C", {})),
                "LALUR": self._lalur_treatment_flow(sheets.get("LALUR", {})),
                "Sem Regra": self._safe_pending_flow(pending_without_rule),
            },
            "manual_inputs_report": manual_inputs_report,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "sheets": sheets,
            "inserted_accounts": sum(len(sheet.get("inserted_accounts", [])) for sheet in sheets.values()),
            "validations": validations,
            "pending_rules": [
                {"sheet_name": name, "message": "Regra fiscal completa ainda não migrada"}
                for name, sheet in sheets.items()
                if sheet.get("status") != "SIMULATED"
            ],
        }

    def run_sheet(self, base_file: str | Path, balancete_file: str | Path, session: dict[str, Any], sheet_name: str) -> dict[str, Any]:
        period_context = ApuracaoPeriodService().build(
            month=session.get("month"),
            year=session.get("year"),
            base_file=base_file,
            base_workbook_info=session.get("base_workbook"),
        ).to_dict()
        treatments = session.get("treatments", {})
        pending_accounts = session.get("detection", {}).get("pending_accounts", [])
        treated_accounts = []
        for account in pending_accounts:
            decision = treatments.get(account["account"], {})
            if decision.get("destination") and decision.get("destination") != "Ignorar":
                treated_accounts.append({**account, **decision})

        loader = WorkbookLoader()
        model = loader.load_sheet_model(base_file, sheet_name)
        engine = self._load_engine(sheet_name)
        engine_session = {
            **session,
            "month": period_context["official_month"],
            "year": period_context["official_year"],
            "period_context": period_context,
            "_period_context": period_context,
            "_sheet_models": {sheet_name: model},
            "_include_rows": True,
        }
        if session.get("_viewer_mode"):
            engine_session["_viewer_mode"] = True
        dependency_context = self._dependency_context_for_sheet(
            base_file=base_file,
            balancete_file=balancete_file,
            session=engine_session,
            treatments=treated_accounts,
            sheet_name=sheet_name,
            loader=loader,
        )
        engine_session.update(dependency_context)
        return engine.simulate(
            base_file=base_file,
            balancete_file=balancete_file,
            treatments=treated_accounts,
            session=engine_session,
        )

    def _dependency_context_for_sheet(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
        treatments: list[dict[str, Any]],
        sheet_name: str,
        loader: WorkbookLoader,
    ) -> dict[str, Any]:
        canonical_key = WorkbookLoader.canonical_key_for_sheet(sheet_name) or sheet_name
        if canonical_key != "LAIR":
            return {}

        dependency_rows: dict[str, Any] = {}
        dependency_status: dict[str, str] = {}
        dependency_source: dict[str, str] = {}
        for dependency_name in ("P&C",):
            dependency_model = loader.load_sheet_model(base_file, dependency_name)
            dependency_engine = self._load_engine(dependency_name)
            dependency_result = dependency_engine.simulate(
                base_file=base_file,
                balancete_file=balancete_file,
                treatments=treatments,
                session={**session, "_sheet_models": {dependency_name: dependency_model}, "_include_rows": True},
            )
            dependency_rows[dependency_name] = dependency_result.get("rows", [])
            dependency_status[dependency_name] = dependency_result.get("status", "")
            dependency_source[dependency_name] = "memory_engine_rows"

        return {
            "_dependency_sheet_rows": dependency_rows,
            "_dependency_sheet_status": dependency_status,
            "_dependency_sheet_source": dependency_source,
        }

    def _load_engine(self, sheet_name: str):
        canonical_key = WorkbookLoader.canonical_key_for_sheet(sheet_name) or sheet_name
        module_name = ENGINE_MODULES.get(canonical_key)
        if not module_name:
            module_name = "engines.base_engine"
        module = import_module(module_name)
        return module.Engine(sheet_name)

    @staticmethod
    def _manual_inputs_report(manual_inputs: dict[str, Any], sheets: dict[str, dict[str, Any]]) -> dict[str, Any]:
        sections = {
            "PREV": {
                "status": "PREV_MANUAL_INPUT_FLOW_MAPPED",
                "flow": (sheets.get("PREV", {}).get("updated_totals", {}) or {}).get("manual_input_flow"),
            },
            "ANT-IRCS": {
                "status": "ANT_IRCS_MANUAL_OPTION_FLOW_MAPPED",
                "flow": (sheets.get("ANT-IRCS", {}).get("updated_totals", {}) or {}).get("manual_option_flow"),
            },
            "P&C PGTO": {
                "status": "PC_PGTO_MANUAL_INPUTS_MAPPED",
                "flow": (sheets.get("P&C PGTO", {}).get("updated_totals", {}) or {}).get("manual_payment_input_flow"),
            },
            "VC1": {
                "status": "VC1_MANUAL_INPUT_FALLBACK_MAPPED",
                "flow": None,
            },
            "VC2": {
                "status": "VC2_MANUAL_INPUT_FALLBACK_MAPPED",
                "flow": None,
            },
        }
        report: dict[str, Any] = {}
        for section, payload in sections.items():
            flow = payload["flow"] or {}
            saved = manual_inputs.get(section) or {}
            report[section] = {
                "status": flow.get("status") or payload["status"],
                "saved_input_count": len(saved),
                "applied_count": int(flow.get("applied_count") or 0),
                "preserved_count": int(flow.get("preserved_count") or 0),
                "cells": [
                    item.get("destination_cell") or item.get("selected_option_cell")
                    for item in (flow.get("fields") or flow.get("options") or [])
                    if item.get("destination_cell") or item.get("selected_option_cell")
                ],
                "export_materialization_pending": flow.get("export_pending_status") or f"{section}_EXPORT_MATERIALIZATION_PENDING",
                "official_workbook_written": bool(flow.get("official_workbook_written", False)),
                "export_generated": bool(flow.get("export_generated", False)),
            }
        return report

    @staticmethod
    def _iss_treatment_flow(iss_result: dict[str, Any]) -> dict[str, Any]:
        updated = iss_result.get("updated_totals", {}) or {}
        unsupported = updated.get("unsupported_destination_samples", []) or []
        insertion_reports = updated.get("insertion_reports", []) or []
        inserted = iss_result.get("inserted_accounts", []) or []
        return {
            "status": iss_result.get("status"),
            "module_status": updated.get("module_status"),
            "accepted_family": updated.get("target_family", "717"),
            "processed_count": len(inserted) + len(unsupported),
            "inserted_count": len(inserted),
            "pending_count": len(unsupported),
            "inserted_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                }
                for item in inserted
            ],
            "pending_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "reason": "ISS automatico liberado apenas para familia 717 nesta versao.",
                }
                for item in unsupported
            ],
            "insert_rows": [item.get("insert_row") for item in insertion_reports],
            "formula_copied": updated.get("formula_copied", False),
            "style_copied": updated.get("style_copied", False),
            "structure_preserved": updated.get("structure_preserved", False),
            "alerts": iss_result.get("validations", []),
            "export_materialization_status": "ISS_EXPORT_MATERIALIZATION_PENDING",
            "write_validated_released": iss_result.get("write_validated_released", False),
            "formulas_replaced_by_values": iss_result.get("formulas_replaced_by_values", 0),
        }

    @staticmethod
    def _ignored_treatment_flow(ignored_accounts: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "status": "IGNORED_ACCOUNTS_REGISTERED_IN_MEMORY" if ignored_accounts else "NO_IGNORED_ACCOUNTS",
            "processed_count": len(ignored_accounts),
            "ignored_count": len(ignored_accounts),
            "ignored_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "reason": item.get("notes") or "Tratamento simulado como Ignorar.",
                }
                for item in ignored_accounts
            ],
            "export_materialization_status": "HIDDEN_REFERENCE_EXPORT_PENDING",
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    @staticmethod
    def _lead_treatment_flow(lead_result: dict[str, Any]) -> dict[str, Any]:
        inserted = lead_result.get("inserted_accounts", []) or []
        details = lead_result.get("insertion_details", []) or []
        validations = lead_result.get("validations", []) or []
        errors = [item for item in validations if item.get("level") == "ERROR"]
        return {
            "status": "LEAD_TREATMENT_FLOW_INTEGRATED" if inserted and not errors else ("NO_LEAD_TREATMENTS" if not inserted else "LEAD_TREATMENT_FLOW_PENDING"),
            "module_status": "LEAD_STRUCTURE_AND_INSERTION_VALIDATED",
            "processed_count": len(inserted),
            "inserted_count": len(inserted) if not errors else 0,
            "pending_count": len(errors),
            "inserted_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "group": item.get("group") or item.get("lead_group_suggestion"),
                }
                for item in inserted
            ],
            "insert_rows": [item.get("inserted_row") for item in details],
            "alerts": validations,
            "export_materialization_status": "EXPORT_LEAD_MATERIALIZATION_PENDING",
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    @staticmethod
    def _pc_treatment_flow(pc_result: dict[str, Any]) -> dict[str, Any]:
        updated = pc_result.get("updated_totals", {}) or {}
        unsupported = updated.get("unsupported_destination_samples", []) or []
        insertion_reports = updated.get("insertion_reports", []) or []
        inserted = pc_result.get("inserted_accounts", []) or []
        return {
            "status": pc_result.get("status"),
            "module_status": updated.get("module_status"),
            "supported_group": updated.get("supported_group", "receitas_grupo_7"),
            "processed_count": len(inserted) + len(unsupported),
            "inserted_count": len(inserted),
            "pending_count": len(unsupported),
            "inserted_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "group": item.get("group") or item.get("pc_group"),
                }
                for item in inserted
            ],
            "pending_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "group": item.get("group") or item.get("pc_group"),
                    "reason": "P&C automatico liberado apenas para grupo explicito receitas_grupo_7 nesta versao.",
                }
                for item in unsupported
            ],
            "insert_rows": [item.get("insert_row") for item in insertion_reports],
            "formula_copied": updated.get("formula_copied", False),
            "style_copied": updated.get("style_copied", False),
            "structure_preserved": updated.get("structure_preserved", False),
            "alerts": pc_result.get("validations", []),
            "export_materialization_status": "PC_EXPORT_MATERIALIZATION_PENDING",
            "write_validated_released": pc_result.get("write_validated_released", False),
            "formulas_replaced_by_values": pc_result.get("formulas_replaced_by_values", 0),
        }

    @staticmethod
    def _lalur_treatment_flow(lalur_result: dict[str, Any]) -> dict[str, Any]:
        insertion = ((lalur_result.get("updated_totals") or {}).get("treatment_insertion") or {})
        inserted = insertion.get("inserted_accounts", []) or []
        pending = insertion.get("pending_accounts", []) or []
        reports = insertion.get("insertion_reports", []) or []
        return {
            "status": insertion.get("status", "NO_LALUR_TREATMENTS"),
            "diagnostic_status": "LALUR_TREATMENT_INSERTION_DIAGNOSED",
            "automatic_group_inference": False,
            "manual_group_required": insertion.get("manual_group_required", True),
            "auto_suggestion_status": insertion.get("auto_suggestion_status", "LALUR_GROUP_AUTO_SUGGESTION_FUTURE"),
            "processed_count": insertion.get("processed_count", len(inserted) + len(pending)),
            "inserted_count": len(inserted),
            "pending_count": len(pending),
            "inserted_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "grupo_lalur": item.get("grupo_lalur") or item.get("lalur_group") or item.get("group"),
                }
                for item in inserted
            ],
            "pending_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "destination": item.get("destination"),
                    "grupo_lalur": item.get("grupo_lalur"),
                    "reason_code": item.get("reason_code"),
                    "reason": item.get("reason"),
                }
                for item in pending
            ],
            "insert_rows": [item.get("insert_row") for item in reports],
            "formula_copied": insertion.get("formula_copied", False),
            "style_copied": insertion.get("style_copied", False),
            "structure_preserved": insertion.get("structure_preserved", False),
            "export_materialization_status": insertion.get("export_materialization_status", "EXPORT_LALUR_MATERIALIZATION_PENDING"),
            "recommendation": "Usar grupo_lalur manual da usuaria; sugestao automatica de grupo fica para fase futura.",
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    @staticmethod
    def _safe_pending_flow(pending_accounts: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "status": "SAFE_PENDING_ACCOUNTS_REGISTERED" if pending_accounts else "NO_SAFE_PENDING_ACCOUNTS",
            "pending_count": len(pending_accounts),
            "pending_accounts": [
                {
                    "account": item.get("account"),
                    "description": item.get("description"),
                    "reason": "Conta sem tratamento/regra segura nesta simulacao.",
                }
                for item in pending_accounts
            ],
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }
