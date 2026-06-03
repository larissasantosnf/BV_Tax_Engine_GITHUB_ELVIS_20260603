from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import EXPORTS_DIR
from core.workbook_loader import WorkbookLoader
from engines.iss_engine import Engine as ISSEngine


EXTERNAL_SHEETS = ("01", "02", "AA", "LALUR", "LAIR", "Check PDD", "CT", "OFD", "IRPJ", "CSLL", "P&C")


def diagnose_iss(base_file: str | Path) -> dict[str, Any]:
    base_path = Path(base_file)
    workbook = load_workbook(base_path, data_only=False, read_only=False, keep_vba=False)
    values_workbook = load_workbook(base_path, data_only=True, read_only=True, keep_vba=False)
    try:
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "ISS")
        if not sheet_name:
            return {"status": "ISS_ENGINE_DIAGNOSED", "exists": False}
        sheet = workbook[sheet_name]
        values_sheet = values_workbook[sheet_name]
        formulas: list[dict[str, Any]] = []
        formula_columns: Counter[str] = Counter()
        external_refs: Counter[str] = Counter()
        filled = 0
        cells_717: list[dict[str, Any]] = []
        account_candidates: list[dict[str, Any]] = []
        block_titles: list[dict[str, Any]] = []
        totals: list[dict[str, Any]] = []

        for row in sheet.iter_rows():
            non_empty_values = []
            for cell in row:
                value = cell.value
                if value not in (None, ""):
                    filled += 1
                    non_empty_values.append(str(value))
                if isinstance(value, str) and value.startswith("="):
                    formulas.append({"cell": cell.coordinate, "formula": value})
                    formula_columns[cell.column_letter] += 1
                    for external in EXTERNAL_SHEETS:
                        if re.search(rf"'{re.escape(external)}'!|{re.escape(external)}!", value, flags=re.IGNORECASE):
                            external_refs[external] += 1
                text = str(value or "")
                if "717" in text:
                    cells_717.append({"cell": cell.coordinate, "value": text[:180]})
                normalized_account = WorkbookLoader._normalize_account(value)
                if normalized_account:
                    account_candidates.append({
                        "cell": cell.coordinate,
                        "row": cell.row,
                        "column": cell.column,
                        "account": normalized_account,
                        "family": normalized_account[:3],
                        "description": _row_description(sheet, cell.row, cell.column),
                    })
            row_text = " ".join(non_empty_values).strip()
            if row_text:
                lower = row_text.lower()
                if any(token in lower for token in ("receita", "serviço", "servico", "iss", "dedu", "base", "imposto")) and len(block_titles) < 80:
                    block_titles.append({"row": row[0].row, "text": row_text[:220]})
                if any(token in lower for token in ("total", "subtotal", "base de cálculo", "base de calculo")):
                    totals.append({"row": row[0].row, "text": row_text[:220]})

        account_columns = Counter(item["column"] for item in account_candidates)
        likely_account_col = account_columns.most_common(1)[0][0] if account_columns else None
        formula_copy_columns = sorted(formula_columns)
        rows_717 = sorted({item["row"] for item in account_candidates if item["family"] == "717"})
        rows_717_operational_block = _continuous_family_block(account_candidates, "717")
        block_717 = _infer_block(rows_717_operational_block, totals)
        sheets_reading_iss = _find_sheets_reading_iss(base_path)

        return {
            "status": "ISS_ENGINE_DIAGNOSED",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "base_file": str(base_path),
            "exists": True,
            "sheet_name": sheet_name,
            "sheet_state": sheet.sheet_state,
            "dimensions": {
                "max_row": sheet.max_row,
                "max_column": sheet.max_column,
                "filled_cells_approx": filled,
            },
            "formulas": {
                "total": len(formulas),
                "by_column": dict(sorted(formula_columns.items())),
                "samples": formulas[:40],
            },
            "merges": {
                "count": len(sheet.merged_cells.ranges),
                "ranges": [str(item) for item in list(sheet.merged_cells.ranges)[:80]],
            },
            "blocks": {
                "titles_or_section_markers": block_titles[:50],
                "totals_or_subtotals": totals[:50],
                "family_717_block": block_717,
            },
            "accounts": {
                "likely_account_column_index": likely_account_col,
                "likely_account_column": _column_name(likely_account_col) if likely_account_col else None,
                "total_account_candidates": len(account_candidates),
                "family_counts": dict(Counter(item["family"] for item in account_candidates).most_common(20)),
                "family_717_count": len([item for item in account_candidates if item["family"] == "717"]),
                "family_717_samples": [item for item in account_candidates if item["family"] == "717"][:40],
            },
            "columns": {
                "account_column": _column_name(likely_account_col) if likely_account_col else None,
                "formula_copy_columns": formula_copy_columns,
                "description_candidates": _description_columns(account_candidates),
            },
            "dependencies": {
                "external_refs": dict(sorted(external_refs.items())),
                "sheets_reading_iss": sheets_reading_iss,
            },
            "risk": {
                "structural_risk": "medio" if rows_717 and formula_copy_columns else "alto",
                "reason": (
                    "Bloco 717 e colunas com formulas detectados; insercao pode ser controlada em memoria."
                    if rows_717 and formula_copy_columns
                    else "Nao foi possivel inferir com seguranca bloco 717 e/ou formulas copiaveis."
                ),
            },
            "recommended_minimal_rule": {
                "enabled": bool(rows_717 and likely_account_col),
                "rule": "Inserir contas 717 dentro do bloco 717, em ordem numerica, copiando formulas/estilos da linha acima, sem escrever na planilha oficial.",
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
            },
        }
    finally:
        workbook.close()
        values_workbook.close()


