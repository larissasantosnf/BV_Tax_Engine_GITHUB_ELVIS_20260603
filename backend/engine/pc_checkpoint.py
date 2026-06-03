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
from engines.pc_engine import Engine as PCEngine


EXTERNAL_SHEETS = ("01", "02", "AA", "LALUR", "LAIR", "ISS", "CT", "OFD", "IRPJ", "CSLL", "Check PDD")


def diagnose_pc(base_file: str | Path) -> dict[str, Any]:
    base_path = Path(base_file)
    workbook = load_workbook(base_path, data_only=False, read_only=False, keep_vba=False)
    try:
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "P&C")
        if not sheet_name:
            return {"status": "PC_ENGINE_DIAGNOSED", "exists": False}
        sheet = workbook[sheet_name]
        formulas: list[dict[str, Any]] = []
        formula_columns: Counter[str] = Counter()
        external_refs: Counter[str] = Counter()
        filled = 0
        account_candidates: list[dict[str, Any]] = []
        markers: list[dict[str, Any]] = []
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
                account = WorkbookLoader._normalize_account(value)
                if account:
                    account_candidates.append({
                        "cell": cell.coordinate,
                        "row": cell.row,
                        "column": cell.column,
                        "account": account,
                        "family": account[:1],
                        "prefix3": account[:3],
                        "description": _row_description(sheet, cell.row, cell.column),
                    })
            row_text = " ".join(non_empty_values).strip()
            if row_text:
                lower = row_text.lower()
                if any(token in lower for token in ("receita", "exclus", "dedu", "base", "pis", "cofins", "adicao", "adição", "serviço", "servico")):
                    markers.append({"row": row[0].row, "text": row_text[:240]})
                if any(token in lower for token in ("total", "base de cálculo", "base de calculo")):
                    totals.append({"row": row[0].row, "text": row_text[:240]})

        account_columns = Counter(item["column"] for item in account_candidates)
        likely_account_col = account_columns.most_common(1)[0][0] if account_columns else None
        revenue_rows = [item["row"] for item in account_candidates if item["account"].startswith("7")]
        revenue_block = _infer_revenue_group_7_block(account_candidates, markers)
        sheets_reading_pc = _find_sheets_reading_pc(base_path, sheet_name)
        safe_rule_enabled = bool(revenue_block.get("found") and likely_account_col)

        return {
            "status": "PC_ENGINE_DIAGNOSED",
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
                "samples": formulas[:50],
            },
            "merges": {
                "count": len(sheet.merged_cells.ranges),
                "ranges": [str(item) for item in list(sheet.merged_cells.ranges)[:100]],
            },
            "blocks": {
                "markers": markers[:80],
                "totals_or_base_rows": totals[:80],
                "revenue_group_7_block": revenue_block,
            },
            "accounts": {
                "likely_account_column_index": likely_account_col,
                "likely_account_column": _column_name(likely_account_col),
                "total_account_candidates": len(account_candidates),
                "family_counts": dict(Counter(item["prefix3"] for item in account_candidates).most_common(30)),
                "group_7_count": len(revenue_rows),
                "group_7_samples": [item for item in account_candidates if item["account"].startswith("7")][:50],
            },
            "columns": {
                "account_column": _column_name(likely_account_col),
                "formula_copy_columns": sorted(formula_columns),
                "description_candidates": sorted({item["description"] for item in account_candidates if item.get("description")})[:30],
            },
            "dependencies": {
                "external_refs": dict(sorted(external_refs.items())),
                "sheets_reading_pc": sheets_reading_pc,
            },
            "risk": {
                "structural_risk": "medio" if safe_rule_enabled else "alto",
                "reason": (
                    "Ha bloco de receitas/grupo 7 inferido e coluna de conta identificada; insercao simples pode ser feita apenas com grupo explicito."
                    if safe_rule_enabled
                    else "Nao foi possivel inferir bloco de receitas/grupo 7 com seguranca suficiente."
                ),
            },
            "recommended_minimal_rule": {
                "enabled": safe_rule_enabled,
                "rule": "Aceitar apenas tratamentos P&C com grupo explicito 'receitas_grupo_7'; inserir em ordem dentro do bloco de receitas/grupo 7, copiando formula/estilo da linha acima.",
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
            },
        }
    finally:
        workbook.close()


