from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from core.validation_engine import SimulationOrchestrator
from core.workbook_loader import WorkbookLoader
from engines.lair_engine import Engine as LairEngine


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
DEFAULT_BALANCETE = Path(r"c:\Users\larissa.silva.dos.s1\Desktop\template balancete.xlsx")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    balancete_file: str | Path = DEFAULT_BALANCETE,
    month: int = 4,
    year: int = 2026,
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    balancete_path = Path(balancete_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)

    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")
    if not balancete_path.exists():
        raise FileNotFoundError(f"Balancete nao encontrado: {balancete_path}")

    pc_account = "7119990000000000002000000"
    detection = {
        "pending_accounts": [
            {
                "account": pc_account,
                "description": "Smoke receita P&C para LAIR",
                "balance": 0,
                "account_type": "A",
            }
        ]
    }
    treatments = {
        pc_account: {
            "destination": "P&C",
            "group": "receitas_grupo_7",
            "description": "Smoke receita P&C para LAIR",
        }
    }
    session = {
        "session_id": "lair_post_treatment_checkpoint",
        "company": "Banco BV",
        "month": int(month),
        "year": int(year),
        "detection": detection,
        "treatments": treatments,
    }

    lair_result = SimulationOrchestrator().run_sheet(base_path, balancete_path, session, "LAIR")
    _check_timeout(started, timeout_seconds, "calculo LAIR em memoria")
    cache_compare = _compare_against_cache(base_path, lair_result)
    _check_timeout(started, timeout_seconds, "comparacao cache LAIR")

    updated = lair_result.get("updated_totals", {}) or {}
    pending_rules = lair_result.get("pending_rules", []) or []
    cache_divergences = cache_compare["divergences"]
    pc_status = updated.get("pc_dependency_status")
    pc_source = updated.get("pc_dependency_source")

    final_status = "LAIR_COMPARE_ONLY_COMPLETE"
    status_reason = "Todas as formulas mapeadas foram calculadas em memoria e a comparacao de cache nao apontou divergencias."
    if pending_rules:
        final_status = "LAIR_COMPARE_ONLY_PENDING_DEPENDENCY"
        status_reason = "Existem pendencias de dependencia no calculo em memoria da LAIR."
    elif pc_status not in ("PC_INSERTION_ENGINE_VALIDATED", "SIMULATED"):
        final_status = "LAIR_COMPARE_ONLY_PENDING_DEPENDENCY"
        status_reason = "Dependencia P&C ainda nao esta em status seguro para fechamento compare_only completo."
    elif cache_divergences:
        final_status = "LAIR_COMPARE_ONLY_PENDING_DEPENDENCY"
        status_reason = (
            "A LAIR calculou em memoria, mas a comparacao com cache da planilha base e apenas diagnostica "
            "em cenario rollforward e apontou diferencas."
        )
    elif month != _base_month(base_path):
        final_status = "LAIR_VIEWER_CALCULATION_VALIDATED"
        status_reason = (
            "A LAIR calculou em memoria sem pendencias usando dependencias integradas; cache da base historica "
            "nao e criterio conclusivo para rollforward mensal."
        )

    report = {
        "status": final_status,
        "status_reason": status_reason,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "safe_lair_post_treatment_memory_checkpoint",
        "inputs": {
            "base_file": str(base_path),
            "balancete_file": str(balancete_path),
            "month": int(month),
            "year": int(year),
        },
        "safety": {
            "excel_desktop_opened": False,
            "official_workbook_written": False,
            "export_generated": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "deep_scan_global": False,
            "timeout_seconds": timeout_seconds,
        },
        "lair_engine": {
            "engine_file": "backend/engines/lair_engine.py",
            "result_status": lair_result.get("status"),
            "total_formula_rules": len(LairEngine.FORMULAS),
            "calculated_formula_rules": updated.get("calculated_formulas", 0),
            "pending_rules": pending_rules,
            "dependencies": updated.get("dependencies", []),
            "pc_dependency_status": pc_status,
            "pc_dependency_source": pc_source,
            "receives_treatment_or_input": False,
            "module_nature": "viewer_calculation_sheet",
        },
        "pc_impact": {
            "pc_treatment_simulated": treatments[pc_account],
            "pc_status_seen_by_lair": pc_status,
            "pc_source_seen_by_lair": pc_source,
            "interpretation": (
                "P&C foi usada como dependencia em memoria pelo orquestrador. "
                "Isso valida a ligacao tecnica, mas P&C ainda nao materializa export e nao fecha a LAIR por si so."
            ),
        },
        "cache_comparison": cache_compare,
        "e14_review": cache_compare["cells"].get("E14", {}),
        "recommendation": _recommendation(final_status),
        "write_validated_released": False,
        "formulas_replaced_by_values": 0,
        "execution_time_seconds": round(time.monotonic() - started, 3),
    }

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"lair_post_treatment_checkpoint_{timestamp}.json"
    md_path = exports_path / f"LAIR_POST_TREATMENT_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _compare_against_cache(base_file: Path, lair_result: dict[str, Any]) -> dict[str, Any]:
    rows = lair_result.get("rows", []) or []
    formula_wb = load_workbook(base_file, data_only=False, read_only=True, keep_vba=base_file.suffix.lower() == ".xlsm")
    value_wb = load_workbook(base_file, data_only=True, read_only=True, keep_vba=base_file.suffix.lower() == ".xlsm")
    try:
        sheet_name = WorkbookLoader.find_sheet_name(formula_wb.sheetnames, "LAIR")
        if not sheet_name:
            return {
                "scope": "cache_unavailable",
                "compared": 0,
                "validated": 0,
                "divergences": [],
                "cells": {},
            }
        formula_ws = formula_wb[sheet_name]
        value_ws = value_wb[sheet_name]
        cells: dict[str, Any] = {}
        divergences = []
        validated = 0
        for address, expected_formula in LairEngine.FORMULAS.items():
            motor_value = _row_value(rows, address)
            cache_value = value_ws[address].value
            formula_original = formula_ws[address].value
            compatible = _compatible(motor_value, cache_value)
            if compatible:
                validated += 1
            else:
                divergences.append({
                    "cell": address,
                    "motor_value": motor_value,
                    "excel_cached_value": cache_value,
                    "formula_original": formula_original,
                })
            cells[address] = {
                "formula_original": formula_original,
                "formula_expected_by_engine": expected_formula,
                "motor_value": motor_value,
                "excel_cached_value": cache_value,
                "cache_compatible": compatible,
            }
        return {
            "scope": "diagnostic_against_base_workbook_cache",
            "note": "Em rollforward mensal, o cache da planilha base pode ser de mes anterior e nao e criterio final de homologacao.",
            "compared": len(LairEngine.FORMULAS),
            "validated": validated,
            "divergent_count": len(divergences),
            "divergences": divergences,
            "cells": cells,
        }
    finally:
        formula_wb.close()
        value_wb.close()


