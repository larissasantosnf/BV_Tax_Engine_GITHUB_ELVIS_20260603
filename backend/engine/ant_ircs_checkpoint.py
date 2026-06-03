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
from engines.ant_ircs_engine import Engine as AntIrcsEngine, ANT_OPTION_FIELDS


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    month: int = 4,
    year: int = 2026,
    simulated_irpj_option: str = "Estimativa",
    simulated_csll_option: str = "Estimativa",
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    no_input_result = AntIrcsEngine("ANT-IRCS").simulate(
        base_path,
        base_path,
        [],
        {"month": month, "year": year, "_include_rows": False},
    )
    simulated_options = {
        f"irpj_opcao_{month:02d}": simulated_irpj_option,
        f"csll_opcao_{month:02d}": simulated_csll_option,
    }
    simulated_session = {
        "month": month,
        "year": year,
        "ant_ircs_options": simulated_options,
        "_include_rows": False,
        "_evaluate_partial_formulas": True,
        "_timeout_seconds": 180,
    }
    direct_result = AntIrcsEngine("ANT-IRCS").simulate(base_path, base_path, [], simulated_session)
    orchestrator_result = SimulationOrchestrator().run_sheet(
        base_file=base_path,
        balancete_file=base_path,
        session=simulated_session,
        sheet_name="ANT-IRCS",
    )

    partial = direct_result["updated_totals"]["partial_formula_validation"]
    diagnostic = direct_result["updated_totals"]["formula_diagnostic"]
    text_total = int(partial.get("total_formulas") or 0)
    array_total = int(diagnostic.get("array_formula_count") or 0)
    array_validated = int(diagnostic.get("array_validated_count") or 0)
    array_pending = int(diagnostic.get("array_pending_count") or 0) + int(diagnostic.get("array_divergent_count") or 0)
    physical_total = text_total + array_total
    validated = int(partial.get("validated") or 0) + array_validated
    pending = int(partial.get("pending_count") or 0) + array_pending
    status = (
        "ANT_IRCS_COMPARE_ONLY_COMPLETE"
        if physical_total and validated == physical_total and pending == 0 and int(partial.get("divergent_count") or 0) == 0
        else "ANT_IRCS_COMPARE_ONLY_PENDING_DEPENDENCY"
    )
    if direct_result["updated_totals"]["manual_option_flow"].get("applied_count", 0) > 0:
        manual_status = "ANT_IRCS_MANUAL_OPTION_FLOW_VALIDATED"
    else:
        manual_status = "ANT_IRCS_MANUAL_OPTION_FLOW_MAPPED"

    report = {
        "status": status,
        "engine_status": "ANT_IRCS_ENGINE_DIAGNOSED",
        "manual_option_status": manual_status,
        "ui_pending_status": "ANT_IRCS_UI_OPTION_FIELDS_PENDING",
        "export_pending_status": "ANT_IRCS_EXPORT_MATERIALIZATION_PENDING",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "sheet": {
            "name": "ANT-IRCS",
            "classification": "CALCULATION_ENGINE + MANUAL_OPTION_INPUT",
            "treatment_destination_enabled": False,
            "append_generic_enabled": False,
            "pis_cofins_scope": "OUT_OF_SCOPE_FOR_ANT_IRCS",
            "main_blocks": [
                {"name": "Antecipacao IRPJ", "rows": "9:27"},
                {"name": "Check contabil IRPJ", "rows": "30:40"},
                {"name": "Antecipacao CSLL", "rows": "43:61"},
                {"name": "Check contabil CSLL", "rows": "64:74"},
            ],
        },
        "formula_validation": {
            "physical_formula_total_including_arrays": physical_total,
            "text_formula_total": text_total,
            "array_formula_total": array_total,
            "validated_text_formulas": int(partial.get("validated") or 0),
            "validated_array_formulas": array_validated,
            "validated_total_formulas": validated,
            "coverage_including_arrays_percent": round((validated / physical_total) * 100, 4) if physical_total else 0,
            "coverage_text_formulas_percent": round((int(partial.get("validated") or 0) / text_total) * 100, 4) if text_total else 0,
            "divergences": int(partial.get("divergent_count") or 0) + int(diagnostic.get("array_divergent_count") or 0),
            "pending_total": pending,
            "pending_text_formula_count": int(partial.get("pending_count") or 0),
            "pending_array_formula_count": array_pending,
            "pending_type_counts": {
                **(partial.get("pending_type_counts") or {}),
                **({"ARRAY_FORMULA": array_pending} if array_pending else {}),
            },
            "family_counts": partial.get("family_counts") or {},
            "implemented_family_counts": partial.get("implemented_family_counts") or {},
            "dependencies": partial.get("dependencies") or [],
            "array_formula_cells": diagnostic.get("array_formula_cells") or [],
            "array_validated_cells": diagnostic.get("array_validated_cells") or [],
            "array_pending_cells": diagnostic.get("array_pending_cells") or [],
            "array_divergences": diagnostic.get("array_divergences") or [],
        },
        "manual_options": {
            "input_contract": "session.manual_inputs.ANT_IRCS or session.ant_ircs_options",
            "field_map": _field_map(),
            "no_input_preservation": {
                "status": no_input_result["updated_totals"]["manual_option_flow"].get("status"),
                "applied_count": no_input_result["updated_totals"]["manual_option_flow"].get("applied_count"),
                "preserved_count": no_input_result["updated_totals"]["manual_option_flow"].get("preserved_count"),
            },
            "simulated_input_direct_engine": {
                "options": simulated_options,
                "status": direct_result["updated_totals"]["manual_option_flow"].get("status"),
                "applied_count": direct_result["updated_totals"]["manual_option_flow"].get("applied_count"),
                "preserved_count": direct_result["updated_totals"]["manual_option_flow"].get("preserved_count"),
                "applied_options": [
                    item for item in direct_result["updated_totals"]["manual_option_flow"].get("options", [])
                    if item.get("status") == "manual_option_applied"
                ],
            },
            "simulated_input_orchestrator_run_sheet": {
                "status": orchestrator_result.get("status"),
                "manual_option_status": orchestrator_result.get("updated_totals", {}).get("manual_option_status"),
                "applied_count": orchestrator_result.get("updated_totals", {}).get("manual_option_flow", {}).get("applied_count"),
                "preserved_count": orchestrator_result.get("updated_totals", {}).get("manual_option_flow", {}).get("preserved_count"),
            },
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
    json_path = exports_path / f"ant_ircs_engine_checkpoint_{timestamp}.json"
    md_path = exports_path / f"ANT_IRCS_ENGINE_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _field_map() -> list[dict[str, Any]]:
    rows = []
    for field in ANT_OPTION_FIELDS:
        rows.append({
            "campo_interface": field["field"],
            "tributo": "IRPJ" if field["field"].startswith("irpj_") else "CSLL",
            "mes": field["month"],
            "suggested_option": f"ANT-IRCS!{field['suggested_cell']}",
            "selected_option": f"ANT-IRCS!{field['selected_cell']}",
            "regra": "opcao mensal; se informado substitui em memoria; se ausente preserva planilha base",
            "status": "mapped",
        })
    return rows


def _markdown(report: dict[str, Any]) -> str:
    fv = report["formula_validation"]
    mo = report["manual_options"]
    lines = [
        "# ANT-IRCS Engine Checkpoint",
        "",
        f"- status: `{report['status']}`",
        f"- engine_status: `{report['engine_status']}`",
        f"- manual_option_status: `{report['manual_option_status']}`",
        f"- ui_pending_status: `{report['ui_pending_status']}`",
        f"- export_pending_status: `{report['export_pending_status']}`",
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
        f"- formulas texto validadas: `{fv['validated_text_formulas']}`",
        f"- formulas matriciais validadas: `{fv['validated_array_formulas']}`",
        f"- formulas validadas total: `{fv['validated_total_formulas']}`",
        f"- cobertura texto: `{fv['coverage_text_formulas_percent']}%`",
        f"- cobertura incluindo array formulas: `{fv['coverage_including_arrays_percent']}%`",
        f"- divergencias: `{fv['divergences']}`",
        f"- pendencias totais: `{fv['pending_total']}`",
        f"- pendencias array formula: `{fv['pending_array_formula_count']}`",
        "",
        "## Manual Option Fields",
        "",
        "| campo | tributo | mes | suggested_option | selected_option | regra | status |",
        "|---|---|---:|---|---|---|---|",
    ]
    for item in mo["field_map"]:
        lines.append(f"| {item['campo_interface']} | {item['tributo']} | {item['mes']} | {item['suggested_option']} | {item['selected_option']} | {item['regra']} | {item['status']} |")
    lines.extend([
        "",
        "## Manual Option Validation",
        "",
        f"- sem input applied_count: `{mo['no_input_preservation']['applied_count']}`",
        f"- sem input preserved_count: `{mo['no_input_preservation']['preserved_count']}`",
        f"- input simulado applied_count: `{mo['simulated_input_direct_engine']['applied_count']}`",
        f"- orchestrator applied_count: `{mo['simulated_input_orchestrator_run_sheet']['applied_count']}`",
        "",
        "## Future",
        "",
        "`ANT_IRCS_UI_OPTION_FIELDS_PENDING`",
        "",
        "`ANT_IRCS_EXPORT_MATERIALIZATION_PENDING`",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro do motor ANT-IRCS.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--month", type=int, default=4)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--irpj-option", default="Estimativa")
    parser.add_argument("--csll-option", default="Estimativa")
    args = parser.parse_args()
    report = run_checkpoint(args.base_file, args.exports_dir, args.month, args.year, args.irpj_option, args.csll_option)
    print(json.dumps({
        "status": report["status"],
        "manual_option_status": report["manual_option_status"],
        "formulas_total": report["formula_validation"]["physical_formula_total_including_arrays"],
        "validated": report["formula_validation"]["validated_total_formulas"],
        "divergences": report["formula_validation"]["divergences"],
        "pending": report["formula_validation"]["pending_total"],
        "json": report["report_files"]["json"],
        "markdown": report["report_files"]["markdown"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
