from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from core.validation_engine import SimulationOrchestrator
from engines.pc_pgto_engine import Engine as PcPgtoEngine, PC_PGTO_INPUT_CATALOG


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    month: int = 4,
    year: int = 2026,
    pis_fonte: float = 100.0,
    pis_dcomp: float = 200.0,
    pis_darf: float = 300.0,
    cofins_fonte: float = 400.0,
    cofins_dcomp: float = 500.0,
    cofins_darf: float = 600.0,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    simulated_inputs = {
        f"pis_fonte_{month:02d}": pis_fonte,
        f"pis_dcomp_{month:02d}": pis_dcomp,
        f"pis_darf_{month:02d}": pis_darf,
        f"cofins_fonte_{month:02d}": cofins_fonte,
        f"cofins_dcomp_{month:02d}": cofins_dcomp,
        f"cofins_darf_{month:02d}": cofins_darf,
    }
    no_input_result = PcPgtoEngine("P&C PGTO").simulate(
        base_path,
        base_path,
        [],
        {"month": month, "year": year, "_include_rows": False, "_evaluate_partial_formulas": True, "_timeout_seconds": 180},
    )
    simulated_session = {
        "month": month,
        "year": year,
        "pc_pgto_inputs": simulated_inputs,
        "_include_rows": False,
        "_evaluate_partial_formulas": True,
        "_timeout_seconds": 180,
    }
    direct_result = PcPgtoEngine("P&C PGTO").simulate(base_path, base_path, [], simulated_session)
    orchestrator_result = SimulationOrchestrator().run_sheet(
        base_file=base_path,
        balancete_file=base_path,
        session=simulated_session,
        sheet_name="P&C PGTO",
    )

    partial = direct_result["updated_totals"]["partial_formula_validation"]
    diagnostic = direct_result["updated_totals"]["formula_diagnostic"]
    text_total = int(partial.get("total_formulas") or 0)
    array_total = int(diagnostic.get("array_formula_count") or 0)
    physical_total = text_total + array_total
    text_validated = int(partial.get("validated") or 0)
    array_validated = int(diagnostic.get("array_validated_count") or 0)
    validated = text_validated + array_validated
    divergences = int(partial.get("divergent_count") or 0) + int(diagnostic.get("array_divergent_count") or 0)
    pending = int(partial.get("pending_count") or 0) + int(diagnostic.get("array_pending_count") or 0) + int(diagnostic.get("array_divergent_count") or 0)
    flow = direct_result["updated_totals"]["manual_payment_input_flow"]
    report = {
        "status": direct_result.get("status"),
        "engine_status": "PC_PGTO_ENGINE_DIAGNOSED",
        "manual_input_status": direct_result["updated_totals"].get("manual_payment_input_status"),
        "ui_pending_status": "PC_PGTO_UI_INPUT_FIELDS_PENDING",
        "export_pending_status": "PC_PGTO_EXPORT_MATERIALIZATION_PENDING",
        "prior_year_pending_status": "PC_PGTO_PRIOR_YEAR_INPUT_PENDING_BUSINESS_CONFIRMATION",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "sheet": {
            "name": "P&C PGTO",
            "classification": "MANUAL_PAYMENT_INPUT_ENGINE + FORMULA_CALCULATION_ENGINE",
            "visible": True,
            "dimensions": {"max_row": 84, "max_column": 15},
            "merges": 12,
            "text_formulas_expected": 130,
            "array_formulas_expected": 24,
            "treatment_destination_enabled": False,
            "append_generic_enabled": False,
            "main_blocks": [
                {"name": "PIS pagamentos", "rows": "9:38", "monthly_rows": "14:25"},
                {"name": "COFINS pagamentos", "rows": "41:70", "monthly_rows": "46:57"},
                {"name": "Lote/contabilizacao viewer", "rows": "73:77"},
            ],
        },
        "formula_validation": {
            "physical_formula_total_including_arrays": physical_total,
            "text_formula_total": text_total,
            "array_formula_total": array_total,
            "validated_text_formulas": text_validated,
            "validated_array_formulas": array_validated,
            "validated_total_formulas": validated,
            "coverage_including_arrays_percent": round((validated / physical_total) * 100, 4) if physical_total else 0,
            "divergences": divergences,
            "pending_total": pending,
            "pending_text_formula_count": int(partial.get("pending_count") or 0),
            "pending_array_formula_count": int(diagnostic.get("array_pending_count") or 0) + int(diagnostic.get("array_divergent_count") or 0),
            "pending_type_counts": partial.get("pending_type_counts") or {},
            "pending_samples": partial.get("pending") or [],
            "family_counts": partial.get("family_counts") or {},
            "implemented_family_counts": partial.get("implemented_family_counts") or {},
            "dependencies": partial.get("dependencies") or [],
            "formula_reference_context": partial.get("formula_reference_context") or {},
            "array_formula_cells": diagnostic.get("array_formula_cells") or [],
            "array_validated_cells": diagnostic.get("array_validated_cells") or [],
            "array_pending_cells": diagnostic.get("array_pending_cells") or [],
            "array_divergences": diagnostic.get("array_divergences") or [],
        },
        "manual_payment_inputs": {
            "input_contract": "session.manual_inputs.PC_PGTO or session.manual_inputs['P&C PGTO'] or session.pc_pgto_inputs",
            "field_map": _field_map(),
            "active_month": month,
            "simulated_inputs": simulated_inputs,
            "no_input_preservation": {
                "status": no_input_result["updated_totals"]["manual_payment_input_flow"].get("status"),
                "applied_count": no_input_result["updated_totals"]["manual_payment_input_flow"].get("applied_count"),
                "preserved_count": no_input_result["updated_totals"]["manual_payment_input_flow"].get("preserved_count"),
            },
            "simulated_input_direct_engine": {
                "status": flow.get("status"),
                "applied_count": flow.get("applied_count"),
                "preserved_count": flow.get("preserved_count"),
                "applied_fields": [item for item in flow.get("fields", []) if item.get("status") == "manual_payment_input_applied"],
            },
            "simulated_input_orchestrator_run_sheet": {
                "status": orchestrator_result.get("status"),
                "manual_input_status": orchestrator_result.get("updated_totals", {}).get("manual_payment_input_status"),
                "applied_count": orchestrator_result.get("updated_totals", {}).get("manual_payment_input_flow", {}).get("applied_count"),
                "preserved_count": orchestrator_result.get("updated_totals", {}).get("manual_payment_input_flow", {}).get("preserved_count"),
            },
            "prior_year_pending_cells": flow.get("prior_year_pending_cells"),
        },
        "safety": {
            "excel_desktop_opened": False,
            "official_workbook_written": False,
            "export_generated": False,
            "interface_changed": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "rows_inserted": 0,
        },
    }
    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"pc_pgto_engine_checkpoint_{timestamp}.json"
    md_path = exports_path / f"PC_PGTO_ENGINE_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _field_map() -> list[dict[str, Any]]:
    return [
        {
            "campo_interface": field["field"],
            "tributo": field["tax"],
            "tipo": field["kind"],
            "mes": field["month"],
            "celula_destino": f"P&C PGTO!{field['cell']}",
            "regra": "mensal; se informado substitui em memoria; se ausente preserva planilha base",
            "status": "mapped",
        }
        for field in PC_PGTO_INPUT_CATALOG
    ]


