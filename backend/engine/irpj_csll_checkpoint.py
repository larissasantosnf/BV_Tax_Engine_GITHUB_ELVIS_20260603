from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from core.workbook_loader import WorkbookLoader
from engines.csll_engine import Engine as CsllEngine
from engines.irpj_engine import Engine as IrpjEngine


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
EXTERNAL_SHEETS = ("01", "02", "AA", "LALUR", "P&C", "ISS", "CT", "OFD", "LAIR", "Check PDD", "CSLL", "IRPJ")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    workbook = load_workbook(base_path, data_only=False, read_only=False, keep_vba=base_path.suffix.lower() == ".xlsm")
    values_workbook = load_workbook(base_path, data_only=True, read_only=True, keep_vba=base_path.suffix.lower() == ".xlsm")
    try:
        reports = []
        for canonical_name, engine_cls in (("CSLL", CsllEngine), ("IRPJ", IrpjEngine)):
            _check_timeout(started, timeout_seconds, f"diagnostico {canonical_name}")
            report = _diagnose_sheet(base_path, workbook, values_workbook, canonical_name, engine_cls, started, timeout_seconds)
            reports.append(report)
    finally:
        workbook.close()
        values_workbook.close()

    generated_files = {}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for report in reports:
        slug = report["sheet_key"].lower()
        json_path = exports_path / f"{slug}_engine_diagnostic_{timestamp}.json"
        md_path = exports_path / f"{report['sheet_key']}_ENGINE_DIAGNOSTIC_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(_markdown(report), encoding="utf-8")
        generated_files[report["sheet_key"]] = report["report_files"]

    summary = {
        "status": "IRPJ_CSLL_VIEWER_INPUT_CLASSIFIED",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "sheets": {
            report["sheet_key"]: {
                "status": report["status"],
                "diagnostic_status": report["diagnostic_status"],
                "classification": report["classification"]["classification"],
                "formula_count": report["sheet"].get("formula_count"),
                "manual_inputs_count": len(report["manual_inputs"]["candidates"]),
                "dependencies": [item["sheet"] for item in report["dependencies"]["reads_external_sheets"]],
            }
            for report in reports
        },
        "report_files": generated_files,
        "execution_time_seconds": round(time.monotonic() - started, 3),
    }
    summary_path = exports_path / f"irpj_csll_viewer_input_summary_{timestamp}.json"
    summary["summary_file"] = str(summary_path)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return summary