def _row_value(rows: list[list[dict[str, Any]]], address: str) -> Any:
    row_number, column_number = LairEngine._split_address(address)
    if row_number <= 0 or row_number > len(rows):
        return None
    row = rows[row_number - 1]
    if column_number <= 0 or column_number > len(row):
        return None
    return row[column_number - 1].get("value")


def _compatible(left: Any, right: Any) -> bool:
    if left in (None, "") and right in (None, ""):
        return True
    try:
        return abs(float(left) - float(right)) <= 0.01
    except (TypeError, ValueError):
        return str(left or "").strip() == str(right or "").strip()


def _base_month(base_file: Path) -> int | None:
    workbook = load_workbook(base_file, data_only=True, read_only=True, keep_vba=base_file.suffix.lower() == ".xlsm")
    try:
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "LALUR")
        if not sheet_name:
            return None
        value = workbook[sheet_name]["G8"].value
        return getattr(value, "month", None)
    finally:
        workbook.close()


def _recommendation(status: str) -> str:
    if status == "LAIR_COMPARE_ONLY_COMPLETE":
        return "Pode consolidar LAIR como compare_only completa neste escopo."
    if status == "LAIR_VIEWER_CALCULATION_VALIDATED":
        return "Manter LAIR como viewer/calculo validado em memoria; fechamento compare_only formal depende de cache oficial do periodo ou Golden Test."
    return "Manter LAIR como pending_dependency; revisar dependencias P&C/cache antes de declarar compare_only completo."


def _markdown(report: dict[str, Any]) -> str:
    cache = report["cache_comparison"]
    e14 = report["e14_review"]
    lines = [
        "# LAIR Post-Treatment Checkpoint",
        "",
        f"- status: `{report['status']}`",
        f"- motivo: {report['status_reason']}",
        f"- formulas mapeadas: `{report['lair_engine']['total_formula_rules']}`",
        f"- formulas calculadas em memoria: `{report['lair_engine']['calculated_formula_rules']}`",
        f"- dependencias: `{', '.join(report['lair_engine']['dependencies'])}`",
        f"- P&C status usado pela LAIR: `{report['lair_engine']['pc_dependency_status']}`",
        f"- P&C fonte usada pela LAIR: `{report['lair_engine']['pc_dependency_source']}`",
        f"- comparadas contra cache: `{cache['compared']}`",
        f"- validadas contra cache: `{cache['validated']}`",
        f"- divergencias contra cache: `{cache.get('divergent_count', len(cache.get('divergences', [])))}`",
        f"- E14 motor/cache: `{e14.get('motor_value')}` / `{e14.get('excel_cached_value')}`",
        f"- formulas substituidas por valor: `{report['formulas_replaced_by_values']}`",
        f"- write_validated_released: `{str(report['write_validated_released']).lower()}`",
        "",
        "## Observacao",
        "",
        cache.get("note", ""),
        "",
        "## Recomendacao",
        "",
        report["recommendation"],
    ]
    return "\n".join(lines) + "\n"


def _check_timeout(started: float, timeout_seconds: int, stage: str) -> None:
    if time.monotonic() - started > timeout_seconds:
        raise TimeoutError(f"Timeout durante {stage}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro da LAIR no fluxo mensal pos-tratamento.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--balancete-file", default=str(DEFAULT_BALANCETE))
    parser.add_argument("--month", type=int, default=4)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    report = run_checkpoint(
        base_file=args.base_file,
        balancete_file=args.balancete_file,
        month=args.month,
        year=args.year,
        exports_dir=args.exports_dir,
        timeout_seconds=args.timeout_seconds,
    )
    print(json.dumps({
        "status": report["status"],
        "formulas": report["lair_engine"]["total_formula_rules"],
        "calculated": report["lair_engine"]["calculated_formula_rules"],
        "cache_divergences": report["cache_comparison"].get("divergent_count"),
        "json": report["report_files"]["json"],
        "markdown": report["report_files"]["markdown"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
