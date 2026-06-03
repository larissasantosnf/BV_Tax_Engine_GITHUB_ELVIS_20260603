from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime
from importlib import import_module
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
from engines.partial_formula_engine import formula_dependencies, formula_family


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
VC_SHEETS = {
    "VC1": {
        "engine_module": "engines.vc1_engine",
        "diagnostic_status": "VC1_ENGINE_DIAGNOSED",
        "complete_status": "VC1_COMPARE_ONLY_COMPLETE",
        "partial_status": "VC1_PARTIAL_ENGINE_VALIDATED",
        "pending_status": "VC1_COMPARE_ONLY_PENDING_DEPENDENCY",
    },
    "VC2": {
        "engine_module": "engines.vc2_engine",
        "diagnostic_status": "VC2_ENGINE_DIAGNOSED",
        "complete_status": "VC2_COMPARE_ONLY_COMPLETE",
        "partial_status": "VC2_PARTIAL_ENGINE_VALIDATED",
        "pending_status": "VC2_COMPARE_ONLY_PENDING_DEPENDENCY",
    },
}


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 120,
    sheets: list[str] | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    selected = [sheet.upper() for sheet in (sheets or list(VC_SHEETS))]
    reports: dict[str, Any] = {}
    for sheet in selected:
        if sheet not in VC_SHEETS:
            raise ValueError(f"Sheet VC desconhecida: {sheet}")
        reports[sheet] = _run_sheet_checkpoint(base_path, exports_path, sheet, timeout_seconds)

    return {
        "status": "VC_COMPARE_ONLY_CHECKPOINT_COMPLETE",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "execution_time_seconds": round(time.monotonic() - started, 3),
        "sheets": reports,
    }


