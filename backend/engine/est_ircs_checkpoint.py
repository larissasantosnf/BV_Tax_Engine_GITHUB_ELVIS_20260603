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
from engines.est_ircs_engine import Engine as EstIrcsEngine
from engines.partial_formula_engine import formula_dependencies, formula_family


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 180,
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
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "EST-IRCS")
        if not sheet_name:
            report = _missing_report(base_path)
        else:
            worksheet = workbook[sheet_name]
            values_ws = values_workbook[sheet_name]
            formulas, filled_cells, manual_inputs = _scan_sheet(worksheet, values_ws, started, timeout_seconds)
            engine_result = EstIrcsEngine("EST-IRCS").simulate(
                base_path,
                base_path,
                [{"destination": "EST-IRCS", "account": "999"}],
                {
                    "_include_rows": False,
                    "_evaluate_partial_formulas": True,
                    "_timeout_seconds": timeout_seconds,
                    "_sheet_models": {
                        "EST-IRCS": {
                            "sheet_name": sheet_name,
                            "exists": True,
                            "rows": [],
                            "max_row": worksheet.max_row,
                            "max_column": worksheet.max_column,
                        }
                    },
                },
            )
            partial = engine_result.get("updated_totals", {}).get("partial_formula_validation", {})
            status = _status_from_partial(partial)
            report = {
                "status": status,
                "diagnostic_status": "EST_IRCS_ENGINE_DIAGNOSED",
                "future_status": "EST_IRCS_TREATMENT_INSERTION_FUTURE_BUSINESS_RULE_REQUIRED",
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
                    "irpj_blocks": _keyword_rows(worksheet, ("IRPJ", "IRPJ/CS", "IR ")),
                    "csll_blocks": _keyword_rows(worksheet, ("CSLL", "CS ")),
                    "pc_like_blocks": _keyword_rows(worksheet, ("PIS", "COFINS", "P&C", "PIS/COFINS")),
                    "account_rows_detected": _account_rows(worksheet),
                    "manual_or_parameter_cells": manual_inputs,
                    "total_or_result_rows": _total_rows(worksheet),
                    "automatic_new_account_insertion_enabled": False,
                },
                "formulas": {
                    "total": len(formulas),
                    "family_counts": dict(Counter(item["family"] for item in formulas).most_common()),
                    "sample_formulas": formulas[:20],
                },
                "compare_only": {
                    "total_formulas": partial.get("total_formulas", 0),
                    "calculated": partial.get("implemented", 0),
                    "compared": partial.get("compared", 0),
                    "validated": partial.get("validated", 0),
                    "coverage_percent": _coverage(partial),
                    "divergent_count": partial.get("divergent_count", 0),
                    "pending_count": partial.get("pending_count", 0),
                    "pending_family_counts": partial.get("pending_family_counts", {}),
                    "pending_type_counts": partial.get("pending_type_counts", {}),
                    "divergences": partial.get("divergences", []),
                    "pending_sample": partial.get("pending", []),
                    "implemented_families": engine_result.get("updated_totals", {}).get("implemented_families", []),
                },
                "dependencies": {
                    "reads_external_sheets": _dependency_summary(formulas),
                    "sheets_reading_est_ircs": _sheets_reading_est_ircs(base_path),
                },
                "classification": {
                    "is_treatment_destination": False,
                    "new_account_auto_insert_enabled": False,
                    "manual_input_mapped": bool(manual_inputs),
                    "recommended_status": status,
                    "future_insertion_status": "EST_IRCS_TREATMENT_INSERTION_FUTURE_BUSINESS_RULE_REQUIRED",
                    "risk": (
                        "medio: calculo atual fecha em compare_only, mas insercao futura exige regra de negocio "
                        "para classificar base IRPJ/CSLL/PIS-COFINS e reflexos."
                    ),
                },
                "engine_result": engine_result,
                "safety": {
                    "excel_desktop_opened": False,
                    "official_workbook_written": False,
                    "export_generated": False,
                    "write_validated_released": False,
                    "formulas_replaced_by_values": 0,
                    "deep_scan_global": False,
                    "est_ircs_new_account_insertion_enabled": False,
                },
                "recommendation": (
                    "EST-IRCS pode ser considerada motor de calculo em memoria no modo compare_only. "
                    "Nao habilitar insercao automatica agora; qualquer ajuste/conta nova exige regra de negocio futura "
                    "para bloco de IRPJ, CSLL e/ou PIS/COFINS."
                ),
            }
    finally:
        workbook.close()
        values_workbook.close()

    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"est_ircs_engine_checkpoint_{timestamp}.json"
    md_path = exports_path / f"EST_IRCS_ENGINE_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _missing_report(base_path: Path) -> dict[str, Any]:
    return {
        "status": "EST_IRCS_ENGINE_DIAGNOSED",
        "diagnostic_status": "EST_IRCS_ENGINE_DIAGNOSED",
        "source_file": str(base_path),
        "sheet": {"exists": False, "name": "EST-IRCS"},
        "recommendation": "Sheet EST-IRCS ausente; manter fora do fluxo mensal ate avaliacao.",
        "safety": {"write_validated_released": False, "formulas_replaced_by_values": 0},
    }