def _markdown(report: dict[str, Any]) -> str:
    fv = report["formula_validation"]
    inputs = report["manual_payment_inputs"]
    lines = [
        "# P&C PGTO Engine Checkpoint",
        "",
        f"- status: `{report['status']}`",
        f"- engine_status: `{report['engine_status']}`",
        f"- manual_input_status: `{report['manual_input_status']}`",
        f"- ui_pending_status: `{report['ui_pending_status']}`",
        f"- export_pending_status: `{report['export_pending_status']}`",
        f"- prior_year_pending_status: `{report['prior_year_pending_status']}`",
        f"- execution_time_seconds: `{report['execution_time_seconds']}`",
        "- workbook oficial escrito: false",
        "- export generated: false",
        "- write_validated_released: false",
        "",
        "## Formula Validation",
        "",
        f"- formulas fisicas incluindo array formulas: `{fv['physical_formula_total_including_arrays']}`",
        f"- formulas texto: `{fv['text_formula_total']}`",
        f"- formulas matriciais: `{fv['array_formula_total']}`",
        f"- formulas validadas total: `{fv['validated_total_formulas']}`",
        f"- cobertura incluindo array formulas: `{fv['coverage_including_arrays_percent']}%`",
        f"- divergencias: `{fv['divergences']}`",
        f"- pendencias totais: `{fv['pending_total']}`",
        "",
        "## Volatile Date Reference",
        "",
        f"- today_source: `{(fv.get('formula_reference_context') or {}).get('today_source')}`",
        f"- today_formula_cell: `{(fv.get('formula_reference_context') or {}).get('today_formula_cell')}`",
        f"- today_cache_value: `{(fv.get('formula_reference_context') or {}).get('today_cache_value')}`",
        f"- selection_rule: `{(fv.get('formula_reference_context') or {}).get('selection_rule')}`",
        "",
        "## Active Month Inputs",
        "",
        f"- mes ativo: `{inputs['active_month']}`",
        f"- sem input applied_count: `{inputs['no_input_preservation']['applied_count']}`",
        f"- sem input preserved_count: `{inputs['no_input_preservation']['preserved_count']}`",
        f"- input simulado applied_count: `{inputs['simulated_input_direct_engine']['applied_count']}`",
        f"- orchestrator applied_count: `{inputs['simulated_input_orchestrator_run_sheet']['applied_count']}`",
        "",
        "## Field Map",
        "",
        "| campo | tributo | tipo | mes | celula destino | regra | status |",
        "|---|---|---|---:|---|---|---|",
    ]
    for item in inputs["field_map"]:
        lines.append(f"| {item['campo_interface']} | {item['tributo']} | {item['tipo']} | {item['mes']} | {item['celula_destino']} | {item['regra']} | {item['status']} |")
    lines.extend([
        "",
        "## Future",
        "",
        "`PC_PGTO_UI_INPUT_FIELDS_PENDING`",
        "",
        "`PC_PGTO_EXPORT_MATERIALIZATION_PENDING`",
        "",
        "`PC_PGTO_PRIOR_YEAR_INPUT_PENDING_BUSINESS_CONFIRMATION`",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro do motor P&C PGTO.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--month", type=int, default=4)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--pis-fonte", type=float, default=100.0)
    parser.add_argument("--pis-dcomp", type=float, default=200.0)
    parser.add_argument("--pis-darf", type=float, default=300.0)
    parser.add_argument("--cofins-fonte", type=float, default=400.0)
    parser.add_argument("--cofins-dcomp", type=float, default=500.0)
    parser.add_argument("--cofins-darf", type=float, default=600.0)
    args = parser.parse_args()
    report = run_checkpoint(
        args.base_file,
        args.exports_dir,
        args.month,
        args.year,
        args.pis_fonte,
        args.pis_dcomp,
        args.pis_darf,
        args.cofins_fonte,
        args.cofins_dcomp,
        args.cofins_darf,
    )
    print(json.dumps({
        "status": report["status"],
        "manual_input_status": report["manual_input_status"],
        "formulas_total": report["formula_validation"]["physical_formula_total_including_arrays"],
        "validated": report["formula_validation"]["validated_total_formulas"],
        "divergences": report["formula_validation"]["divergences"],
        "pending": report["formula_validation"]["pending_total"],
        "json": report["report_files"]["json"],
        "markdown": report["report_files"]["markdown"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
