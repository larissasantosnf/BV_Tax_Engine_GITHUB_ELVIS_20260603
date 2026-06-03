from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import csv
import json
from pathlib import Path
import re
import time
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader


class LalurFinalPendingMapper:
    def __init__(
        self,
        base_file: str | Path,
        pending_csv: str | Path,
        exports_dir: str | Path,
        timeout_seconds: int = 60,
    ) -> None:
        self.base_file = Path(base_file)
        self.pending_csv = Path(pending_csv)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self._started = 0.0

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self._started = time.monotonic()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        json_path = self.exports_dir / f"lalur_final_pending_map_{timestamp}.json"
        csv_path = self.exports_dir / f"lalur_final_pending_map_{timestamp}.csv"
        candidates = self._load_candidates()

        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            rows = [self._inspect(row, workbook) for row in candidates]
        finally:
            workbook.close()

        summary = self._summary(rows)
        report = {
            "mode": "lalur_final_pending_mapping_only",
            "source_file": str(self.base_file),
            "pending_csv": str(self.pending_csv),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "lalur_mode_preserved": "compare_only",
            "write_validated_released": False,
            "workbook_written": False,
            "formulas_replaced_by_values": 0,
            "external_sheet_engines_status": "EXTERNAL_SHEET_ENGINES_PENDING",
            "summary": summary,
            "records_file": str(csv_path),
            "records": rows,
            "execution_time_seconds": round(time.monotonic() - self._started, 3),
        }
        self._write_csv(csv_path, rows)
        report["report_file"] = str(json_path)
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _load_candidates(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with self.pending_csv.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                self._check_timeout("leitura das 32 pendências")
                rows.append({
                    "cell": str(row.get("cell") or "").strip().upper(),
                    "family": row.get("familia"),
                    "formula_original": row.get("formula_original"),
                    "original_reason": row.get("motivo"),
                })
        return rows

    def _inspect(self, row: dict[str, Any], workbook: Any) -> dict[str, Any]:
        formula = str(row.get("formula_original") or "")
        refs = self._sheet_refs(formula)
        sheets = sorted({ref["sheet"] for ref in refs if ref["sheet"].upper() != "LALUR"})
        group = self._dependency_group(formula, sheets)
        risk = self._risk(group)
        record = {
            "cell": row["cell"],
            "formula_original": formula,
            "family": row.get("family"),
            "dependency_group": group,
            "sheets_used": sheets,
            "refs_used": [ref["display"] for ref in refs],
            "ref_values": [self._read_ref_summary(workbook, ref) for ref in refs],
            "excel_cached_value": self._clean(workbook["LALUR"][row["cell"]].value),
            "formula_pattern": self._pattern(formula),
            "risk": risk,
            "can_validate_directly_from_live_workbook": True,
            "safe_compare_only_candidate": True,
            "attack_order": self._attack_order(group),
            "python_rule_proposed": self._python_rule(group),
            "recommendation": self._recommendation(group),
            "original_pending_reason": row.get("original_reason"),
        }
        return record

    @classmethod
    def _sheet_refs(cls, formula: str) -> list[dict[str, str]]:
        refs: list[dict[str, str]] = []
        pattern = re.compile(
            r"(?P<sheet>'[^']+'|[A-Za-z0-9_ .&/çÇãÃáÁéÉíÍóÓúÚ-]+)!"
            r"\$?(?P<start_col>[A-Z]{1,3})(?:\$?(?P<start_row>\d+))?"
            r"(?::\$?(?P<end_col>[A-Z]{1,3})(?:\$?(?P<end_row>\d+))?)?",
            re.IGNORECASE,
        )
        for match in pattern.finditer(str(formula or "")):
            sheet = match.group("sheet").strip("'").lstrip("+-*/(")
            start = f"{match.group('start_col').upper()}{match.group('start_row') or ''}"
            end_col = match.group("end_col")
            end = f"{end_col.upper()}{match.group('end_row') or ''}" if end_col else ""
            address = f"{start}:{end}" if end else start
            refs.append({
                "sheet": sheet,
                "address": address,
                "display": f"{sheet}!{address}",
            })
        return refs

    @staticmethod
    def _dependency_group(formula: str, sheets: list[str]) -> str:
        sheet_set = {sheet.upper() for sheet in sheets}
        if {"CT", "OFD"} <= sheet_set:
            return "CT + OFD mistas"
        if sheet_set == {"OFD"}:
            return "OFD isoladas"
        if sheet_set == {"IRPJ"}:
            return "IRPJ"
        if sheet_set == {"CSLL"}:
            return "CSLL"
        if sheet_set == {"LAIR"}:
            return "LAIR"
        if sheet_set == {"DOA"}:
            return "Doa"
        if sheet_set == {"AA"}:
            return "AA remanescente"
        text = str(formula or "").upper()
        if "IFERROR(" in text and ("'VC1'!" in text or "'VC2'!" in text):
            return "IFERROR sem sheet explícita"
        return "outras"

    @staticmethod
    def _risk(group: str) -> str:
        return {
            "LAIR": "baixo",
            "Doa": "baixo",
            "IRPJ": "médio",
            "CSLL": "médio",
            "OFD isoladas": "médio",
            "CT + OFD mistas": "médio",
            "AA remanescente": "médio",
            "IFERROR sem sheet explícita": "médio",
        }.get(group, "alto")

    @staticmethod
    def _attack_order(group: str) -> int:
        return {
            "LAIR": 1,
            "Doa": 1,
            "IRPJ": 2,
            "CSLL": 2,
            "OFD isoladas": 3,
            "CT + OFD mistas": 4,
            "AA remanescente": 5,
            "IFERROR sem sheet explícita": 6,
        }.get(group, 7)

    @staticmethod
    def _python_rule(group: str) -> str:
        if group == "AA remanescente":
            return "Avaliar SUMIF em memória lendo somente AA!C:C e AA!J:J, depois comparar com cache Excel."
        if group == "IFERROR sem sheet explícita":
            return "Avaliar IFERROR/IF em memória lendo somente VC1/VC2 referenciadas, depois comparar com cache Excel."
        return "Avaliar a fórmula original em memória lendo somente as referências externas e células LALUR usadas."

    @staticmethod
    def _recommendation(group: str) -> str:
        if group == "CT + OFD mistas":
            return "Promover em compare_only como uso LALUR de CT/OFD; manter motores CT e OFD como pendentes externos."
        if group == "AA remanescente":
            return "Promover somente se SUMIF bater com cache; manter AA como fonte viva e revisar montagem da AA fora desta etapa."
        if group == "IFERROR sem sheet explícita":
            return "Promover por último se bater com cache; corrigir detector de dependência depois para reconhecer VC1/VC2 entre aspas."
        return "Promover em compare_only se o cálculo em memória bater exatamente com o cache."

    def _read_ref_summary(self, workbook: Any, ref: dict[str, str]) -> dict[str, Any]:
        self._check_timeout(f"leitura {ref['display']}")
        sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, ref["sheet"])
        if not sheet_name:
            return {"ref": ref["display"], "value": None, "status": "sheet_missing"}
        sheet = workbook[sheet_name]
        address = ref["address"]
        if ":" not in address:
            return {"ref": ref["display"], "value": self._clean(sheet[address].value), "status": "single_cell"}
        start, end = address.split(":", 1)
        start_row, start_col = self._range_endpoint(sheet, start, is_end=False)
        end_row, end_col = self._range_endpoint(sheet, end, is_end=True)
        sample = []
        non_empty = 0
        total = 0
        for row in sheet.iter_rows(min_row=start_row, max_row=end_row, min_col=start_col, max_col=end_col, values_only=True):
            for value in row:
                total += 1
                if value not in (None, ""):
                    non_empty += 1
                    if len(sample) < 8:
                        sample.append(self._clean(value))
        return {
            "ref": ref["display"],
            "status": "range",
            "rows": end_row - start_row + 1,
            "columns": end_col - start_col + 1,
            "total_cells": total,
            "non_empty": non_empty,
            "sample_non_empty": sample,
        }

    @classmethod
    def _range_endpoint(cls, sheet: Any, address: str, is_end: bool) -> tuple[int, int]:
        clean = str(address or "").replace("$", "").strip().upper()
        letters = "".join(char for char in clean if char.isalpha())
        digits = "".join(char for char in clean if char.isdigit())
        return (int(digits) if digits else (sheet.max_row if is_end else 1)), cls._column_index(letters)

    @staticmethod
    def _pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"'[^']+'!", "SHEET!", text)
        text = re.sub(r"[A-Z0-9_ .&/ÇÃÁÉÍÓÚ-]+!", "SHEET!", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"\$?[A-Z]{1,3}:\$?[A-Z]{1,3}", "COLRANGE", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?(?![A-Z])", "NUM", text)
        return text

    @staticmethod
    def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        groups: dict[str, dict[str, Any]] = {}
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[row["dependency_group"]].append(row)
        for group, group_rows in sorted(grouped.items(), key=lambda item: (LalurFinalPendingMapper._attack_order(item[0]), item[0])):
            refs = sorted({ref for row in group_rows for ref in row["refs_used"]})
            groups[group] = {
                "quantidade": len(group_rows),
                "celulas": [row["cell"] for row in group_rows],
                "formula_original_exemplos": [row["formula_original"] for row in group_rows[:5]],
                "sheets_cells_ranges_used": refs,
                "risco": LalurFinalPendingMapper._risk(group),
                "can_validate_directly_from_live_workbook": all(row["can_validate_directly_from_live_workbook"] for row in group_rows),
                "safe_compare_only_candidates": sum(1 for row in group_rows if row["safe_compare_only_candidate"]),
                "attack_order": LalurFinalPendingMapper._attack_order(group),
                "recommendation": LalurFinalPendingMapper._recommendation(group),
            }
        return {
            "total_final_pending_formulas": len(rows),
            "by_group": groups,
            "by_risk": dict(Counter(row["risk"] for row in rows)),
            "safe_compare_only_candidate_count": sum(1 for row in rows if row["safe_compare_only_candidate"]),
            "recommended_attack_order": [
                "LAIR e Doa",
                "IRPJ e CSLL com ranges pequenos",
                "OFD isolado",
                "CT + OFD mistas",
                "AA remanescente",
                "IFERROR sem sheet explícita",
            ],
            "external_sheet_engines_status": "EXTERNAL_SHEET_ENGINES_PENDING",
        }

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "family",
            "dependency_group",
            "sheets_used",
            "refs_used",
            "ref_values",
            "excel_cached_value",
            "formula_pattern",
            "risk",
            "can_validate_directly_from_live_workbook",
            "safe_compare_only_candidate",
            "attack_order",
            "python_rule_proposed",
            "recommendation",
            "original_pending_reason",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                output = dict(row)
                for key in {"sheets_used", "refs_used", "ref_values"}:
                    output[key] = json.dumps(output[key], ensure_ascii=False)
                writer.writerow(output)

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def _clean(value: Any) -> Any:
        return WorkbookLoader._clean_value(value)

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no mapeamento final durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Mapeia as pendências finais da LALUR para escopo compare_only.")
    parser.add_argument("base_file")
    parser.add_argument("--pending-csv", required=True)
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    result = LalurFinalPendingMapper(
        args.base_file,
        args.pending_csv,
        args.exports_dir,
        timeout_seconds=args.timeout,
    ).run()
    print(json.dumps({
        "report_file": result["report_file"],
        "records_file": result["records_file"],
        "summary": result["summary"],
        "execution_time_seconds": result["execution_time_seconds"],
    }, ensure_ascii=False, indent=2))