def _scan_sheet(worksheet, values_ws, started: float, timeout_seconds: int) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
    formulas: list[dict[str, Any]] = []
    manual_inputs: list[dict[str, Any]] = []
    filled = 0
    for row in worksheet.iter_rows():
        if time.monotonic() - started > timeout_seconds:
            raise TimeoutError("Timeout durante checkpoint EST-IRCS.")
        for cell in row:
            value = cell.value
            if value not in (None, ""):
                filled += 1
            if _is_formula(value):
                formula = str(value)
                formulas.append({
                    "cell": cell.coordinate,
                    "formula": formula,
                    "cached_value": values_ws[cell.coordinate].value,
                    "family": formula_family(formula),
                    "dependencies": sorted(_normalized_deps(formula)),
                })
            elif value not in (None, "") and _looks_like_input_cell(worksheet, cell.row, cell.column):
                manual_inputs.append({
                    "cell": cell.coordinate,
                    "value": value,
                    "left_label": worksheet.cell(cell.row, max(cell.column - 1, 1)).value,
                    "above_label": worksheet.cell(max(cell.row - 1, 1), cell.column).value,
                })
    return formulas, filled, manual_inputs[:60]


def _normalized_deps(formula: str) -> set[str]:
    return {dep.strip("-& ") for dep in formula_dependencies(formula)}


def _looks_like_input_cell(worksheet, row: int, col: int) -> bool:
    value = worksheet.cell(row, col).value
    if isinstance(value, str) and value.startswith("="):
        return False
    if row <= 8:
        return True
    nearby = " ".join(str(worksheet.cell(row, index).value or "") for index in range(max(1, col - 3), min(worksheet.max_column, col + 3) + 1))
    return any(token in nearby.upper() for token in ("INPUT", "MANUAL", "TAXA", "ALIQUOTA", "ALÍQUOTA", "ESTIMATIVA", "IRPJ", "CSLL", "PIS", "COFINS"))


def _main_blocks(worksheet) -> list[dict[str, Any]]:
    blocks = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        text_values = [
            str(worksheet.cell(row, col).value).strip()
            for col in range(1, min(worksheet.max_column or 0, 8) + 1)
            if isinstance(worksheet.cell(row, col).value, str)
            and worksheet.cell(row, col).value.strip()
            and not str(worksheet.cell(row, col).value).startswith("=")
        ]
        if text_values:
            label = " | ".join(text_values)
            if len(label) >= 5:
                blocks.append({"row": row, "label": label[:180]})
    return blocks[:60]


def _keyword_rows(worksheet, keywords: tuple[str, ...]) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        label = " ".join(str(worksheet.cell(row, col).value or "") for col in range(1, min(worksheet.max_column or 0, 10) + 1))
        upper = label.upper()
        if any(keyword in upper for keyword in keywords):
            rows.append({"row": row, "label": label[:180]})
    return rows[:50]


def _account_rows(worksheet) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        for col in range(1, min(worksheet.max_column or 0, 8) + 1):
            key = _account_key(worksheet.cell(row, col).value)
            if key:
                rows.append({
                    "row": row,
                    "column": worksheet.cell(row, col).column_letter,
                    "account": key,
                    "description": worksheet.cell(row, col + 1).value if col < worksheet.max_column else None,
                })
                break
    return rows[:80]


def _total_rows(worksheet) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        label = " ".join(str(worksheet.cell(row, col).value or "") for col in range(1, min(worksheet.max_column or 0, 10) + 1))
        upper = label.upper()
        if any(token in upper for token in ("TOTAL", "SALDO", "RESULTADO", "BASE", "ESTIMATIVA", "IRPJ", "CSLL")):
            rows.append({"row": row, "label": label[:180]})
    return rows[:80]