def _run_sheet_checkpoint(base_path: Path, exports_path: Path, sheet_key: str, timeout_seconds: int) -> dict[str, Any]:
    started = time.monotonic()
    config = VC_SHEETS[sheet_key]
    workbook = load_workbook(base_path, data_only=False, read_only=False, keep_vba=False)
    values_workbook = load_workbook(base_path, data_only=True, read_only=True, keep_vba=False)
    try:
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, sheet_key)
        if not sheet_name:
            report = _missing_report(base_path, sheet_key, config)
        else:
            worksheet = workbook[sheet_name]
            values_ws = values_workbook[sheet_name]
            formulas, filled_cells, manual_inputs = _scan_sheet(worksheet, values_ws, started, timeout_seconds)
            engine_cls = import_module(config["engine_module"]).Engine
            engine_result = engine_cls(sheet_key).simulate(
                base_path,
                base_path,
                [{"destination": sheet_key, "account": "999"}],
                {
                    "_include_rows": False,
                    "_evaluate_partial_formulas": True,
                    "_timeout_seconds": timeout_seconds,
                    "_sheet_models": {
                        sheet_key: {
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
            status = _status_from_partial(partial, config)
            structure = _structure_map(worksheet, values_ws, manual_inputs)
            report = {
                "status": status,
                "diagnostic_status": config["diagnostic_status"],
                "future_status": "PTAX_AUTO_FETCH_FUTURE",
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
                "structure": structure,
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
                    "sheets_reading_this_sheet": _sheets_reading_target(base_path, sheet_name),
                    "reads_vc_peer": any(dep.get("sheet") in ({"VC1", "VC2"} - {sheet_key}) for dep in _dependency_summary(formulas)),
                },
                "ptax": {
                    "source": "workbook_live_value",
                    "ptax_cells": structure["ptax_cells"],
                    "workbook_macro_detected": _workbook_has_vba(base_path),
                    "ptax_macro_hint_detected": _vba_contains_text(base_path, "PTAX"),
                    "auto_fetch_enabled": False,
                    "future_status": "PTAX_AUTO_FETCH_FUTURE",
                    "future_rule": (
                        "O motor Python deve buscar PTAX por API para o ultimo dia util do mes selecionado; "
                        "se a API falhar, usar fallback manual e pedir confirmacao da usuaria. "
                        "A macro existente na planilha fica como referencia historica, nao como motor operacional futuro."
                    ),
                },
                "classification": {
                    "is_treatment_destination": False,
                    "manual_inputs_mapped": bool(manual_inputs),
                    "status_recommended": status,
                    "future_status": "PTAX_AUTO_FETCH_FUTURE",
                    "risk": "baixo/medio: calculo pequeno e validado; PTAX automatica fica fora desta rodada.",
                },
                "engine_result": engine_result,
                "safety": {
                    "excel_desktop_opened": False,
                    "official_workbook_written": False,
                    "export_generated": False,
                    "write_validated_released": False,
                    "formulas_replaced_by_values": 0,
                    "deep_scan_global": False,
                    "row_insertion_enabled": False,
                    "append_generic_enabled": False,
                },
                "recommendation": (
                    f"{sheet_key} pode ser considerada motor de calculo em memoria no modo compare_only. "
                    "Preservar PTAX/input vivo; nao habilitar tratamento, insercao, export ou busca automatica de PTAX nesta fase."
                ),
            }
    finally:
        workbook.close()
        values_workbook.close()

    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = sheet_key.lower()
    json_path = exports_path / f"{slug}_engine_checkpoint_{timestamp}.json"
    md_path = exports_path / f"{sheet_key}_ENGINE_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _missing_report(base_path: Path, sheet_key: str, config: dict[str, str]) -> dict[str, Any]:
    return {
        "status": config["diagnostic_status"],
        "diagnostic_status": config["diagnostic_status"],
        "future_status": "PTAX_AUTO_FETCH_FUTURE",
        "source_file": str(base_path),
        "sheet": {"exists": False, "name": sheet_key},
        "recommendation": f"Sheet {sheet_key} ausente; manter fora do fluxo mensal ate avaliacao.",
        "safety": {"write_validated_released": False, "formulas_replaced_by_values": 0},
    }


def _scan_sheet(worksheet, values_ws, started: float, timeout_seconds: int) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
    formulas: list[dict[str, Any]] = []
    manual_inputs: list[dict[str, Any]] = []
    filled = 0
    for row in worksheet.iter_rows():
        if time.monotonic() - started > timeout_seconds:
            raise TimeoutError(f"Timeout durante checkpoint {worksheet.title}.")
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
            elif value not in (None, "") and _looks_like_manual_or_parameter(worksheet, cell.row, cell.column):
                manual_inputs.append({
                    "cell": cell.coordinate,
                    "value": value,
                    "left_label": worksheet.cell(cell.row, max(cell.column - 1, 1)).value,
                    "row_label": worksheet.cell(cell.row, 2).value,
                    "above_label": worksheet.cell(max(cell.row - 1, 1), cell.column).value,
                })
    return formulas, filled, manual_inputs[:80]


def _structure_map(worksheet, values_ws, manual_inputs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "main_blocks": _main_blocks(worksheet),
        "period_cells": _keyword_cells(worksheet, values_ws, ("DATA", "PERIODO", "PERÍODO")),
        "ptax_cells": _keyword_row_values(worksheet, values_ws, ("PTAX", "USD VENDA", "DOLAR", "DÓLAR")),
        "prior_pl_cells": _keyword_row_values(worksheet, values_ws, ("PL ANTERIOR", "CUSTO INVESTIMENTO")),
        "exchange_variation_cells": _keyword_row_values(worksheet, values_ws, ("VARIAÇÃO CAMBIAL", "VARIACAO CAMBIAL", "RESULTADO DE VARIAÇÃO")),
        "manual_or_parameter_cells": manual_inputs,
        "calculated_cells_sample": _calculated_cells_sample(worksheet, values_ws),
        "automatic_row_insertion_enabled": False,
    }


def _normalized_deps(formula: str) -> set[str]:
    return {dep.strip("-& ") for dep in formula_dependencies(formula)}


def _looks_like_manual_or_parameter(worksheet, row: int, col: int) -> bool:
    value = worksheet.cell(row, col).value
    if isinstance(value, str) and value.startswith("="):
        return False
    row_text = " ".join(str(worksheet.cell(row, index).value or "") for index in range(1, min(worksheet.max_column, 20) + 1))
    nearby = " ".join(str(worksheet.cell(row, index).value or "") for index in range(max(1, col - 3), min(worksheet.max_column, col + 3) + 1))
    text = f"{row_text} {nearby}".upper()
    tokens = ("PTAX", "PL ANTERIOR", "CUSTO INVESTIMENTO", "VARIAÇÃO CAMBIAL", "VARIACAO CAMBIAL", "PERCENTUAL", "DATA")
    return any(token in text for token in tokens) and col != 2


def _main_blocks(worksheet) -> list[dict[str, Any]]:
    blocks = []
    for row in range(1, min(worksheet.max_row or 0, 35) + 1):
        values = [
            str(worksheet.cell(row, col).value).strip()
            for col in range(1, min(worksheet.max_column or 0, 12) + 1)
            if isinstance(worksheet.cell(row, col).value, str)
            and worksheet.cell(row, col).value.strip()
            and not str(worksheet.cell(row, col).value).startswith("=")
        ]
        if values:
            label = " | ".join(values)
            if len(label) >= 4:
                blocks.append({"row": row, "label": label[:220]})
    return blocks[:40]


def _keyword_cells(worksheet, values_ws, keywords: tuple[str, ...]) -> list[dict[str, Any]]:
    result = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        for col in range(1, (worksheet.max_column or 0) + 1):
            value = worksheet.cell(row, col).value
            if isinstance(value, str) and any(keyword in value.upper() for keyword in keywords):
                result.append({"cell": worksheet.cell(row, col).coordinate, "label": value, "cached_value": values_ws.cell(row, col).value})
    return result[:40]


def _keyword_row_values(worksheet, values_ws, keywords: tuple[str, ...]) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        row_values = [worksheet.cell(row, col).value for col in range(1, min(worksheet.max_column or 0, 20) + 1)]
        text = " ".join(str(value or "") for value in row_values).upper()
        if any(keyword in text for keyword in keywords):
            cells = []
            for col in range(1, min(worksheet.max_column or 0, 20) + 1):
                value = worksheet.cell(row, col).value
                cache = values_ws.cell(row, col).value
                if value not in (None, "") or cache not in (None, ""):
                    cells.append({"cell": worksheet.cell(row, col).coordinate, "formula_or_value": value, "cached_value": cache})
            rows.append({"row": row, "cells": cells})
    return rows[:25]


def _calculated_cells_sample(worksheet, values_ws) -> list[dict[str, Any]]:
    sample = []
    for row in worksheet.iter_rows():
        for cell in row:
            if _is_formula(cell.value):
                sample.append({"cell": cell.coordinate, "formula": cell.value, "cached_value": values_ws[cell.coordinate].value})
                if len(sample) >= 30:
                    return sample
    return sample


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


def _sheets_reading_target(base_path: Path, target_sheet: str) -> list[dict[str, Any]]:
    try:
        sheet_paths = _sheet_xml_paths(base_path)
        result = []
        needles = (f"{target_sheet}!", f"'{target_sheet}'!")
        with ZipFile(base_path) as archive:
            for sheet_name, path in sheet_paths.items():
                if sheet_name == target_sheet:
                    continue
                content = archive.read(path).decode("utf-8", errors="ignore")
                if any(needle in content for needle in needles):
                    result.append({"sheet": sheet_name, "reference_detected": True})
        return result
    except Exception as exc:
        return [{"error": str(exc)}]


def _workbook_has_vba(base_path: Path) -> bool:
    try:
        with ZipFile(base_path) as archive:
            return any(name.lower().endswith("vbaproject.bin") for name in archive.namelist())
    except Exception:
        return False


def _vba_contains_text(base_path: Path, text: str) -> bool:
    try:
        with ZipFile(base_path) as archive:
            for name in archive.namelist():
                if name.lower().endswith("vbaproject.bin"):
                    content = archive.read(name)
                    upper_content = content.upper()
                    token = text.upper()
                    return token.encode("utf-16le") in upper_content or token.encode() in upper_content
    except Exception:
        return False
    return False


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


def _status_from_partial(partial: dict[str, Any], config: dict[str, str]) -> str:
    total = int(partial.get("total_formulas") or 0)
    validated = int(partial.get("validated") or 0)
    divergent = int(partial.get("divergent_count") or 0)
    pending = int(partial.get("pending_count") or 0)
    if total and validated == total and not divergent and not pending:
        return config["complete_status"]
    if validated and not divergent:
        return config["partial_status"]
    if pending:
        return config["pending_status"]
    return config["diagnostic_status"]


def _coverage(partial: dict[str, Any]) -> float:
    total = int(partial.get("total_formulas") or 0)
    validated = int(partial.get("validated") or 0)
    return round((validated / total) * 100, 2) if total else 0.0


def _is_formula(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("=")


def _markdown(report: dict[str, Any]) -> str:
    sheet = report.get("sheet", {})
    compare = report.get("compare_only", {})
    structure = report.get("structure", {})
    deps = report.get("dependencies", {})
    lines = [
        f"# {sheet.get('name')} Engine Checkpoint",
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
        "- PTAX auto fetch: false",
        "- formulas substituidas por valor: 0",
        "- write_validated_released: false",
        "- export generated: false",
        "",
        "## Main Blocks",
        "",
    ]
    for item in structure.get("main_blocks", []):
        lines.append(f"- linha {item['row']}: {item['label']}")
    lines.extend(["", "## PTAX / Inputs", ""])
    ptax = report.get("ptax", {})
    lines.append(f"- workbook macro detected: `{ptax.get('workbook_macro_detected')}`")
    lines.append(f"- PTAX macro hint detected: `{ptax.get('ptax_macro_hint_detected')}`")
    lines.append("- PTAX auto fetch enabled now: `false`")
    for item in structure.get("ptax_cells", []):
        lines.append(f"- linha {item['row']}: {item['cells']}")
    if not structure.get("ptax_cells"):
        lines.append("- PTAX nao localizada por label")
    lines.extend(["", "## Formula Families", ""])
    for key, value in report.get("formulas", {}).get("family_counts", {}).items():
        lines.append(f"- `{key}`: {value}")
    lines.extend(["", "## Dependencies", ""])
    if deps.get("reads_external_sheets"):
        for item in deps["reads_external_sheets"]:
            lines.append(f"- `{item['sheet']}`: {item['formula_count']} formulas; exemplos {item['example_cells']}")
    else:
        lines.append("- nenhuma dependencia externa detectada")
    lines.extend(["", "## Future Rule", "", "`PTAX_AUTO_FETCH_FUTURE`: API do motor Python, fallback manual e confirmacao da usuaria. Macro da planilha fica como referencia historica."])
    lines.extend(["", "## Recommendation", "", report.get("recommendation", "")])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro das sheets VC1/VC2.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    parser.add_argument("--sheet", action="append", choices=sorted(VC_SHEETS), help="Opcional: rodar apenas uma sheet.")
    args = parser.parse_args()
    result = run_checkpoint(args.base_file, args.exports_dir, args.timeout_seconds, args.sheet)
    print(json.dumps({
        "status": result["status"],
        "sheets": {
            name: {
                "status": report.get("status"),
                "formulas": report.get("compare_only", {}).get("total_formulas"),
                "validated": report.get("compare_only", {}).get("validated"),
                "coverage_percent": report.get("compare_only", {}).get("coverage_percent"),
                "divergences": report.get("compare_only", {}).get("divergent_count"),
                "pending": report.get("compare_only", {}).get("pending_count"),
                "json": report.get("report_files", {}).get("json"),
                "markdown": report.get("report_files", {}).get("markdown"),
            }
            for name, report in result["sheets"].items()
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