def _diagnose_sheet(
    base_path: Path,
    workbook,
    values_workbook,
    canonical_name: str,
    engine_cls,
    started: float,
    timeout_seconds: int,
) -> dict[str, Any]:
    sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, canonical_name)
    if not sheet_name:
        return {
            "sheet_key": canonical_name,
            "status": f"{canonical_name}_ENGINE_DIAGNOSED",
            "diagnostic_status": f"{canonical_name}_ENGINE_DIAGNOSED",
            "sheet": {"exists": False, "name": canonical_name},
            "classification": {"classification": "FUTURE_ENGINE"},
            "safety": {"write_validated_released": False, "formulas_replaced_by_values": 0},
        }
    worksheet = workbook[sheet_name]
    values_ws = values_workbook[sheet_name]
    formulas, filled_cells, accounts = _scan_sheet(worksheet, values_ws, started, timeout_seconds)
    dependencies = _dependency_summary(formulas, exclude=canonical_name)
    engine_result = engine_cls(canonical_name).simulate(
        base_path,
        base_path,
        [{"destination": canonical_name, "account": "999"}],
        {
            "_include_rows": False,
            "_sheet_models": {
                canonical_name: {
                    "sheet_name": sheet_name,
                    "exists": True,
                    "rows": [],
                    "max_row": worksheet.max_row,
                    "max_column": worksheet.max_column,
                }
            },
        },
    )
    return {
        "sheet_key": canonical_name,
        "status": f"{canonical_name}_VIEWER_INPUT_CLASSIFIED",
        "diagnostic_status": f"{canonical_name}_ENGINE_DIAGNOSED",
        "compare_only_status": f"{canonical_name}_COMPARE_ONLY_NOT_PROMOTED",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "sheet": {
            "exists": True,
            "name": sheet_name,
            "state": getattr(worksheet, "sheet_state", "visible"),
            "max_row": worksheet.max_row,
            "max_column": worksheet.max_column,
            "filled_cells_approx": filled_cells,
            "formula_count": len(formulas),
            "merge_count": len(worksheet.merged_cells.ranges),
            "merge_samples": [str(item) for item in list(worksheet.merged_cells.ranges)[:10]],
        },
        "structure": {
            "main_blocks": _main_blocks(worksheet),
            "calculation_areas": _calculation_areas(worksheet),
            "account_rows_detected": len(accounts),
            "account_samples": accounts[:12],
            "subtotal_or_total_rows": _total_rows(worksheet),
            "has_lote_or_contabil_keywords": _has_lote_keywords(worksheet),
            "has_new_account_treatment_pattern": False,
        },
        "manual_inputs": {
            "candidates": _manual_inputs(worksheet),
            "interpretation": "Campos sem formula em areas rotuladas como parametro/aliquota/justificativa/observacao devem ser mapeados, nao preenchidos automaticamente.",
        },
        "formulas": {
            "total": len(formulas),
            "family_counts": dict(Counter(item["family"] for item in formulas).most_common()),
            "sample_formulas": formulas[:20],
            "safe_formula_subset": "not_promoted",
            "reason_not_promoted": (
                f"{canonical_name} tem formulas amplas e interdependentes; promover compare_only completo exige etapa propria "
                "por familias e dependencias estabilizadas."
            ),
        },
        "dependencies": {
            "reads_external_sheets": dependencies,
            "sheets_reading_this_sheet": _sheets_reading(base_path, sheet_name),
        },
        "classification": {
            "classification": "VIEWER_INPUT",
            "also": ["COMPARE_ONLY_PARTIAL_CANDIDATE", "NOT_TREATMENT_DESTINATION"],
            "is_treatment_destination": False,
            "should_enter_treatment_screen_now": False,
            "manual_inputs_present": True,
            "recommended_status": f"{canonical_name}_VIEWER_INPUT_CLASSIFIED",
            "risk": "medio/alto para calculo completo; baixo como viewer/input preservado",
            "risks": [
                "Possui dependencias externas e formulas encadeadas.",
                "Possui celulas sem formula que podem funcionar como parametros/justificativas.",
                "Nao ha regra validada para insercao de conta nova.",
            ],
        },
        "engine_result": engine_result,
        "safety": {
            "excel_desktop_opened": False,
            "official_workbook_written": False,
            "export_generated": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "deep_scan_global": False,
            "treatment_insertion_enabled": False,
        },
        "recommendation": (
            f"Manter {canonical_name} como viewer/input por enquanto. Bloquear destino de tratamento. "
            "Mapear inputs manuais para UI futura e promover apenas familias pequenas de formula quando as dependencias estiverem maduras."
        ),
    }


def _scan_sheet(worksheet, values_ws, started: float, timeout_seconds: int) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
    formulas: list[dict[str, Any]] = []
    accounts: list[dict[str, Any]] = []
    filled = 0
    for row in worksheet.iter_rows():
        if time.monotonic() - started > timeout_seconds:
            raise TimeoutError(f"Timeout durante diagnostico de {worksheet.title}.")
        for cell in row:
            value = cell.value
            if value not in (None, ""):
                filled += 1
            if _is_formula(value):
                formulas.append({
                    "cell": cell.coordinate,
                    "formula": str(value),
                    "cached_value": values_ws[cell.coordinate].value,
                    "family": _formula_family(str(value)),
                    "dependencies": sorted(_formula_dependencies(str(value))),
                })
        account = _account_key(worksheet.cell(row[0].row, 2).value)
        if account:
            accounts.append({
                "row": row[0].row,
                "account": account,
                "description": worksheet.cell(row[0].row, 3).value,
            })
    return formulas, filled, accounts