def _dependency_summary(formulas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    for item in formulas:
        for dep in item["dependencies"]:
            counter[dep] += 1
            examples.setdefault(dep, [])
            if len(examples[dep]) < 5:
                examples[dep].append(item["cell"])
    return [{"sheet": key, "formula_count": count, "example_cells": examples.get(key, [])} for key, count in counter.most_common()]


def _sheets_reading_est_ircs(base_path: Path) -> list[dict[str, Any]]:
    try:
        sheet_paths = _sheet_xml_paths(base_path)
        result = []
        needles = ("EST-IRCS!", "'EST-IRCS'!", "EST IRCS!", "'EST IRCS'!")
        with ZipFile(base_path) as archive:
            for sheet_name, path in sheet_paths.items():
                if sheet_name == "EST-IRCS":
                    continue
                content = archive.read(path).decode("utf-8", errors="ignore")
                if any(needle in content for needle in needles):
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


def _status_from_partial(partial: dict[str, Any]) -> str:
    total = int(partial.get("total_formulas") or 0)
    validated = int(partial.get("validated") or 0)
    divergent = int(partial.get("divergent_count") or 0)
    pending = int(partial.get("pending_count") or 0)
    if total and validated == total and not divergent and not pending:
        return "EST_IRCS_COMPARE_ONLY_COMPLETE"
    if validated and not divergent:
        return "EST_IRCS_PARTIAL_ENGINE_VALIDATED"
    if pending:
        return "EST_IRCS_COMPARE_ONLY_PENDING_DEPENDENCY"
    return "EST_IRCS_ENGINE_DIAGNOSED"


def _coverage(partial: dict[str, Any]) -> float:
    total = int(partial.get("total_formulas") or 0)
    validated = int(partial.get("validated") or 0)
    return round((validated / total) * 100, 2) if total else 0.0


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
    compare = report.get("compare_only", {})
    deps = report.get("dependencies", {})
    lines = [
        "# EST-IRCS Engine Checkpoint",
        "",
        f"- status: `{report.get('status')}`",
        f"- diagnostic_status: `{report.get('diagnostic_status')}`",
        f"- future_status: `{report.get('future_status')}`",
        f"- sheet exists: `{sheet.get('exists')}`",
        f"- state: `{sheet.get('state')}`",
        f"- dimensions: `{sheet.get('max_row')}` x `{sheet.get('max_column')}`",
        f"- filled cells approx: `{sheet.get('filled_cells_approx')}`",
        f"- formulas: `{sheet.get('formula_count')}`",
        f"- merges: `{sheet.get('merge_count')}`",
        f"- formulas calculated: `{compare.get('calculated')}`",
        f"- formulas compared: `{compare.get('compared')}`",
        f"- formulas validated: `{compare.get('validated')}`",
        f"- coverage: `{compare.get('coverage_percent')}`%",
        f"- divergences: `{compare.get('divergent_count')}`",
        f"- pending: `{compare.get('pending_count')}`",
        "- formulas substituidas por valor: 0",
        "- write_validated_released: false",
        "- export generated: false",
        "",
        "## Formula Families",
        "",
    ]
    for key, value in report.get("formulas", {}).get("family_counts", {}).items():
        lines.append(f"- `{key}`: {value}")
    lines.extend(["", "## Dependencies", ""])
    if deps.get("reads_external_sheets"):
        for item in deps["reads_external_sheets"]:
            lines.append(f"- `{item['sheet']}`: {item['formula_count']} formulas; exemplos {item['example_cells']}")
    else:
        lines.append("- nenhuma dependencia externa detectada")
    lines.extend(["", "## Manual/Input Mapping", ""])
    manual = report.get("structure", {}).get("manual_or_parameter_cells", [])
    if manual:
        for item in manual[:25]:
            lines.append(f"- `{item['cell']}`: {item.get('value')!r}")
    else:
        lines.append("- nenhum input manual relevante detectado pelo checkpoint leve")
    lines.extend(["", "## Future Rule", "", "`EST_IRCS_TREATMENT_INSERTION_FUTURE_BUSINESS_RULE_REQUIRED`"])
    lines.extend(["", "## Recommendation", "", report.get("recommendation", "")])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro da sheet EST-IRCS.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=180)
    args = parser.parse_args()
    report = run_checkpoint(args.base_file, args.exports_dir, args.timeout_seconds)
    print(json.dumps({
        "status": report.get("status"),
        "diagnostic_status": report.get("diagnostic_status"),
        "future_status": report.get("future_status"),
        "formulas": report.get("compare_only", {}).get("total_formulas"),
        "validated": report.get("compare_only", {}).get("validated"),
        "divergences": report.get("compare_only", {}).get("divergent_count"),
        "pending": report.get("compare_only", {}).get("pending_count"),
        "json": report.get("report_files", {}).get("json"),
        "markdown": report.get("report_files", {}).get("markdown"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
