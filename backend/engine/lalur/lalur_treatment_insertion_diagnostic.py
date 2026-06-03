from __future__ import annotations

import argparse
import json
import re
import time
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
import sys
from typing import Any
from xml.etree import ElementTree as ET

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.engine.lalur.lalur_expected_catalog import EXPECTED_MAJOR_BLOCKS


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
DEFAULT_EXPORTS = Path("backend/data/exports")
ACCOUNT_RE = re.compile(r"^\d{12,}$")


def normalize_account(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip().replace(" ", "")


def is_formula(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("=")


def formula_columns(row_values: list[Any]) -> list[str]:
    cols: list[str] = []
    for index, value in enumerate(row_values, start=1):
        if is_formula(value):
            cols.append(get_column_letter(index))
    return cols


def text_contains_total(value: Any) -> bool:
    if value is None:
        return False
    text = str(value).strip().upper()
    return "TOTAL" in text or "SUBTOTAL" in text


def merge_count_from_archive(workbook_path: Path, worksheet_path: str) -> tuple[int, list[str]]:
    with zipfile.ZipFile(workbook_path) as archive:
        with archive.open(worksheet_path) as sheet_file:
            root = ET.parse(sheet_file).getroot()
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    merge_cells = root.find("x:mergeCells", ns)
    if merge_cells is None:
        return 0, []
    refs = [node.attrib.get("ref", "") for node in merge_cells.findall("x:mergeCell", ns)]
    return len(refs), refs[:25]


def diagnose_lalur_insertion(base_file: Path, exports_dir: Path, timeout_seconds: int) -> dict[str, Any]:
    started = time.monotonic()
    workbook = load_workbook(base_file, keep_vba=True, read_only=True, data_only=False)
    try:
        if "LALUR" not in workbook.sheetnames:
            raise ValueError("Sheet LALUR nao encontrada.")
        ws = workbook["LALUR"]
        worksheet_path = getattr(ws, "_worksheet_path", "")
        merge_count, merge_samples = merge_count_from_archive(base_file, worksheet_path) if worksheet_path else (0, [])

        max_scan_col = 23  # A:W, bounded to the LALUR operational area used in prior validations.
        rows_cache: dict[int, list[Any]] = {}
        formula_total_bounded = 0
        account_rows = []
        prepared_formula_blank_key_rows = []
        total_rows = []
        title_rows = []

        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=max_scan_col, values_only=True):
            if time.monotonic() - started > timeout_seconds:
                raise TimeoutError("Timeout durante diagnostico leve da LALUR.")
            row_index = len(rows_cache) + 1
            values = list(row)
            rows_cache[row_index] = values
            formulas = formula_columns(values)
            formula_total_bounded += len(formulas)
            account = normalize_account(values[1] if len(values) > 1 else None)
            has_account = bool(ACCOUNT_RE.match(account))
            has_formula = bool(formulas)
            if has_account:
                account_rows.append(
                    {
                        "row": row_index,
                        "account": account,
                        "description": values[2] if len(values) > 2 else None,
                        "formula_columns": formulas,
                    }
                )
            elif has_formula and any(is_formula(values[index - 1]) for index in (5, 6, 7) if index <= len(values)):
                prepared_formula_blank_key_rows.append(
                    {
                        "row": row_index,
                        "description": values[2] if len(values) > 2 else None,
                        "formula_columns": formulas,
                        "sample_formulas": {get_column_letter(i): values[i - 1] for i in (5, 6, 7) if i <= len(values) and is_formula(values[i - 1])},
                    }
                )
            if any(text_contains_total(value) for value in values):
                total_rows.append(
                    {
                        "row": row_index,
                        "texts": [str(value) for value in values if text_contains_total(value)],
                        "formula_columns": formulas,
                    }
                )
            if not has_account and not has_formula:
                text_values = [str(value).strip() for value in values if isinstance(value, str) and str(value).strip()]
                if text_values:
                    title_rows.append({"row": row_index, "texts": text_values[:4]})

        blocks = []
        for block in EXPECTED_MAJOR_BLOCKS:
            block_accounts = [item for item in account_rows if block["start"] <= item["row"] <= block["end"]]
            block_blank_formula_rows = [
                item for item in prepared_formula_blank_key_rows
                if block["start"] <= item["row"] <= block["end"]
            ]
            block_totals = [item for item in total_rows if block["start"] <= item["row"] <= block["end"]]
            formula_col_counter = Counter()
            prefixes = Counter()
            for item in block_accounts:
                formula_col_counter.update(item["formula_columns"])
                prefixes[item["account"][:3]] += 1
            blocks.append(
                {
                    "name": block["name"],
                    "start_row": block["start"],
                    "end_row": block["end"],
                    "account_rows": len(block_accounts),
                    "prepared_blank_formula_rows": len(block_blank_formula_rows),
                    "subtotal_or_total_rows": block_totals[:20],
                    "dominant_account_prefixes": dict(prefixes.most_common(10)),
                    "formula_columns_observed": dict(formula_col_counter.most_common()),
                    "sample_account_rows": block_accounts[:8],
                    "sample_prepared_blank_formula_rows": block_blank_formula_rows[:8],
                }
            )

        report = {
            "status": "LALUR_TREATMENT_INSERTION_DIAGNOSED",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "source_workbook": str(base_file),
            "sheet": {
                "name": "LALUR",
                "sheet_state": ws.sheet_state,
                "max_row": ws.max_row,
                "max_column_raw": ws.max_column,
                "bounded_scan_columns": "A:W",
                "merge_count": merge_count,
                "merge_samples": merge_samples,
            },
            "insertion_surface": {
                "account_column": "B",
                "description_column": "C",
                "primary_value_formula_columns": ["E", "F", "G"],
                "observed_account_rows": len(account_rows),
                "bounded_formula_count": formula_total_bounded,
                "prepared_blank_formula_rows": len(prepared_formula_blank_key_rows),
                "subtotal_or_total_rows": len(total_rows),
                "major_blocks": blocks,
            },
            "diagnostic_findings": [
                "A LALUR usa coluna B como chave/conta e coluna C como descricao nas linhas de conta observadas.",
                "As colunas E, F e G concentram formulas operacionais de semestre/acumulado nas linhas de conta.",
                "Existem linhas preparadas sem chave/conta, mas com formulas em E/F/G; isso indica placeholders e aumenta o risco de inserir sem regra de bloco.",
                "Os blocos possuem subtotais/totais com formulas de soma/arredondamento que podem ser deslocadas por insercao de linhas.",
                "Nao ha regra de negocio registrada que mapeie automaticamente uma conta nova para um bloco especifico da LALUR.",
            ],
            "automatic_insertion_rule_clear": False,
            "safe_to_integrate_treatment_flow": False,
            "recommended_status": "LALUR_TREATMENT_INSERTION_PENDING",
            "safe_pending_account_types": [
                "Conta com destino LALUR sem bloco/grupo informado pela usuaria/Dani.",
                "Conta cujo prefixo aparece em mais de um bloco ou nao aparece nos blocos amostrados.",
                "Conta que exigiria alterar subtotais/totais ou deslocar formulas sem template confirmado.",
                "Conta nova que deveria entrar em linha preparada/futura, mas sem criterio explicito de selecao da linha.",
            ],
            "first_safe_rule_for_future": {
                "required_inputs": [
                    "grupo_bloco_lalur explicito",
                    "linha_template dentro do mesmo bloco",
                    "politica de insercao: usar linha preparada vazia ou inserir nova linha",
                    "confirmacao de quais formulas devem ser copiadas",
                    "confirmacao de impacto em subtotais/totais",
                ],
                "allowed_operation": "Somente depois desses insumos, inserir em memoria copiando formula/estilo da linha template e comparando impacto.",
            },
            "safety": {
                "official_workbook_written": False,
                "excel_desktop_opened": False,
                "deep_scan_global": False,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
                "export_generated": False,
            },
            "execution_time_seconds": round(time.monotonic() - started, 3),
        }
    finally:
        workbook.close()

    exports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_dir / f"lalur_treatment_insertion_diagnostic_{timestamp}.json"
    md_path = exports_dir / f"LALUR_TREATMENT_INSERTION_DIAGNOSTIC_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return report


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# LALUR Treatment Insertion Diagnostic",
        "",
        f"- status: `{report['status']}`",
        f"- workbook: `{report['source_workbook']}`",
        f"- sheet state: `{report['sheet']['sheet_state']}`",
        f"- max_row: `{report['sheet']['max_row']}`",
        f"- max_column_raw: `{report['sheet']['max_column_raw']}`",
        f"- bounded scan: `{report['sheet']['bounded_scan_columns']}`",
        f"- merges: `{report['sheet']['merge_count']}`",
        f"- account column: `{report['insertion_surface']['account_column']}`",
        f"- description column: `{report['insertion_surface']['description_column']}`",
        f"- value/formula columns: `{', '.join(report['insertion_surface']['primary_value_formula_columns'])}`",
        f"- observed account rows: `{report['insertion_surface']['observed_account_rows']}`",
        f"- prepared blank formula rows: `{report['insertion_surface']['prepared_blank_formula_rows']}`",
        f"- automatic insertion rule clear: `{str(report['automatic_insertion_rule_clear']).lower()}`",
        f"- recommended status: `{report['recommended_status']}`",
        "",
        "## Major Blocks",
        "",
        "| block | rows | account rows | blank formula rows | dominant prefixes | formula columns |",
        "|---|---:|---:|---:|---|---|",
    ]
    for block in report["insertion_surface"]["major_blocks"]:
        lines.append(
            f"| {block['name']} | {block['start_row']}:{block['end_row']} | "
            f"{block['account_rows']} | {block['prepared_blank_formula_rows']} | "
            f"`{block['dominant_account_prefixes']}` | `{block['formula_columns_observed']}` |"
        )
    lines.extend(
        [
            "",
            "## Findings",
            "",
        ]
    )
    for finding in report["diagnostic_findings"]:
        lines.append(f"- {finding}")
    lines.extend(
        [
            "",
            "## Recommendation",
            "",
            "Nao integrar insercao automatica em LALUR nesta rodada. A LALUR segue completa como modulo de calculo compare_only, mas destino LALUR deve permanecer como pendencia segura ate existir regra explicita de bloco/grupo e template de linha.",
            "",
            "## Safety",
            "",
            f"- official_workbook_written: `{str(report['safety']['official_workbook_written']).lower()}`",
            f"- write_validated_released: `{str(report['safety']['write_validated_released']).lower()}`",
            f"- formulas_replaced_by_values: `{report['safety']['formulas_replaced_by_values']}`",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnostico leve da LALUR como destino de tratamento.")
    parser.add_argument("--base", default=str(DEFAULT_BASE))
    parser.add_argument("--exports-dir", default=str(DEFAULT_EXPORTS))
    parser.add_argument("--timeout-seconds", type=int, default=90)
    args = parser.parse_args()
    report = diagnose_lalur_insertion(Path(args.base), Path(args.exports_dir), args.timeout_seconds)
    print(json.dumps({"status": report["status"], "report_files": report["report_files"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
