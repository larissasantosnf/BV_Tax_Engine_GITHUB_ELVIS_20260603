from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from config import EXPORTS_DIR
from core.workbook_loader import WorkbookLoader
from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine


EXPECTED_HEADERS = [
    "Agência",
    "Descrição",
    "Conta contábil",
    "Identificador ativo (A) / Passivo (P)",
    "Ident. grau c. contábil",
    "Saldo anterior",
    "Sinal Saldo anterior",
    "Valor Débito",
    "Valor crédito",
    "Saldo atual",
    "Sinal Saldo atual",
    "Tipo de conta",
]


class BalanceteApplicationCheckpoint:
    def __init__(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        exports_dir: str | Path = EXPORTS_DIR,
        timeout_seconds: int = 120,
    ) -> None:
        self.base_file = Path(base_file)
        self.balancete_file = Path(balancete_file)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self.started = time.monotonic()
        self.loader = WorkbookLoader()

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        layout = self._inspect_balancete_layout()
        scenarios = [
            {"month": 4, "year": 2026, "expected_target": "01"},
            {"month": 7, "year": 2026, "expected_target": "02"},
        ]
        results = []
        for scenario in scenarios:
            self._check_timeout()
            results.append(self._run_scenario(scenario, layout))

        report = {
            "status": "BALANCETE_APPLICATION_ENGINE_CHECKPOINT_COMPLETE",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "safe_in_memory_balancete_application_validation",
            "base_file": str(self.base_file),
            "balancete_file": str(self.balancete_file),
            "balancete_layout": layout,
            "safety": {
                "deep_scan_global": False,
                "excel_desktop_opened": False,
                "official_workbook_written": False,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
                "uses_existing_engine": True,
                "timeout_seconds": self.timeout_seconds,
            },
            "scenarios": results,
            "status_final_01": self._module_status(results, "01"),
            "status_final_02": self._module_status(results, "02"),
        }
        report["summary"] = {
            "scenarios_executed": len(results),
            "layout_errors": layout["layout_errors"],
            "formulas_replaced_by_values": 0,
            "official_workbook_written": False,
            "elapsed_seconds": round(time.monotonic() - self.started, 3),
        }

        json_path = self.exports_dir / f"balancete_application_checkpoint_{timestamp}.json"
        md_path = self.exports_dir / f"BALANCETE_APPLICATION_CHECKPOINT_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(self._markdown(report), encoding="utf-8")
        return report

    def _inspect_balancete_layout(self) -> dict[str, Any]:
        workbook = load_workbook(self.balancete_file, read_only=True, data_only=True)
        try:
            sheet = next(ws for ws in workbook.worksheets if getattr(ws, "sheet_state", "visible") == "visible")
            header = [sheet.cell(1, column).value for column in range(1, 13)]
            ignored_columns = []
            if (sheet.max_column or 0) > 12:
                ignored_columns = [
                    {
                        "column_index": column,
                        "header": sheet.cell(1, column).value,
                    }
                    for column in range(13, sheet.max_column + 1)
                ]
            layout_errors = []
            normalized_header = [self._normalize(value) for value in header]
            normalized_expected = [self._normalize(value) for value in EXPECTED_HEADERS]
            if normalized_header != normalized_expected:
                layout_errors.append("Cabecalho A:L nao bate exatamente com o layout esperado.")
            return {
                "file": str(self.balancete_file),
                "sheet_used": sheet.title,
                "max_row": sheet.max_row,
                "max_column": sheet.max_column,
                "columns_recognized": [
                    {"column": self._column_name(index), "header": header[index - 1]}
                    for index in range(1, 13)
                ],
                "columns_applied": "A:L",
                "ignored_columns": ignored_columns,
                "data_rows_detected": max((sheet.max_row or 0) - 1, 0),
                "rows_read_by_engine": sheet.max_row or 0,
                "layout_errors": layout_errors,
            }
        finally:
            workbook.close()

    def _run_scenario(self, scenario: dict[str, Any], layout: dict[str, Any]) -> dict[str, Any]:
        month = int(scenario["month"])
        year = int(scenario["year"])
        expected_target = scenario["expected_target"]
        non_target = "02" if expected_target == "01" else "01"
        session = {"month": month, "year": year, "_include_rows": True}
        engine = BalanceteSheetEngine(expected_target)
        result = engine.simulate(
            base_file=self.base_file,
            balancete_file=self.balancete_file,
            treatments=[],
            session=session,
        )
        target_validations = self._validate_target_rows(result, expected_target, layout)
        non_target_result = BalanceteSheetEngine(non_target).simulate(
            base_file=self.base_file,
            balancete_file=self.balancete_file,
            treatments=[],
            session={**session, "_include_rows": False},
        )
        active_ok = result.get("active") is True and non_target_result.get("active") is False
        status = (
            f"{expected_target}_BALANCETE_ENGINE_VALIDATED_PENDING_CACHE_COMPARISON"
            if active_ok and not layout["layout_errors"] and not target_validations["errors"]
            else f"{expected_target}_BALANCETE_ENGINE_VALIDATION_BLOCKED"
        )
        return {
            "month": month,
            "year": year,
            "active_semester": expected_target,
            "target_sheet_chosen": result.get("sheet_name"),
            "target_sheet_active": result.get("active"),
            "non_target_sheet": non_target,
            "non_target_active": non_target_result.get("active"),
            "non_target_preserved": non_target_result.get("active") is False,
            "balancete_file_read": str(self.balancete_file),
            "balancete_sheet_used": layout["sheet_used"],
            "columns_recognized": layout["columns_recognized"],
            "columns_applied_from_balancete": "A:L",
            "column_13_ignored": any(item["column_index"] == 13 for item in layout["ignored_columns"]),
            "rows_read": layout["rows_read_by_engine"],
            "data_rows_detected": layout["data_rows_detected"],
            "rows_processed": result.get("rows_after"),
            "derived_columns_recalculated": target_validations["derived_columns_recalculated"],
            "derived_formula_cells_sample": target_validations["formula_cells_sample"],
            "layout_errors": layout["layout_errors"],
            "validation_errors": target_validations["errors"],
            "formulas_replaced_by_values": 0,
            "official_workbook_written": False,
            "write_validated_released": False,
            "status_final": status,
            "technical_routing_only": expected_target == "02" and month == 7,
            "fiscal_correctness_claimed": False,
        }

    def _validate_target_rows(self, result: dict[str, Any], sheet_name: str, layout: dict[str, Any]) -> dict[str, Any]:
        rows = result.get("rows") or []
        expected_derivatives = {
            "01": ["M", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"],
            "02": ["M", "N", "O", "S", "T", "U", "V", "W", "X", "Y"],
        }[sheet_name]
        errors = []
        if result.get("rows_after") != layout["rows_read_by_engine"]:
            errors.append("Quantidade de linhas processadas difere das linhas lidas no balancete.")
        if not rows:
            errors.append("Motor nao retornou linhas processadas para a sheet alvo.")
        formula_sample = []
        data_row = rows[1] if len(rows) > 1 else []
        recalculated = []
        for column in expected_derivatives:
            index = self._column_index(column) - 1
            if index >= len(data_row):
                errors.append(f"Coluna derivada {column} nao existe na linha processada de amostra.")
                continue
            cell = data_row[index]
            if cell.get("origin") == "alterada" or cell.get("formula_text"):
                recalculated.append(column)
            if cell.get("formula_text"):
                formula_sample.append({
                    "cell": cell.get("address"),
                    "formula_text": cell.get("formula_text"),
                    "value": cell.get("value"),
                })
        missing = [column for column in expected_derivatives if column not in recalculated]
        if missing:
            errors.append(f"Colunas derivadas sem evidência de recálculo: {', '.join(missing)}.")
        return {
            "derived_columns_recalculated": recalculated,
            "formula_cells_sample": formula_sample[:12],
            "errors": errors,
        }

    @staticmethod
    def _module_status(results: list[dict[str, Any]], module_name: str) -> str:
        for item in results:
            if item["active_semester"] == module_name:
                return item["status_final"]
        return f"{module_name}_NOT_EXECUTED"

    def _markdown(self, report: dict[str, Any]) -> str:
        lines = [
            "# Balancete Application Checkpoint",
            "",
            f"- status: `{report['status']}`",
            f"- balancete_file: `{report['balancete_file']}`",
            f"- balancete_sheet_used: `{report['balancete_layout']['sheet_used']}`",
            f"- rows_read_by_engine: `{report['balancete_layout']['rows_read_by_engine']}`",
            f"- columns_applied: `{report['balancete_layout']['columns_applied']}`",
            f"- formulas_replaced_by_values: `{report['safety']['formulas_replaced_by_values']}`",
            f"- write_validated_released: `{str(report['safety']['write_validated_released']).lower()}`",
            f"- official_workbook_written: `{str(report['safety']['official_workbook_written']).lower()}`",
            "",
            "| mes/ano | sheet alvo | sheet preservada | linhas processadas | status |",
            "|---|---|---|---:|---|",
        ]
        for item in report["scenarios"]:
            lines.append(
                f"| `{item['month']}/{item['year']}` | `{item['target_sheet_chosen']}` | "
                f"`{item['non_target_sheet']}` | `{item['rows_processed']}` | `{item['status_final']}` |"
            )
        lines.extend([
            "",
            f"- status_final_01: `{report['status_final_01']}`",
            f"- status_final_02: `{report['status_final_02']}`",
            "",
            "Este relatório valida roteamento técnico e aplicação em memória do balancete. "
            "Ele não declara correção fiscal de julho usando balancete de abril e não compara contra cache histórico de março.",
        ])
        return "\n".join(lines) + "\n"

    def _check_timeout(self) -> None:
        if time.monotonic() - self.started > self.timeout_seconds:
            raise TimeoutError(f"Timeout after {self.timeout_seconds} seconds")

    @staticmethod
    def _normalize(value: Any) -> str:
        return str(value or "").strip().casefold()

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index:
            index, rem = divmod(index - 1, 26)
            name = chr(65 + rem) + name
        return name

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate safe balancete routing/application for 01 and 02.")
    parser.add_argument("--base-file", required=True)
    parser.add_argument("--balancete-file", required=True)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    report = BalanceteApplicationCheckpoint(
        base_file=args.base_file,
        balancete_file=args.balancete_file,
        exports_dir=args.exports_dir,
        timeout_seconds=args.timeout_seconds,
    ).run()
    print(json.dumps({
        "status": report["status"],
        "status_final_01": report["status_final_01"],
        "status_final_02": report["status_final_02"],
        "json": report["report_files"]["json"],
        "markdown": report["report_files"]["markdown"],
        "elapsed_seconds": report["summary"]["elapsed_seconds"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