def run_insertion_checkpoint(base_file: str | Path, account: str, description: str) -> dict[str, Any]:
    result = ISSEngine("ISS").simulate(
        base_file=base_file,
        balancete_file=base_file,
        treatments=[{
            "account": account,
            "description": description,
            "destination": "ISS",
            "group": "717",
            "balance": 0,
        }],
        session={"month": 4, "year": 2026, "_include_rows": True},
    )
    updated = result.get("updated_totals", {})
    return {
        "status": result.get("status"),
        "engine": "engines.iss_engine",
        "test_account": account,
        "test_description": description,
        "inserted_accounts": result.get("inserted_accounts", []),
        "block_found": updated.get("block_found"),
        "insert_row": updated.get("insert_row"),
        "formula_copied": updated.get("formula_copied"),
        "style_copied": updated.get("style_copied"),
        "structure_preserved": updated.get("structure_preserved"),
        "merges_preserved": updated.get("merges_preserved"),
        "official_workbook_written": updated.get("official_workbook_written"),
        "formulas_replaced_by_values": result.get("formulas_replaced_by_values"),
        "write_validated_released": result.get("write_validated_released"),
        "pending_rules": result.get("pending_rules", []),
    }


def write_reports(payload: dict[str, Any], exports_dir: str | Path) -> dict[str, str]:
    exports = Path(exports_dir)
    exports.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports / f"iss_engine_checkpoint_{timestamp}.json"
    md_path = exports / f"ISS_ENGINE_CHECKPOINT_{timestamp}.md"
    diagnosis_json_path = exports / f"iss_diagnostic_{timestamp}.json"
    diagnosis_md_path = exports / f"ISS_DIAGNOSTIC_{timestamp}.md"
    insertion_json_path = exports / f"iss_insertion_test_{timestamp}.json"
    insertion_md_path = exports / f"ISS_INSERTION_TEST_{timestamp}.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(markdown(payload), encoding="utf-8")
    diagnosis_json_path.write_text(json.dumps(payload["diagnosis"], ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    diagnosis_md_path.write_text(markdown_diagnosis(payload["diagnosis"]), encoding="utf-8")
    insertion_json_path.write_text(json.dumps(payload["insertion_test"], ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    insertion_md_path.write_text(markdown_insertion(payload["insertion_test"]), encoding="utf-8")
    return {
        "json": str(json_path),
        "markdown": str(md_path),
        "diagnosis_json": str(diagnosis_json_path),
        "diagnosis_markdown": str(diagnosis_md_path),
        "insertion_json": str(insertion_json_path),
        "insertion_markdown": str(insertion_md_path),
    }


def markdown(payload: dict[str, Any]) -> str:
    diagnosis = payload["diagnosis"]
    insertion = payload.get("insertion_test", {})
    lines = [
        "# ISS Engine Checkpoint",
        "",
        f"- status diagnostico: `{diagnosis.get('status')}`",
        f"- sheet: `{diagnosis.get('sheet_name')}`",
        f"- estado: `{diagnosis.get('sheet_state')}`",
        f"- dimensoes: `{diagnosis.get('dimensions', {}).get('max_row')} x {diagnosis.get('dimensions', {}).get('max_column')}`",
        f"- formulas: `{diagnosis.get('formulas', {}).get('total')}`",
        f"- merges: `{diagnosis.get('merges', {}).get('count')}`",
        f"- coluna provavel de conta: `{diagnosis.get('accounts', {}).get('likely_account_column')}`",
        f"- contas 717 detectadas: `{diagnosis.get('accounts', {}).get('family_717_count')}`",
        f"- risco estrutural: `{diagnosis.get('risk', {}).get('structural_risk')}`",
        "",
        "## Dependencias",
        "",
    ]
    for sheet, count in diagnosis.get("dependencies", {}).get("external_refs", {}).items():
        lines.append(f"- `{sheet}`: `{count}` referencias")
    lines.extend([
        "",
        "## Teste De Insercao",
        "",
        f"- status: `{insertion.get('status')}`",
        f"- bloco encontrado: `{insertion.get('block_found')}`",
        f"- linha de insercao: `{insertion.get('insert_row')}`",
        f"- formula copiada: `{insertion.get('formula_copied')}`",
        f"- estilo copiado: `{insertion.get('style_copied')}`",
        f"- estrutura preservada: `{insertion.get('structure_preserved')}`",
        f"- formulas substituidas por valor: `{insertion.get('formulas_replaced_by_values')}`",
        f"- write_validated_released: `{str(insertion.get('write_validated_released')).lower()}`",
        "",
        "## Regra Minima",
        "",
        diagnosis.get("recommended_minimal_rule", {}).get("rule", ""),
    ])
    return "\n".join(lines) + "\n"


def markdown_diagnosis(diagnosis: dict[str, Any]) -> str:
    lines = [
        "# ISS Diagnostic",
        "",
        f"- status: `{diagnosis.get('status')}`",
        f"- sheet: `{diagnosis.get('sheet_name')}`",
        f"- estado: `{diagnosis.get('sheet_state')}`",
        f"- dimensoes: `{diagnosis.get('dimensions', {}).get('max_row')} x {diagnosis.get('dimensions', {}).get('max_column')}`",
        f"- formulas: `{diagnosis.get('formulas', {}).get('total')}`",
        f"- merges: `{diagnosis.get('merges', {}).get('count')}`",
        f"- coluna de conta: `{diagnosis.get('accounts', {}).get('likely_account_column')}`",
        f"- contas 717: `{diagnosis.get('accounts', {}).get('family_717_count')}`",
        f"- bloco 717: `{diagnosis.get('blocks', {}).get('family_717_block')}`",
        f"- risco: `{diagnosis.get('risk', {}).get('structural_risk')}`",
        "",
        "## Regra Recomendada",
        "",
        diagnosis.get("recommended_minimal_rule", {}).get("rule", ""),
    ]
    return "\n".join(lines) + "\n"


def markdown_insertion(insertion: dict[str, Any]) -> str:
    lines = [
        "# ISS Insertion Test",
        "",
        f"- status: `{insertion.get('status')}`",
        f"- conta teste: `{insertion.get('test_account')}`",
        f"- bloco encontrado: `{insertion.get('block_found')}`",
        f"- linha de insercao: `{insertion.get('insert_row')}`",
        f"- formula copiada: `{insertion.get('formula_copied')}`",
        f"- estilo copiado: `{insertion.get('style_copied')}`",
        f"- estrutura preservada: `{insertion.get('structure_preserved')}`",
        f"- merges preservados: `{insertion.get('merges_preserved')}`",
        f"- formulas substituidas por valor: `{insertion.get('formulas_replaced_by_values')}`",
        f"- write_validated_released: `{str(insertion.get('write_validated_released')).lower()}`",
    ]
    return "\n".join(lines) + "\n"


def _row_description(sheet, row_number: int, account_column: int) -> str:
    for column in range(max(1, account_column - 3), min(sheet.max_column, account_column + 6) + 1):
        if column == account_column:
            continue
        value = sheet.cell(row_number, column).value
        if isinstance(value, str) and value.strip() and not WorkbookLoader._normalize_account(value):
            return value.strip()
    return ""


def _infer_block(rows_717: list[int], totals: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows_717:
        return {"found": False}
    start = min(rows_717)
    end = max(rows_717)
    next_total = next((item for item in totals if item["row"] > end), None)
    return {
        "found": True,
        "start_row": start,
        "end_row": end,
        "next_total_row": next_total.get("row") if next_total else None,
        "next_total_text": next_total.get("text") if next_total else None,
    }


def _continuous_family_block(account_candidates: list[dict[str, Any]], family: str) -> list[int]:
    candidates = sorted(account_candidates, key=lambda item: item["row"])
    rows: list[int] = []
    started = False
    for item in candidates:
        if item["family"] == family:
            rows.append(item["row"])
            started = True
            continue
        if started:
            break
    return rows


def _find_sheets_reading_iss(base_file: Path) -> list[dict[str, Any]]:
    readers: list[dict[str, Any]] = []
    ns = {
        "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    with ZipFile(base_file) as archive:
        workbook_xml = ET.fromstring(archive.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rel_targets = {
            item.attrib["Id"]: item.attrib["Target"]
            for item in rels_xml.findall("rel:Relationship", ns)
        }
        sheet_paths: list[tuple[str, str]] = []
        for item in workbook_xml.findall("main:sheets/main:sheet", ns):
            name = item.attrib.get("name", "")
            rid = item.attrib.get(f"{{{ns['r']}}}id", "")
            target = rel_targets.get(rid, "")
            if target:
                sheet_paths.append((name, "xl/" + target.lstrip("/")))
        for sheet_name, path in sheet_paths:
            if sheet_name == "ISS" or path not in archive.namelist():
                continue
            xml_text = archive.read(path).decode("utf-8", errors="ignore")
            if "ISS!" not in xml_text and "'ISS'!" not in xml_text:
                continue
            count = len(re.findall(r"'?ISS'?!", xml_text))
            samples = re.findall(r"<f[^>]*>(.*?)</f>", xml_text)
            iss_samples = [sample for sample in samples if re.search(r"'?ISS'?!", sample)][:5]
            readers.append({"sheet": sheet_name, "formula_count": count, "samples": iss_samples})
    return readers


def _description_columns(account_candidates: list[dict[str, Any]]) -> list[str]:
    return sorted({item["description"] for item in account_candidates if item.get("description")})[:20]


def _column_name(index: int | None) -> str | None:
    if not index:
        return None
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnostico e checkpoint seguro da ISS.")
    parser.add_argument("--base", required=True)
    parser.add_argument("--account", default="7179990000000000001000000")
    parser.add_argument("--description", default="CONTA TESTE ISS 717 CONTROLADA")
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    args = parser.parse_args()
    diagnosis = diagnose_iss(args.base)
    insertion = run_insertion_checkpoint(args.base, args.account, args.description)
    payload = {
        "status": "ISS_INSERTION_ENGINE_VALIDATED" if insertion.get("status") == "ISS_INSERTION_ENGINE_VALIDATED" else "ISS_ENGINE_DIAGNOSED",
        "diagnosis": diagnosis,
        "insertion_test": insertion,
        "safety": {
            "excel_desktop_opened": False,
            "deep_scan_global": False,
            "official_workbook_written": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "visible_a_a_sheet_touched": False,
        },
    }
    payload["report_files"] = write_reports(payload, args.exports_dir)
    print(payload["status"])
    print(f"JSON: {payload['report_files']['json']}")
    print(f"Markdown: {payload['report_files']['markdown']}")


if __name__ == "__main__":
    main()
