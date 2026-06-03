from __future__ import annotations

from collections import Counter
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import time
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader


class LalurAaMissingKeyReport:
    """Diagnostica chaves ausentes da AA sem promover cálculo."""

    def __init__(
        self,
        base_file: str | Path,
        aa_map_file: str | Path,
        exports_dir: str | Path,
        timeout_seconds: int = 60,
    ) -> None:
        self.base_file = Path(base_file)
        self.aa_map_file = Path(aa_map_file)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self._started = 0.0

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.exports_dir / f"lalur_aa_missing_keys_report_{timestamp}.json"
        csv_path = self.exports_dir / f"lalur_aa_missing_keys_report_{timestamp}.csv"

        missing = self._load_missing_rows()
        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lalur_rows = self._read_lalur_context(workbook["LALUR"], missing)
            key_indexes = {
                "01": self._read_key_index(workbook, "01", 3),
                "02": self._read_key_index(workbook, "02", 3),
                "AA": self._read_key_index(workbook, "AA", 3),
            }
            records = [
                self._record(row, lalur_rows.get(row["cell"], {}), key_indexes)
                for row in missing
            ]
        finally:
            workbook.close()

        summary = self._summary(records)
        report = {
            "mode": "aa_missing_key_diagnostic_only",
            "source_file": str(self.base_file),
            "aa_map_file": str(self.aa_map_file),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "lalur_mode_preserved": "compare_only",
            "write_validated_released": False,
            "workbook_written": False,
            "formulas_replaced_by_values": 0,
            "calculation_promoted": False,
            "timeout_seconds": self.timeout_seconds,
            "timed_out": False,
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
            "records_file": str(csv_path),
            "summary": summary,
            "records": records[:500],
            "records_truncated": len(records) > 500,
        }

        self._write_csv(csv_path, records)
        report["report_file"] = str(json_path)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _load_missing_rows(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with self.aa_map_file.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                self._check_timeout("leitura do mapa AA")
                if self._truthy(row.get("key_exists_in_aa")):
                    continue
                rows.append({
                    "cell": str(row.get("cell") or "").strip().upper(),
                    "formula_original": row.get("formula_original"),
                    "lookup_source_cell": str(row.get("lookup_source_cell") or "").strip().upper(),
                    "lookup_key": str(row.get("lookup_key") or "").strip(),
                    "lookup_value": row.get("lookup_value"),
                    "excel_cached_value": row.get("excel_cached_value"),
                    "iferror_zero_wrapper": self._truthy(row.get("iferror_zero_wrapper")),
                    "iferror_masks_missing_key": self._truthy(row.get("iferror_masks_missing_key")),
                    "aa_range_used": row.get("aa_range_used"),
                    "aa_return_column": row.get("aa_return_column"),
                })
        return rows

    def _read_lalur_context(self, sheet: Any, missing: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        rows_needed = {self._row_number(row["cell"]) for row in missing if row.get("cell")}
        if not rows_needed:
            return {}
        min_row = max(1, min(rows_needed) - 20)
        max_row = max(rows_needed)
        context: dict[str, dict[str, Any]] = {}
        current_block = ""
        for row_number, row in enumerate(sheet.iter_rows(min_row=min_row, max_row=max_row, min_col=1, max_col=11, values_only=True), start=min_row):
            self._check_timeout("leitura leve do contexto LALUR")
            values = list(row or [])
            b_value = values[1] if len(values) > 1 else None
            c_value = values[2] if len(values) > 2 else None
            if self._is_block_label(b_value, c_value):
                current_block = str(b_value).strip()
            if row_number not in rows_needed:
                continue
            cell = f"E{row_number}"
            context[cell] = {
                "lalur_row": row_number,
                "lalur_key_cell_value": WorkbookLoader._clean_value(b_value),
                "lalur_description": self._description(values),
                "lalur_block": current_block,
                "lalur_row_values_e_to_k": [WorkbookLoader._clean_value(value) for value in values[4:11]],
            }
        return context

    def _read_key_index(self, workbook: Any, sheet_name: str, key_column: int) -> set[str]:
        matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, sheet_name)
        if not matched:
            return set()
        sheet = workbook[matched]
        keys: set[str] = set()
        for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=key_column, max_col=key_column, values_only=True):
            self._check_timeout(f"índice leve {sheet_name}")
            key = self._account_key(row[0] if row else None)
            if key:
                keys.add(key)
        return keys

    def _record(self, row: dict[str, Any], lalur: dict[str, Any], indexes: dict[str, set[str]]) -> dict[str, Any]:
        key = self._account_key(row.get("lookup_key") or row.get("lookup_value"))
        in_01 = bool(key and key in indexes["01"])
        in_02 = bool(key and key in indexes["02"])
        in_aa = bool(key and key in indexes["AA"])
        key_empty = not key
        excel_zero = self._is_zero(row.get("excel_cached_value")) and bool(row.get("iferror_zero_wrapper"))
        reason = self._probable_reason(key_empty, in_01, in_02, in_aa, lalur, excel_zero)
        expected_absence = reason in {"chave vazia na LALUR", "conta realmente sem movimento", "linha preparada/futura"}
        return {
            "cell": row["cell"],
            "formula_original": row["formula_original"],
            "lookup_key": key,
            "lookup_source_cell": row["lookup_source_cell"],
            "lookup_value": row.get("lookup_value"),
            "lalur_description": lalur.get("lalur_description"),
            "lalur_row": lalur.get("lalur_row"),
            "lalur_block": lalur.get("lalur_block"),
            "appears_in_01": in_01,
            "appears_in_02": in_02,
            "appears_in_aa": in_aa,
            "key_empty_in_lalur": key_empty,
            "excel_cached_value": WorkbookLoader._clean_value(row.get("excel_cached_value")),
            "excel_zero_by_iferror": excel_zero,
            "aa_range_used": row.get("aa_range_used"),
            "aa_return_column": row.get("aa_return_column"),
            "lalur_row_values_e_to_k": lalur.get("lalur_row_values_e_to_k"),
            "probable_reason": reason,
            "expected_absence_or_structural_issue": "ausência esperada" if expected_absence else "possível problema estrutural",
            "risk": "baixo" if expected_absence else "alto",
            "recommendation": self._recommendation(reason),
        }

    def _probable_reason(
        self,
        key_empty: bool,
        in_01: bool,
        in_02: bool,
        in_aa: bool,
        lalur: dict[str, Any],
        excel_zero: bool,
    ) -> str:
        description = str(lalur.get("lalur_description") or "").strip()
        values = lalur.get("lalur_row_values_e_to_k") or []
        has_nonzero_lalur_value = any(not self._is_zero(value) for value in values)
        if key_empty:
            return "linha preparada/futura" if not description else "chave vazia na LALUR"
        if in_aa:
            return "outro"
        if in_01 or in_02:
            return "conta existe em 01/02, mas não chegou na AA"
        if excel_zero and not has_nonzero_lalur_value:
            return "conta realmente sem movimento"
        if excel_zero:
            return "conta não encontrada no balancete/AA"
        return "possível problema de montagem da AA"

    @staticmethod
    def _recommendation(reason: str) -> str:
        recommendations = {
            "chave vazia na LALUR": "Manter pendente; validar se a linha é espaçador/subtotal preparado antes de aceitar zero.",
            "conta não encontrada no balancete/AA": "Manter pendente; confirmar se a conta deveria existir no balancete ou na montagem da AA.",
            "conta existe em 01/02, mas não chegou na AA": "Investigar montagem da AA antes de aceitar zero esperado.",
            "conta realmente sem movimento": "Candidata a zero esperado em etapa futura, depois de validação fiscal explícita.",
            "possível problema de montagem da AA": "Investigar a geração da AA antes de qualquer promoção.",
            "linha preparada/futura": "Manter pendente; provável linha estrutural preparada, mas precisa justificativa.",
            "outro": "Revisar manualmente o caso antes de qualquer promoção.",
        }
        return recommendations.get(reason, recommendations["outro"])

    @staticmethod
    def _summary(records: list[dict[str, Any]]) -> dict[str, Any]:
        by_reason = Counter(record["probable_reason"] for record in records)
        by_block = Counter(str(record.get("lalur_block") or "sem bloco identificado") for record in records)
        structural = [record for record in records if record["expected_absence_or_structural_issue"] == "possível problema estrutural"]
        expected = [record for record in records if record["expected_absence_or_structural_issue"] == "ausência esperada"]
        return {
            "total_missing_aa_keys": len(records),
            "distinct_lalur_cells": len({record["cell"] for record in records}),
            "key_empty_in_lalur": sum(1 for record in records if record["key_empty_in_lalur"]),
            "appears_in_01": sum(1 for record in records if record["appears_in_01"]),
            "appears_in_02": sum(1 for record in records if record["appears_in_02"]),
            "appears_in_aa": sum(1 for record in records if record["appears_in_aa"]),
            "excel_zero_by_iferror": sum(1 for record in records if record["excel_zero_by_iferror"]),
            "expected_absence_count": len(expected),
            "structural_issue_count": len(structural),
            "by_probable_reason": dict(sorted(by_reason.items())),
            "top_blocks": dict(by_block.most_common(20)),
            "examples_by_reason": {
                reason: [record["cell"] for record in records if record["probable_reason"] == reason][:12]
                for reason in sorted(by_reason)
            },
            "recommendation": (
                "Não promover as ausências ainda. Separar casos estruturais de possíveis zeros esperados e validar fiscalmente antes de qualquer regra."
            ),
        }

    @staticmethod
    def _write_csv(path: Path, records: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "lookup_key",
            "lookup_source_cell",
            "lookup_value",
            "lalur_description",
            "lalur_row",
            "lalur_block",
            "appears_in_01",
            "appears_in_02",
            "appears_in_aa",
            "key_empty_in_lalur",
            "excel_cached_value",
            "excel_zero_by_iferror",
            "aa_range_used",
            "aa_return_column",
            "lalur_row_values_e_to_k",
            "probable_reason",
            "expected_absence_or_structural_issue",
            "risk",
            "recommendation",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for record in records:
                row = dict(record)
                row["lalur_row_values_e_to_k"] = json.dumps(row.get("lalur_row_values_e_to_k"), ensure_ascii=False)
                writer.writerow(row)

    @staticmethod
    def _description(values: list[Any]) -> str:
        c_value = values[2] if len(values) > 2 else None
        b_value = values[1] if len(values) > 1 else None
        if c_value not in (None, ""):
            return str(c_value).strip()
        if b_value not in (None, "") and not LalurAaMissingKeyReport._account_key(b_value):
            return str(b_value).strip()
        return ""

    @staticmethod
    def _is_block_label(b_value: Any, c_value: Any) -> bool:
        text = str(b_value or "").strip()
        if not text or c_value not in (None, ""):
            return False
        if LalurAaMissingKeyReport._looks_like_key(text):
            return False
        return any(char.isalpha() for char in text)

    @staticmethod
    def _account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()

    @staticmethod
    def _looks_like_key(value: Any) -> bool:
        text = str(value or "").strip()
        digits = re.sub(r"\D", "", text)
        return len(digits) >= 10 and len(digits) >= max(10, len(text.replace(".", "").replace(",", "")) - 2)

    @staticmethod
    def _row_number(cell: str) -> int:
        return int("".join(char for char in str(cell or "") if char.isdigit()) or 0)

    @staticmethod
    def _is_zero(value: Any) -> bool:
        try:
            return abs(float(value)) <= 0.01
        except (TypeError, ValueError):
            return str(value or "").strip() in {"", "0", "0.0"}

    @staticmethod
    def _truthy(value: Any) -> bool:
        return str(value or "").strip().lower() in {"true", "1", "sim", "yes"}

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no relatório de ausências AA durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Diagnostica chaves ausentes da AA sem promover cálculo.")
    parser.add_argument("base_file")
    parser.add_argument("--aa-map-file", required=True)
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    result = LalurAaMissingKeyReport(
        args.base_file,
        args.aa_map_file,
        args.exports_dir,
        timeout_seconds=args.timeout,
    ).run()
    print(json.dumps({
        "report_file": result["report_file"],
        "records_file": result["records_file"],
        "summary": result["summary"],
        "execution_time_seconds": result["execution_time_seconds"],
    }, ensure_ascii=False, indent=2))