def _main_blocks(worksheet) -> list[dict[str, Any]]:
    blocks = []
    max_row = min(worksheet.max_row or 0, 220)
    for row in range(1, max_row + 1):
        values = [worksheet.cell(row, col).value for col in range(1, min(worksheet.max_column or 0, 8) + 1)]
        text_values = [str(value).strip() for value in values if isinstance(value, str) and value.strip()]
        if not text_values:
            continue
        has_account = any(_account_key(value) for value in values)
        formula_like = any(text.startswith("=") for text in text_values)
        if not has_account and not formula_like:
            joined = " | ".join(text_values)
            if len(joined) >= 6:
                blocks.append({"row": row, "label": joined[:180]})
    return blocks[:35]


def _calculation_areas(worksheet) -> list[dict[str, Any]]:
    areas = []
    for row in range(1, min(worksheet.max_row or 0, 250) + 1):
        formula_count = 0
        label = None
        for col in range(1, min(worksheet.max_column or 0, 25) + 1):
            value = worksheet.cell(row, col).value
            if _is_formula(value):
                formula_count += 1
            if label is None and isinstance(value, str) and not value.startswith("=") and len(value.strip()) > 5:
                label = value.strip()
        if formula_count >= 3:
            areas.append({"row": row, "label": label, "formula_count": formula_count})
    return areas[:40]


def _manual_inputs(worksheet) -> list[dict[str, Any]]:
    candidates = []
    keywords = ("ALIQU", "JUSTIFIC", "OBS", "PARAM", "MOTIVO", "EXPLICA", "MANUAL")
    max_row = min(worksheet.max_row or 0, 220)
    max_col = min(worksheet.max_column or 0, 25)
    for row in range(1, max_row + 1):
        row_values = [worksheet.cell(row, col).value for col in range(1, max_col + 1)]
        row_text = " ".join(str(value).upper() for value in row_values if isinstance(value, str))
        if not any(keyword in row_text for keyword in keywords):
            continue
        for col in range(1, max_col + 1):
            cell = worksheet.cell(row, col)
            value = cell.value
            if value not in (None, "") and not _is_formula(value):
                candidates.append({
                    "cell": cell.coordinate,
                    "value": value,
                    "row_context": row_text[:220],
                })
        if len(candidates) >= 30:
            break
    return candidates[:30]


def _total_rows(worksheet) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        labels = [worksheet.cell(row, col).value for col in range(1, min(worksheet.max_column or 0, 6) + 1)]
        label = " ".join(str(item) for item in labels if item not in (None, ""))
        upper = label.upper()
        if any(token in upper for token in ("TOTAL", "SUBTOTAL", "SALDO", "BASE DE CALCULO", "BASE DE CÁLCULO")):
            rows.append({"row": row, "label": label[:180]})
    return rows[:50]


def _has_lote_keywords(worksheet) -> bool:
    for row in range(1, min(worksheet.max_row or 0, 180) + 1):
        for col in range(1, min(worksheet.max_column or 0, 25) + 1):
            value = worksheet.cell(row, col).value
            if isinstance(value, str) and any(token in value.upper() for token in ("LOTE", "CONTABIL", "CONTÁBIL")):
                return True
    return False


def _dependency_summary(formulas: list[dict[str, Any]], exclude: str) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    for item in formulas:
        for dep in item["dependencies"]:
            if dep == exclude:
                continue
            counter[dep] += 1
            examples.setdefault(dep, [])
            if len(examples[dep]) < 5:
                examples[dep].append(item["cell"])
    return [{"sheet": key, "formula_count": count, "example_cells": examples.get(key, [])} for key, count in counter.most_common()]


def _sheets_reading(base_path: Path, target_sheet: str) -> list[dict[str, Any]]:
    try:
        sheet_paths = _sheet_xml_paths(base_path)
        result = []
        target_upper = target_sheet.upper()
        with ZipFile(base_path) as archive:
            for sheet_name, path in sheet_paths.items():
                if sheet_name == target_sheet:
                    continue
                content = archive.read(path).decode("utf-8", errors="ignore").upper()
                if f"{target_upper}!" in content or f"'{target_upper}'!" in content:
                    result.append({"sheet": sheet_name, "reference_detected": True})
        return result
    except Exception as exc:
        return [{"error": str(exc)}]


