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


class LalurCtMapper:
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
        json_path = self.exports_dir / f"lalur_ct_map_{timestamp}.json"
        csv_path = self.exports_dir / f"lalur_ct_map_{timestamp}.csv"
        candidates = self._load_candidates()

        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lalur = workbook["LALUR"]
            ct = workbook["CT"]
            rows = [self._inspect(row, lalur, ct) for row in candidates]
        finally:
            workbook.close()

        summary = self._summary(rows)
        report = {
            "mode": "ct_mapping_only",
            "source_file": str(self.base_file),
            "pending_csv": str(self.pending_csv),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "lalur_mode_preserved": "compare_only",
            "write_validated_released": False,
            "workbook_written": False,
            "formulas_replaced_by_values": 0,
            "mixed_ct_ofd_excluded": True,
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
                self._check_timeout("leitura pendências CT")
                if row.get("sheets_envolvidas") != "CT":
                    continue
                rows.append({
                    "cell": str(row.get("cell") or "").strip().upper(),
                    "family": row.get("familia"),
                    "formula_original": row.get("formula_original"),
                })
        return rows

    def _inspect(self, row: dict[str, Any], lalur: Any, ct: Any) -> dict[str, Any]:
        formula = str(row.get("formula_original") or "")
        ct_refs = self._ct_refs(formula)
        ct_values = [
            {
                "ref": ref,
                "value": self._clean(self._read_ref(ct, ref)),
            }
            for ref in ct_refs
        ]
        cache = lalur[row["cell"]].value
        pattern = self._pattern(formula)
        operation = self._operation(formula)
        risk, recommendation = self._risk_recommendation(formula, ct_refs)
        return {
            "cell": row["cell"],
            "formula_original": formula,
            "ct_refs": ct_refs,
            "ct_values": ct_values,
            "operation": operation,
            "excel_cached_value": self._clean(cache),
            "python_rule_proposed": "Avaliar a fórmula original em memória lendo somente as referências CT mapeadas e células LALUR locais.",
            "risk": risk,
            "recommendation": recommendation,
            "formula_pattern": pattern,
        }

    @classmethod
    def _ct_refs(cls, formula: str) -> list[str]:
        refs: list[str] = []
        for match in re.finditer(r"CT!\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?", str(formula or ""), re.IGNORECASE):
            ref = f"{match.group(1).upper()}{match.group(2)}"
            if match.group(3):
                ref += f":{match.group(3).upper()}{match.group(4)}"
            refs.append(ref)
        return refs

    @classmethod
    def _read_ref(cls, sheet: Any, ref: str) -> Any:
        if ":" not in ref:
            return sheet[ref].value
        start, end = ref.split(":", 1)
        start_row, start_col = cls._coordinate_parts(start)
        end_row, end_col = cls._coordinate_parts(end)
        values = []
        for row in sheet.iter_rows(min_row=start_row, max_row=end_row, min_col=start_col, max_col=end_col, values_only=True):
            values.extend(row)
        return values

    @staticmethod
    def _operation(formula: str) -> str:
        text = str(formula or "").upper()
        if "ROUND(" in text:
            return "ROUND sobre soma de célula LALUR e CT."
        if "SUM(" in text:
            return "Soma de range CT com células LALUR."
        if "-" in text.replace("=", ""):
            return "Aritmética com subtração entre LALUR e CT."
        return "Soma direta entre células LALUR e CT."

    @staticmethod
    def _pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"\bCT!", "SHEET!", text)
        text = re.sub(r"\bLALUR!", "LALUR!", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?(?![A-Z])", "NUM", text)
        return text

    @staticmethod
    def _risk_recommendation(formula: str, ct_refs: list[str]) -> tuple[str, str]:
        text = str(formula or "").upper()
        if "OFD!" in text:
            return "alto", "Manter pendente nesta rodada: fórmula mista CT + OFD."
        if not ct_refs:
            return "alto", "Manter pendente: nenhuma referência CT foi reconhecida."
        if all(":" not in ref for ref in ct_refs) or all(re.fullmatch(r"I\d+:J\d+", ref) for ref in ct_refs):
            return "baixo", "Promover em compare_only se o cálculo em memória bater com o cache."
        return "médio", "Promover apenas se o range CT for pequeno e bater com cache."

    @staticmethod
    def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "total_ct_formulas": len(rows),
            "mixed_ct_ofd_excluded": True,
            "by_pattern": dict(Counter(row["formula_pattern"] for row in rows)),
            "by_risk": dict(Counter(row["risk"] for row in rows)),
            "safe_candidate_count": sum(1 for row in rows if row["risk"] in {"baixo", "médio"}),
            "ct_refs_used": sorted({ref for row in rows for ref in row["ct_refs"]}),
            "recommendation": "Promover somente CT puro em compare_only; CT + OFD fica para etapa separada.",
        }

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "ct_refs",
            "ct_values",
            "operation",
            "excel_cached_value",
            "python_rule_proposed",
            "risk",
            "recommendation",
            "formula_pattern",
        ]
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                output = dict(row)
                output["ct_refs"] = ", ".join(output["ct_refs"])
                output["ct_values"] = json.dumps(output["ct_values"], ensure_ascii=False)
                writer.writerow(output)

    @staticmethod
    def _coordinate_parts(coordinate: str) -> tuple[int, int]:
        match = re.fullmatch(r"([A-Z]{1,3})(\d+)", str(coordinate or "").upper())
        if not match:
            raise ValueError(f"Referência inválida: {coordinate}")
        return int(match.group(2)), LalurCtMapper._column_index(match.group(1))

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def _clean(value: Any) -> Any:
        if isinstance(value, list):
            return [WorkbookLoader._clean_value(item) for item in value]
        return WorkbookLoader._clean_value(value)

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no mapeamento CT durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Mapeia fórmulas LALUR que dependem somente de CT.")
    parser.add_argument("base_file")
    parser.add_argument("--pending-csv", required=True)
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    result = LalurCtMapper(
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
