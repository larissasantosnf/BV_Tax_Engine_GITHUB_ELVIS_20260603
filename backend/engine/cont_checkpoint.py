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
from engines.cont_engine import Engine as ContEngine
from engines.partial_formula_engine import formula_dependencies, formula_family, to_number


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    workbook = load_workbook(base_path, data_only=False, read_only=False, keep_vba=False)
    values_workbook = load_workbook(base_path, data_only=True, read_only=True, keep_vba=False)
    try:
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "CONT")
        if not sheet_name:
            report = _missing_report(base_path)
        else:
            worksheet = workbook[sheet_name]
            values_ws = values_workbook[sheet_name]
            formulas, filled_cells = _scan_sheet(worksheet, values_ws, started, timeout_seconds)
            engine_result = ContEngine("CONT").simulate(
                base_path,
                base_path,
                [{"destination": "CONT", "account": "999"}],
                {
                    "_include_rows": False,
                    "_evaluate_partial_formulas": True,
                    "_timeout_seconds": timeout_seconds,
                    "_sheet_models": {
                        "CONT": {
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
            lote_preview = _lote_preview(values_ws)
            report = {
                "status": status,
                "diagnostic_status": "CONT_ENGINE_DIAGNOSED",
                "future_status": "CONT_LOTE_GENERATION_FUTURE",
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
                    "header_row": 5,
                    "launch_columns": {
                        "A": "Seq.",
                        "C": "DT_MOV",
                        "D": "COD_EVENTO",
                        "E": "COD_LANC",
                        "F": "EMP",
                        "G": "AGENCIA",
                        "H": "CTA_DEBITO",
                        "I": "CTA_CREDITO",
                        "J": "HISTORICO",
                        "K": "COMPL_HIST",
                        "L": "VAL_LANC",
                        "M": "RD",
                        "N": "RC",
                        "P": "VAL_LANC / check auxiliar",
                    },
                    "debit_credit_columns": {"debit": "H", "credit": "I", "amount": "L"},
                    "account_rows_detected": _account_rows(values_ws),
                    "manual_input_expected": False,
                    "automatic_row_insertion_enabled": False,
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
                "validations": {
                    "lote_generation_future": True,
                    "debit_credit_checks": lote_preview["checks"],
                    "launch_preview": lote_preview["preview"],
                    "candidate_launch_rows": lote_preview["candidate_launch_rows"],
                    "issues": lote_preview["issues"],
                    "issue_count": len(lote_preview["issues"]),
                },
                "dependencies": {
                    "reads_external_sheets": _dependency_summary(formulas),
                    "sheets_reading_cont": _sheets_reading_cont(base_path),
                    "likely_lote_sources": _lote_source_sheets(base_path),
                },
                "classification": {
                    "is_treatment_destination": False,
                    "manual_input_expected": False,
                    "new_account_auto_insert_enabled": False,
                    "recommended_status": status,
                    "future_lote_status": "CONT_LOTE_GENERATION_FUTURE",
                    "risk": "medio: calculo fecha em compare_only; geracao de lote deve ser etapa futura separada.",
                },
                "engine_result": engine_result,
                "safety": {
                    "excel_desktop_opened": False,
                    "official_workbook_written": False,
                    "export_generated": False,
                    "lote_generated": False,
                    "write_validated_released": False,
                    "formulas_replaced_by_values": 0,
                    "deep_scan_global": False,
                    "cont_treatment_insertion_enabled": False,
                },
                "recommendation": (
                    "CONT pode ser considerada motor de calculo/validacao em memoria no modo compare_only. "
                    "Nao habilitar tratamento, insercao de linha ou lote nesta fase; lote .001 deve ser implementado depois usando GeraLote/ListaLotes."
                ),
            }
    finally:
        workbook.close()
        values_workbook.close()

    report["execution_time_seconds"] = round(time.monotonic() - started, 3)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"cont_engine_checkpoint_{timestamp}.json"
    md_path = exports_path / f"CONT_ENGINE_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _missing_report(base_path: Path) -> dict[str, Any]:
    return {
        "status": "CONT_ENGINE_DIAGNOSED",
        "diagnostic_status": "CONT_ENGINE_DIAGNOSED",
        "source_file": str(base_path),
        "sheet": {"exists": False, "name": "CONT"},
        "recommendation": "Sheet CONT ausente; manter geracao de lote futura bloqueada.",
        "safety": {"write_validated_released": False, "formulas_replaced_by_values": 0},
    }


def _scan_sheet(worksheet, values_ws, started: float, timeout_seconds: int) -> tuple[list[dict[str, Any]], int]:
    formulas: list[dict[str, Any]] = []
    filled = 0
    for row in worksheet.iter_rows():
        if time.monotonic() - started > timeout_seconds:
            raise TimeoutError("Timeout durante checkpoint CONT.")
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
    return formulas, filled


def _normalized_deps(formula: str) -> set[str]:
    return {dep.strip("-& ") for dep in formula_dependencies(formula)}


def _main_blocks(worksheet) -> list[dict[str, Any]]:
    blocks = []
    for row in range(1, min(worksheet.max_row or 0, 80) + 1):
        text_values = [
            str(worksheet.cell(row, col).value).strip()
            for col in range(1, min(worksheet.max_column or 0, 12) + 1)
            if isinstance(worksheet.cell(row, col).value, str)
            and worksheet.cell(row, col).value.strip()
            and not str(worksheet.cell(row, col).value).startswith("=")
        ]
        if text_values:
            label = " | ".join(text_values)
            if len(label) >= 5:
                blocks.append({"row": row, "label": label[:220]})
    return blocks[:40]


def _account_rows(values_ws) -> list[dict[str, Any]]:
    rows = []
    for row in range(6, (values_ws.max_row or 0) + 1):
        debit = _account_key(values_ws.cell(row, 8).value)
        credit = _account_key(values_ws.cell(row, 9).value)
        amount = values_ws.cell(row, 12).value
        if debit or credit:
            rows.append({
                "row": row,
                "debit_account": debit,
                "credit_account": credit,
                "history": values_ws.cell(row, 10).value,
                "complement": values_ws.cell(row, 11).value,
                "amount": amount,
            })
    return rows[:80]


def _lote_preview(values_ws) -> dict[str, Any]:
    preview = []
    issues = []
    total_amount = 0.0
    candidate_rows = 0
    for row in range(6, (values_ws.max_row or 0) + 1):
        amount = values_ws.cell(row, 12).value
        amount_num = _safe_number(amount)
        if abs(amount_num) <= 0.01:
            continue
        candidate_rows += 1
        debit = _account_key(values_ws.cell(row, 8).value)
        credit = _account_key(values_ws.cell(row, 9).value)
        history = values_ws.cell(row, 10).value
        total_amount += amount_num
        item = {
            "row": row,
            "date": values_ws.cell(row, 3).value,
            "event": values_ws.cell(row, 4).value,
            "company": values_ws.cell(row, 6).value,
            "branch": values_ws.cell(row, 7).value,
            "debit_account": debit,
            "credit_account": credit,
            "history": history,
            "complement": values_ws.cell(row, 11).value,
            "amount": amount,
        }
        if len(preview) < 30:
            preview.append(item)
        if not debit or not credit:
            issues.append({"row": row, "type": "DEBIT_CREDIT_INCOMPLETE", "detail": "Linha com valor sem conta debito/credito completa."})
        if not str(history or "").strip():
            issues.append({"row": row, "type": "MISSING_HISTORY", "detail": "Linha com valor sem historico."})
    return {
        "candidate_launch_rows": candidate_rows,
        "preview": preview,
        "checks": {
            "amount_total_preview": round(total_amount, 2),
            "debit_credit_required_for_nonzero_amount": True,
            "history_required_for_nonzero_amount": True,
        },
        "issues": issues[:80],
    }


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


def _sheets_reading_cont(base_path: Path) -> list[dict[str, Any]]:
    try:
        sheet_paths = _sheet_xml_paths(base_path)
        result = []
        needles = ("CONT!", "'CONT'!")
        with ZipFile(base_path) as archive:
            for sheet_name, path in sheet_paths.items():
                if sheet_name == "CONT":
                    continue
                content = archive.read(path).decode("utf-8", errors="ignore")
                if any(needle in content for needle in needles):
                    result.append({"sheet": sheet_name, "reference_detected": True})
        return result
    except Exception as exc:
        return [{"error": str(exc)}]


def _lote_source_sheets(base_path: Path) -> list[str]:
    try:
        workbook = load_workbook(base_path, data_only=False, read_only=True, keep_vba=False)
        try:
            return [name for name in workbook.sheetnames if name in {"GeraLote", "ListaLotes"}]
        finally:
            workbook.close()
    except Exception:
        return []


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
        return "CONT_COMPARE_ONLY_COMPLETE"
    if validated and not divergent:
        return "CONT_PARTIAL_ENGINE_VALIDATED"
    if pending:
        return "CONT_COMPARE_ONLY_PENDING_DEPENDENCY"
    return "CONT_ENGINE_DIAGNOSED"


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


def _safe_number(value: Any) -> float:
    try:
        return to_number(value)
    except Exception:
        return 0.0


def _markdown(report: dict[str, Any]) -> str:
    sheet = report.get("sheet", {})
    compare = report.get("compare_only", {})
    validations = report.get("validations", {})
    deps = report.get("dependencies", {})
    lines = [
        "# CONT Engine Checkpoint",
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
        f"- candidate launch rows: `{validations.get('candidate_launch_rows')}`",
        f"- validation issues: `{validations.get('issue_count')}`",
        "- lote generated: false",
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
    lines.extend(["", "## Launch Columns", ""])
    for col, label in report.get("structure", {}).get("launch_columns", {}).items():
        lines.append(f"- `{col}`: {label}")
    lines.extend(["", "## Future Rule", "", "`CONT_LOTE_GENERATION_FUTURE`"])
    lines.extend(["", "## Recommendation", "", report.get("recommendation", "")])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint seguro da sheet CONT.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=300)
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
        "candidate_launch_rows": report.get("validations", {}).get("candidate_launch_rows"),
        "issues": report.get("validations", {}).get("issue_count"),
        "json": report.get("report_files", {}).get("json"),
        "markdown": report.get("report_files", {}).get("markdown"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