def _sheet_xml_paths(base_path: Path) -> dict[str, str]:
    ns = {
        "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
    }
    with ZipFile(base_path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    rid_to_target = {node.attrib["Id"]: node.attrib["Target"] for node in rels.findall("pkg:Relationship", ns)}
    paths = {}
    for node in workbook.findall("main:sheets/main:sheet", ns):
        name = node.attrib.get("name")
        rid = node.attrib.get(f"{{{ns['rel']}}}id")
        target = rid_to_target.get(rid or "", "")
        if name and target:
            paths[name] = "xl/" + target.lstrip("/")
    return paths


def _formula_family(formula: str) -> str:
    upper = formula.upper()
    if "VLOOKUP" in upper or "PROCV" in upper:
        return "lookup_vlookup"
    if "SUMIFS" in upper or "SOMASES" in upper:
        return "sumifs"
    if "SUMIF" in upper or "SOMASE" in upper:
        return "sumif"
    if "INDIRECT" in upper:
        return "indirect_dynamic_reference"
    if "IFERROR" in upper or "ISERROR" in upper:
        return "error_guard"
    if "IF(" in upper:
        return "if_logic"
    if "ROUND" in upper:
        return "round_arithmetic"
    if "SUM(" in upper:
        return "sum_arithmetic"
    if "!" in upper:
        return "external_reference"
    return "other_formula"


def _formula_dependencies(formula: str) -> set[str]:
    deps = set()
    upper = formula.upper()
    for sheet in EXTERNAL_SHEETS:
        patterns = {f"{sheet.upper()}!", f"'{sheet.upper()}'!"}
        if sheet in {"01", "02"}:
            patterns.update({f"'{sheet}'!", f"{sheet}!"})
        if any(pattern in upper for pattern in patterns):
            deps.add(sheet)
    if "SEMESTRE" in upper:
        deps.add("SEMESTRE01/02")
    return deps


def _is_formula(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("=")


def _account_key(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text if re.fullmatch(r"\d{20,30}", text) else ""


def _markdown(report: dict[str, Any]) -> str:
    sheet = report.get("sheet", {})
    formulas = report.get("formulas", {})
    classification = report.get("classification", {})
    deps = report.get("dependencies", {})
    lines = [
        f"# {report['sheet_key']} Engine Diagnostic",
        "",
        f"- status: `{report.get('status')}`",
        f"- diagnostic_status: `{report.get('diagnostic_status')}`",
        f"- compare_only_status: `{report.get('compare_only_status')}`",
        f"- sheet exists: `{sheet.get('exists')}`",
        f"- state: `{sheet.get('state')}`",
        f"- dimensions: `{sheet.get('max_row')}` x `{sheet.get('max_column')}`",
        f"- filled cells approx: `{sheet.get('filled_cells_approx')}`",
        f"- formulas: `{formulas.get('total')}`",
        f"- merges: `{sheet.get('merge_count')}`",
        f"- classification: `{classification.get('classification')}`",
        f"- treatment destination now: `{classification.get('should_enter_treatment_screen_now')}`",
        f"- manual inputs mapped: `{len(report.get('manual_inputs', {}).get('candidates', []))}`",
        f"- risk: {classification.get('risk')}",
        "",
        "## Dependencies",
        "",
    ]
    for item in deps.get("reads_external_sheets", []):
        lines.append(f"- `{item['sheet']}`: {item['formula_count']} formulas; exemplos {item['example_cells']}")
    lines.extend([
        "",
        "## Sheets Reading This Sheet",
        "",
        ", ".join(item.get("sheet", "") for item in deps.get("sheets_reading_this_sheet", []) if item.get("sheet")) or "Nenhuma referencia detectada.",
        "",
        "## Recommendation",
        "",
        report.get("recommendation", ""),
    ])
    return "\n".join(lines) + "\n"


def _check_timeout(started: float, timeout_seconds: int, stage: str) -> None:
    if time.monotonic() - started > timeout_seconds:
        raise TimeoutError(f"Timeout durante {stage}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnostico seguro de IRPJ e CSLL.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    summary = run_checkpoint(args.base_file, args.exports_dir, args.timeout_seconds)
    print(json.dumps({
        "status": summary["status"],
        "sheets": summary["sheets"],
        "report_files": summary["report_files"],
        "summary_file": summary["summary_file"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
