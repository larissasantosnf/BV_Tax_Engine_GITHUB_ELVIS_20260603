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
from engines.ofd_engine import Engine as OfdEngine


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
EXTERNAL_SHEETS = ("01", "02", "AA", "LALUR", "P&C", "ISS", "IRPJ", "CSLL", "LAIR", "Check PDD", "CT", "OFD")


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
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "OFD")
        if not sheet_name:
            report = _missing_report(base_path)
        else:
            worksheet = workbook[sheet_name]
            values_ws = values_workbook[sheet_name]
            formulas, filled_cells, accounts = _scan_sheet(worksheet, values_ws, started, timeout_seconds)
            dependencies = _dependency_summary(formulas)
            report = {
                "status": "OFD_VIEWER_VALIDATOR_CLASSIFIED",
                "diagnostic_status": "OFD_ENGINE_DIAGNOSED",
                "compare_only_status": "OFD_COMPARE_ONLY_NOT_PROMOTED",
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
                    "columns": {
                        "A": "codigo/bloco eventual",
                        "B": "conta/parametro",
                        "C": "descricao",
                        "D": "check OK/NAO em varias linhas",
                        "E:J": "saldo, ajustes, entradas, saidas e saldo",
                        "K:L": "semestre/relacoes e valor a contabilizar",
                        "M:R": "labels/auxiliares e validacoes",
                    },
                    "account_rows_detected": len(accounts),
                    "account_samples": accounts[:12],
                    "subtotal_or_total_rows": _total_rows(worksheet),
                    "manual_or_parameter_cells": _manual_inputs(worksheet),
                    "sensitive_groups": _sensitive_groups(worksheet),
                    "has_lote_or_contabil_keywords": _has_lote_keywords(worksheet),
                },
                "formulas": {
                    "total": len(formulas),
                    "family_counts": dict(Counter(item["family"] for item in formulas).most_common()),
                    "sample_formulas": formulas[:20],
                    "safe_formula_subset": "not_promoted",
                    "reason_not_promoted": (
                        "OFD e fortemente acoplada a CT, AA, IRPJ, CSLL, LALUR e SEMESTRE dinamico. "
                        "Promocao compare_only completa exige etapa propria por familias e dependencias estabilizadas."
                    ),
                },
                "dependencies": {
                    "reads_external_sheets": dependencies,
                    "sheets_reading_ofd": _sheets_reading_ofd(base_path),
                    "related_to_ct": any(item["sheet"] == "CT" for item in dependencies),
                    "feeds_lalur": True,
                    "feeds_ct": True,
                },
                "classification": {
                    "classification": "OFD_VIEWER_VALIDATOR_CLASSIFIED",
                    "also": ["OFD_NOT_TREATMENT_DESTINATION", "OFD_COMPARE_ONLY_PARTIAL_CANDIDATE"],
                    "is_treatment_destination": False,
                    "should_enter_treatment_screen_now": False,
                    "monthly_memory_flow_required_now": False,
                    "recommended_status": "OFD_VIEWER_VALIDATOR_CLASSIFIED",
                    "risk": "alto para calculo completo; baixo como viewer/validador preservado",
                    "risks": [
                        "Dependencia forte de CT e posicao credito/obrigacao fiscal.",
                        "Blocos sensiveis de TVM/valor justo.",
                        "Formulas com AA, SEMESTRE dinamico, IRPJ, CSLL e LALUR.",
                        "Sem regra validada para insercao de conta nova.",
                    ],
                },
                "engine_result": OfdEngine("OFD").simulate(
                    base_path,
                    base_path,
                    [{"destination": "OFD", "account": "999"}],
                    {
                        "_include_rows": False,
                        "_sheet_models": {
                            "OFD": {
                                "sheet_name": sheet_name,
                                "exists": True,
                                "rows": [],
                                "max_row": worksheet.max_row,
                                "max_column": worksheet.max_column,
                            }
                        },
                    },
                ),
                "safety": {
                    "excel_desktop_opened": False,
                    "official_workbook_written": False,
                    "export_generated": False,
                    "write_validated_released": False,
                    "formulas_replaced_by_values": 0,
                    "deep_scan_global": False,
                    "ofd_treatment_insertion_enabled": False,
                },
                "recommendation": (
                    "Manter OFD como viewer/validador no fluxo atual. Nao usar como destino padrao de tratamento. "
                    "Se necessario, promover depois em compare_only por familias pequenas junto com CT/OFD e fontes estabilizadas."
                ),
            }
    finally:
        workbook.close()
        values_workbook.close()

    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"ofd_engine_diagnostic_{timestamp}.json"
    md_path = exports_path / f"OFD_ENGINE_DIAGNOSTIC_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _missing_report(base_path: Path) -> dict[str, Any]:
    return {
        "status": "OFD_ENGINE_DIAGNOSED",
        "diagnostic_status": "OFD_ENGINE_DIAGNOSED",
        "source_file": str(base_path),
        "sheet": {"exists": False, "name": "OFD"},
        "recommendation": "Sheet OFD ausente; manter fora do fluxo mensal.",
        "safety": {"write_validated_released": False, "formulas_replaced_by_values": 0},
    }


