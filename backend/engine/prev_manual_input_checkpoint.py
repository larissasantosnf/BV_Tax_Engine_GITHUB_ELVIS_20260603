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
from engines.prev_engine import Engine as PrevEngine, PREV_INPUT_FIELDS


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    simulated_field: str = "remuneracao_abril",
    simulated_value: float = 123456.78,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    no_input_result = PrevEngine("PREV").simulate(
        base_path,
        base_path,
        [],
        {"_include_rows": False},
    )
    simulated_session = {
        "month": 4,
        "year": 2026,
        "prev_inputs": {simulated_field: simulated_value},
        "_include_rows": True,
    }
    direct_result = PrevEngine("PREV").simulate(
        base_path,
        base_path,
        [],
        simulated_session,
    )
    orchestrator_result = SimulationOrchestrator().run_sheet(
        base_file=base_path,
        balancete_file=base_path,
        session=simulated_session,
        sheet_name="PREV",
    )
    direct_flow = direct_result["updated_totals"]["manual_input_flow"]
    orchestrator_flow = orchestrator_result["updated_totals"]["manual_input_flow"]
    status = (
        "PREV_MANUAL_INPUT_FLOW_VALIDATED"
        if direct_flow.get("applied_count") == 1
        and orchestrator_flow.get("applied_count") == 1
        and no_input_result["updated_totals"]["manual_input_flow"].get("applied_count") == 0
        else "PREV_MANUAL_INPUT_FLOW_MAPPED"
    )
    report = {
        "status": status,
        "mapped_status": "PREV_MANUAL_INPUT_FLOW_MAPPED",
        "ui_pending_status": "PREV_UI_INPUT_FIELDS_PENDING",
        "export_pending_status": "PREV_EXPORT_MATERIALIZATION_PENDING",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "input_contract": {
            "accepted_session_keys": ["manual_inputs.PREV", "prev_inputs"],
            "field_map": _field_map(),
            "rules": [
                "Se usuario informar valor novo, aplicar em memoria na celula correta.",
                "Se usuario nao informar valor, preservar valor existente na planilha base.",
                "Registrar manual_input_applied ou manual_input_preserved.",
                "Export futuro deve materializar estes valores nas celulas destino.",
            ],
        },
        "no_input_preservation": {
            "status": no_input_result["updated_totals"]["manual_input_flow"].get("status"),
            "applied_count": no_input_result["updated_totals"]["manual_input_flow"].get("applied_count"),
            "preserved_count": no_input_result["updated_totals"]["manual_input_flow"].get("preserved_count"),
            "sample_fields": no_input_result["updated_totals"]["manual_input_flow"].get("fields", [])[:4],
        },
        "simulated_input_direct_engine": {
            "field": simulated_field,
            "value": simulated_value,
            "status": direct_flow.get("status"),
            "applied_count": direct_flow.get("applied_count"),
            "preserved_count": direct_flow.get("preserved_count"),
            "applied_field": _find_field(direct_flow, simulated_field),
            "before_after": direct_flow.get("before_after"),
        },
        "simulated_input_orchestrator_run_sheet": {
            "status": orchestrator_result.get("status"),
            "manual_input_status": orchestrator_result.get("updated_totals", {}).get("manual_input_status"),
            "applied_count": orchestrator_flow.get("applied_count"),
            "preserved_count": orchestrator_flow.get("preserved_count"),
            "applied_field": _find_field(orchestrator_flow, simulated_field),
            "before_after": orchestrator_flow.get("before_after"),
        },
        "future_interface": {
            "status": "PREV_UI_INPUT_FIELDS_PENDING",
            "requirement": "Interface futura deve exibir os campos mensais de remuneracao optante e enviar valores na sessao.",
        },
        "future_export": {
            "status": "PREV_EXPORT_MATERIALIZATION_PENDING",
            "requirement": "Export futuro deve gravar inputs manuais nas celulas PREV!C8:C19 antes de salvar a planilha final.",
        },
        "safety": {
            "excel_desktop_opened": False,
            "official_workbook_written": False,
            "export_generated": False,
            "interface_changed": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        },
    }
    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"prev_manual_input_flow_checkpoint_{timestamp}.json"
    md_path = exports_path / f"PREV_MANUAL_INPUT_FLOW_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _field_map() -> list[dict[str, Any]]:
    return [
        {
            "campo_interface": field["field"],
            "origem": "RH / valor manual informado pela Dani",
            "celula_destino_prev": f"PREV!{field['cell']}",
            "regra": "mensal; se informado substitui em memoria; se ausente preserva planilha base; limite calculado em coluna D como 20%",
            "status": "mapped",
            "mes": field["month"],
            "label": field["label"],
        }
        for field in PREV_INPUT_FIELDS
    ]


def _find_field(flow: dict[str, Any], field_name: str) -> dict[str, Any] | None:
    for item in flow.get("fields", []):
        if item.get("field") == field_name:
            return item
    return None


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# PREV Manual Input Flow Checkpoint",
        "",
        f"- status: `{report.get('status')}`",
        f"- mapped_status: `{report.get('mapped_status')}`",
        f"- ui_pending_status: `{report.get('ui_pending_status')}`",
        f"- export_pending_status: `{report.get('export_pending_status')}`",
        f"- execution_time_seconds: `{report.get('execution_time_seconds')}`",
        "- workbook oficial escrito: false",
        "- export generated: false",
        "- write_validated_released: false",
        "",
        "## Field Map",
        "",
        "| campo da interface | origem | celula destino | regra | status |",
        "|---|---|---|---|---|",
    ]
    for item in report.get("input_contract", {}).get("field_map", []):
        lines.append(f"| {item['campo_interface']} | {item['origem']} | {item['celula_destino_prev']} | {item['regra']} | {item['status']} |")
    lines.extend([
        "",
        "## Validation",
        "",
        f"- no input applied_count: `{report.get('no_input_preservation', {}).get('applied_count')}`",
        f"- no input preserved_count: `{report.get('no_input_preservation', {}).get('preserved_count')}`",
        f"- direct engine applied_count: `{report.get('simulated_input_direct_engine', {}).get('applied_count')}`",
        f"- orchestrator applied_count: `{report.get('simulated_input_orchestrator_run_sheet', {}).get('applied_count')}`",
        "",
        "## Future",
        "",
        "`PREV_UI_INPUT_FIELDS_PENDING`",
        "",
        "`PREV_EXPORT_MATERIALIZATION_PENDING`",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro do fluxo de input manual da PREV.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--simulated-field", default="remuneracao_abril")
    parser.add_argument("--simulated-value", type=float, default=123456.78)
    args = parser.parse_args()
    report = run_checkpoint(args.base_file, args.exports_dir, args.simulated_field, args.simulated_value)
    print(json.dumps({
        "status": report.get("status"),
        "ui_pending_status": report.get("ui_pending_status"),
        "export_pending_status": report.get("export_pending_status"),
        "direct_applied_count": report.get("simulated_input_direct_engine", {}).get("applied_count"),
        "orchestrator_applied_count": report.get("simulated_input_orchestrator_run_sheet", {}).get("applied_count"),
        "json": report.get("report_files", {}).get("json"),
        "markdown": report.get("report_files", {}).get("markdown"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