def run_insertion_checkpoint(base_file: str | Path, account: str, description: str) -> dict[str, Any]:
    result = PCEngine("P&C").simulate(
        base_file=base_file,
        balancete_file=base_file,
        treatments=[{
            "account": account,
            "description": description,
            "destination": "P&C",
            "group": "receitas_grupo_7",
            "balance": 0,
        }],
        session={"month": 4, "year": 2026, "_include_rows": True},
    )
    updated = result.get("updated_totals", {})
    return {
        "status": result.get("status"),
        "engine": "engines.pc_engine",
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
    paths = {
        "json": exports / f"pc_engine_checkpoint_{timestamp}.json",
        "markdown": exports / f"PC_ENGINE_CHECKPOINT_{timestamp}.md",
        "diagnosis_json": exports / f"pc_diagnostic_{timestamp}.json",
        "diagnosis_markdown": exports / f"PC_DIAGNOSTIC_{timestamp}.md",
        "insertion_json": exports / f"pc_insertion_test_{timestamp}.json",
        "insertion_markdown": exports / f"PC_INSERTION_TEST_{timestamp}.md",
    }
    paths["json"].write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    paths["markdown"].write_text(markdown(payload), encoding="utf-8")
    paths["diagnosis_json"].write_text(json.dumps(payload["diagnosis"], ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    paths["diagnosis_markdown"].write_text(markdown_diagnosis(payload["diagnosis"]), encoding="utf-8")
    paths["insertion_json"].write_text(json.dumps(payload["insertion_test"], ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    paths["insertion_markdown"].write_text(markdown_insertion(payload["insertion_test"]), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def markdown(payload: dict[str, Any]) -> str:
    diagnosis = payload["diagnosis"]
    insertion = payload["insertion_test"]
    lines = [
        "# PC Engine Checkpoint",
        "",
        f"- status diagnostico: `{diagnosis.get('status')}`",
        f"- sheet: `{diagnosis.get('sheet_name')}`",
        f"- estado: `{diagnosis.get('sheet_state')}`",
        f"- dimensoes: `{diagnosis.get('dimensions', {}).get('max_row')} x {diagnosis.get('dimensions', {}).get('max_column')}`",
        f"- formulas: `{diagnosis.get('formulas', {}).get('total')}`",
        f"- merges: `{diagnosis.get('merges', {}).get('count')}`",
        f"- coluna provavel de conta: `{diagnosis.get('accounts', {}).get('likely_account_column')}`",
        f"- contas grupo 7: `{diagnosis.get('accounts', {}).get('group_7_count')}`",
        f"- risco estrutural: `{diagnosis.get('risk', {}).get('structural_risk')}`",
        "",
        "## Teste De Insercao",
        "",
        f"- status: `{insertion.get('status')}`",
        f"- bloco encontrado: `{insertion.get('block_found')}`",
        f"- linha de insercao: `{insertion.get('insert_row')}`",
        f"- formula copiada: `{insertion.get('formula_copied')}`",
        f"- estilo copiado: `{insertion.get('style_copied')}`",
        f"- formulas substituidas por valor: `{insertion.get('formulas_replaced_by_values')}`",
        f"- write_validated_released: `{str(insertion.get('write_validated_released')).lower()}`",
        "",
        "## Regra Minima",
        "",
        diagnosis.get("recommended_minimal_rule", {}).get("rule", ""),
    ]
    return "\n".join(lines) + "\n"


def markdown_diagnosis(diagnosis: dict[str, Any]) -> str:
    lines = [
        "# PC Diagnostic",
        "",
        f"- status: `{diagnosis.get('status')}`",
        f"- sheet: `{diagnosis.get('sheet_name')}`",
        f"- estado: `{diagnosis.get('sheet_state')}`",
        f"- dimensoes: `{diagnosis.get('dimensions', {}).get('max_row')} x {diagnosis.get('dimensions', {}).get('max_column')}`",
        f"- formulas: `{diagnosis.get('formulas', {}).get('total')}`",
        f"- merges: `{diagnosis.get('merges', {}).get('count')}`",
        f"- bloco receitas/grupo 7: `{diagnosis.get('blocks', {}).get('revenue_group_7_block')}`",
        f"- risco: `{diagnosis.get('risk', {}).get('structural_risk')}`",
    ]
    return "\n".join(lines) + "\n"


def markdown_insertion(insertion: dict[str, Any]) -> str:
    lines = [
        "# PC Insertion Test",
        "",
        f"- status: `{insertion.get('status')}`",
        f"- conta teste: `{insertion.get('test_account')}`",
        f"- bloco encontrado: `{insertion.get('block_found')}`",
        f"- linha de insercao: `{insertion.get('insert_row')}`",
        f"- formula copiada: `{insertion.get('formula_copied')}`",
        f"- estilo copiado: `{insertion.get('style_copied')}`",
        f"- estrutura preservada: `{insertion.get('structure_preserved')}`",
        f"- formulas substituidas por valor: `{insertion.get('formulas_replaced_by_values')}`",
        f"- write_validated_released: `{str(insertion.get('write_validated_released')).lower()}`",
    ]
    return "\n".join(lines) + "\n"


def _row_description(sheet, row_number: int, account_column: int) -> str:
    for column in range(max(1, account_column - 3), min(sheet.max_column, account_column + 8) + 1):
        if column == account_column:
            continue
        value = sheet.cell(row_number, column).value
        if isinstance(value, str) and value.strip() and not WorkbookLoader._normalize_account(value):
            return value.strip()
    return ""


def _infer_revenue_group_7_block(account_candidates: list[dict[str, Any]], markers: list[dict[str, Any]]) -> dict[str, Any]:
    candidates = sorted(account_candidates, key=lambda item: item["row"])
    total_row = next((item["row"] for item in markers if "TOTAL DAS RECEITAS" in item["text"].upper()), None)
    rows = [
        item["row"]
        for item in candidates
        if item["account"].startswith("7") and (total_row is None or item["row"] < total_row)
    ]
    if not rows:
        return {"found": False}
    return {
        "found": True,
        "start_row": min(rows),
        "end_row": max(rows),
        "count": len(rows),
        "next_total_row": total_row,
    }


def _find_sheets_reading_pc(base_file: Path, pc_sheet_name: str) -> list[dict[str, Any]]:
    readers: list[dict[str, Any]] = []
    ns = {
        "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    with ZipFile(base_file) as archive:
        workbook_xml = ET.fromstring(archive.read("xl/workbook.xml"))
        rels_xml = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        rel_targets = {item.attrib["Id"]: item.attrib["Target"] for item in rels_xml.findall("rel:Relationship", ns)}
        sheet_paths: list[tuple[str, str]] = []
        for item in workbook_xml.findall("main:sheets/main:sheet", ns):
            name = item.attrib.get("name", "")
            rid = item.attrib.get(f"{{{ns['r']}}}id", "")
            target = rel_targets.get(rid, "")
            if target:
                sheet_paths.append((name, "xl/" + target.lstrip("/")))
        for sheet_name, path in sheet_paths:
            if sheet_name == pc_sheet_name or path not in archive.namelist():
                continue
            xml_text = archive.read(path).decode("utf-8", errors="ignore")
            if "P&amp;C" not in xml_text and "P&C" not in xml_text:
                continue
            count = len(re.findall(r"P(?:&amp;|&)C", xml_text))
            samples = re.findall(r"<f[^>]*>(.*?)</f>", xml_text)
            pc_samples = [sample for sample in samples if "P&amp;C" in sample or "P&C" in sample][:5]
            readers.append({"sheet": sheet_name, "formula_count": count, "samples": pc_samples})
    return readers


def _column_name(index: int | None) -> str | None:
    if not index:
        return None
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnostico e checkpoint seguro de P&C.")
    parser.add_argument("--base", required=True)
    parser.add_argument("--account", default="7119990000000000002000000")
    parser.add_argument("--description", default="CONTA TESTE PC RECEITA OPERACIONAL")
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    args = parser.parse_args()
    diagnosis = diagnose_pc(args.base)
    insertion = run_insertion_checkpoint(args.base, args.account, args.description)
    payload = {
        "status": "PC_INSERTION_ENGINE_VALIDATED" if insertion.get("status") == "PC_INSERTION_ENGINE_VALIDATED" else "PC_ENGINE_DIAGNOSED",
        "diagnosis": diagnosis,
        "insertion_test": insertion,
        "safety": {
            "excel_desktop_opened": False,
            "deep_scan_global": False,
            "official_workbook_written": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        },
    }
    payload["report_files"] = write_reports(payload, args.exports_dir)
    print(payload["status"])
    print(f"JSON: {payload['report_files']['json']}")
    print(f"Markdown: {payload['report_files']['markdown']}")


if __name__ == "__main__":
    main()