def _scan_sheet(worksheet, values_ws, started: float, timeout_seconds: int) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
    formulas: list[dict[str, Any]] = []
    accounts: list[dict[str, Any]] = []
    filled = 0
    for row in worksheet.iter_rows():
        if time.monotonic() - started > timeout_seconds:
            raise TimeoutError("Timeout durante diagnostico OFD.")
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
            accounts.append({"row": row[0].row, "account": account, "description": worksheet.cell(row[0].row, 3).value})
    return formulas, filled, accounts


def _main_blocks(worksheet) -> list[dict[str, Any]]:
    blocks = []
    for row in range(1, min(worksheet.max_row or 0, 332) + 1):
        values = [worksheet.cell(row, col).value for col in range(1, 4)]
        text_values = [str(value).strip() for value in values if isinstance(value, str) and value.strip()]
        if not text_values:
            continue
        has_account = bool(_account_key(values[1] if len(values) > 1 else None))
        formula_like = any(text.startswith("=") for text in text_values)
        if not has_account and not formula_like:
            joined = " | ".join(text_values)
            if len(joined) >= 6:
                blocks.append({"row": row, "label": joined[:180]})
    return blocks[:35]


def _total_rows(worksheet) -> list[dict[str, Any]]:
    rows = []
    for row in range(1, (worksheet.max_row or 0) + 1):
        label = " ".join(str(worksheet.cell(row, col).value) for col in (2, 3) if worksheet.cell(row, col).value not in (None, ""))
        upper = label.upper()
        if any(token in upper for token in ("TOTAL", "SUBTOTAL", "SALDO", "VALR A CONTABILIZAR", "VLR A CONTABILIZAR")):
            rows.append({"row": row, "label": label[:180]})
    return rows[:50]


def _manual_inputs(worksheet) -> list[dict[str, Any]]:
    candidates = []
    for address in ("A1", "K1", "B16", "B20"):
        cell = worksheet[address]
        candidates.append({"cell": address, "value": cell.value, "label": worksheet.cell(cell.row, cell.column + 1).value})
    return candidates


def _sensitive_groups(worksheet) -> list[dict[str, Any]]:
    groups = []
    keywords = ("TVM", "T.V.M", "VALOR JUSTO", "MTM", "OBRIGA", "DIFERID")
    for row in range(1, min(worksheet.max_row or 0, 332) + 1):
        text = " ".join(str(worksheet.cell(row, col).value or "") for col in range(1, 4)).upper()
        if any(keyword in text for keyword in keywords):
            groups.append({"row": row, "label": text[:180]})
    return groups[:40]


def _has_lote_keywords(worksheet) -> bool:
    for row in range(1, min(worksheet.max_row or 0, 120) + 1):
        for col in range(1, min(worksheet.max_column or 0, 18) + 1):
            value = worksheet.cell(row, col).value
            if isinstance(value, str) and any(token in value.upper() for token in ("LOTE", "CONTABIL", "CONTÁBIL")):
                return True
    return False


def _dependency_summary(formulas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    for item in formulas:
        for dep in item["dependencies"]:
            if dep == "OFD":
                continue
            counter[dep] += 1
            examples.setdefault(dep, [])
            if len(examples[dep]) < 5:
                examples[dep].append(item["cell"])
    return [{"sheet": key, "formula_count": count, "example_cells": examples.get(key, [])} for key, count in counter.most_common()]


def _sheets_reading_ofd(base_path: Path) -> list[dict[str, Any]]:
    try:
        sheet_paths = _sheet_xml_paths(base_path)
        result = []
        with ZipFile(base_path) as archive:
            for sheet_name, path in sheet_paths.items():
                if sheet_name == "OFD":
                    continue
                content = archive.read(path).decode("utf-8", errors="ignore")
                if "OFD!" in content or "'OFD'!" in content:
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
        return "indirect_dynamic_semester"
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
        "# OFD Engine Diagnostic",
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
        f"- recommended_status: `{classification.get('recommended_status')}`",
        f"- treatment destination now: `{classification.get('should_enter_treatment_screen_now')}`",
        f"- monthly memory flow required now: `{classification.get('monthly_memory_flow_required_now')}`",
        f"- risk: {classification.get('risk')}",
        "",
        "## Dependencies",
        "",
    ]
    for item in deps.get("reads_external_sheets", []):
        lines.append(f"- `{item['sheet']}`: {item['formula_count']} formulas; exemplos {item['example_cells']}")
    lines.extend([
        "",
        "## Sheets Reading OFD",
        "",
        ", ".join(item.get("sheet", "") for item in deps.get("sheets_reading_ofd", []) if item.get("sheet")) or "Nenhuma referencia detectada.",
        "",
        "## Recommendation",
        "",
        report.get("recommendation", ""),
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnostico seguro da sheet OFD.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    report = run_checkpoint(args.base_file, args.exports_dir, args.timeout_seconds)
    print(json.dumps({
        "status": report.get("status"),
        "diagnostic_status": report.get("diagnostic_status"),
        "formulas": report.get("formulas", {}).get("total"),
        "recommended_status": report.get("classification", {}).get("recommended_status"),
        "json": report.get("report_files", {}).get("json"),
        "markdown": report.get("report_files", {}).get("markdown"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
