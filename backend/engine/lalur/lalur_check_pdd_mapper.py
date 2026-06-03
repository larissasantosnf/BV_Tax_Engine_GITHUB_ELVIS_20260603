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
from engine.lalur.lalur_aa_dependency_mapper import LalurAaDependencyMapper


class LalurCheckPddMapper:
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
        json_path = self.exports_dir / f"lalur_check_pdd_map_{timestamp}.json"
        csv_path = self.exports_dir / f"lalur_check_pdd_map_{timestamp}.csv"
        candidates = self._load_candidates()

        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lalur = workbook["LALUR"]
            rows = [self._inspect(row, lalur) for row in candidates]
        finally:
            workbook.close()

        summary = self._summary(rows)
        report = {
            "mode": "check_pdd_mapping_only",
            "source_file": str(self.base_file),
            "pending_csv": str(self.pending_csv),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "lalur_mode_preserved": "compare_only",
            "write_validated_released": False,
            "workbook_written": False,
            "formulas_replaced_by_values": 0,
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
                self._check_timeout("leitura pendências Check PDD")
                if row.get("sheets_envolvidas") != "Check PDD":
                    continue
                rows.append({
                    "cell": str(row.get("cell") or "").strip().upper(),
                    "family": row.get("familia"),
                    "formula_original": row.get("formula_original"),
                })
        return rows

    def _inspect(self, row: dict[str, Any], lalur: Any) -> dict[str, Any]:
        formula = str(row.get("formula_original") or "")
        vlookup_args = LalurAaDependencyMapper._vlookup_args(formula)
        first_args = vlookup_args[0] if vlookup_args else []
        lookup_expression = first_args[0].strip() if len(first_args) >= 1 else ""
        table_range = first_args[1].strip() if len(first_args) >= 2 else ""
        return_column = int(LalurAaDependencyMapper._number(first_args[2])) if len(first_args) >= 3 else None
        lookup_value = self._lookup_value(lookup_expression, lalur)
        functions = sorted(set(re.findall(r"\b([A-Z][A-Z0-9\.]*)\s*\(", formula.upper())))
        pattern = self._pattern(formula)
        cache = lalur[row["cell"]].value
        rule, risk, recommendation = self._rule(pattern, functions)
        return {
            "cell": row["cell"],
            "formula_original": formula,
            "check_pdd_range": table_range,
            "lookup_expression": lookup_expression,
            "lookup_value": WorkbookLoader._clean_value(lookup_value),
            "return_column": return_column,
            "functions": functions,
            "excel_cached_value": WorkbookLoader._clean_value(cache),
            "python_rule_proposed": rule,
            "risk": risk,
            "recommendation": recommendation,
            "formula_pattern": pattern,
        }

    @staticmethod
    def _lookup_value(expression: str, lalur: Any) -> Any:
        text = str(expression or "").replace("$", "").strip()
        if re.fullmatch(r"[A-Z]{1,3}\d+", text.upper()):
            return lalur[text.upper()].value
        try:
            return int(text)
        except ValueError:
            return text.strip('"')

    @staticmethod
    def _pattern(formula: str) -> str:
        text = str(formula or "").upper().replace(" ", "")
        text = re.sub(r"'CHECK PDD'!", "SHEET!", text)
        text = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "CELL", text)
        text = re.sub(r"(?<![A-Z])\d+(?:[\.,]\d+)?(?![A-Z])", "NUM", text)
        return text

    @staticmethod
    def _rule(pattern: str, functions: list[str]) -> tuple[str, str, str]:
        if set(functions) == {"CONCATENATE", "VLOOKUP"}:
            return (
                "Avaliar CONCATENATE com VLOOKUP exato em Check PDD e comparar texto com cache.",
                "baixo",
                "Promover em compare_only se o texto calculado bater com o cache.",
            )
        if set(functions) == {"ROUND", "VLOOKUP"}:
            return (
                "Avaliar ROUND(VLOOKUP(...),2), incluindo sinal externo quando houver, e comparar com cache.",
                "baixo",
                "Promover em compare_only se o valor arredondado bater com o cache.",
            )
        if set(functions) == {"IF", "VLOOKUP"}:
            return (
                "Avaliar VLOOKUP exato em Check PDD e retornar OK/NOK conforme comparação com a célula K da LALUR.",
                "baixo",
                "Promover em compare_only se o resultado OK/NOK bater com o cache.",
            )
        return (
            "Padrão fora da lista segura Check PDD.",
            "alto",
            "Manter pendente até mapear manualmente.",
        )

    @staticmethod
    def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "total_check_pdd_formulas": len(rows),
            "by_pattern": dict(Counter(row["formula_pattern"] for row in rows)),
            "by_range": dict(Counter(row["check_pdd_range"] for row in rows)),
            "by_risk": dict(Counter(row["risk"] for row in rows)),
            "safe_candidate_count": sum(1 for row in rows if row["risk"] != "alto"),
            "recommendation": "Promover somente os padrões seguros em compare_only; divergência volta para pendência.",
        }

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        fields = [
            "cell",
            "formula_original",
            "check_pdd_range",
            "lookup_expression",
            "lookup_value",
            "return_column",
            "functions",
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
                output["functions"] = ", ".join(output["functions"])
                writer.writerow(output)

    def _check_timeout(self, stage: str) -> None:
        if self.timeout_seconds and time.monotonic() - self._started > self.timeout_seconds:
            raise TimeoutError(f"Timeout no mapeamento Check PDD durante {stage}.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Mapeia fórmulas LALUR que dependem de Check PDD.")
    parser.add_argument("base_file")
    parser.add_argument("--pending-csv", required=True)
    parser.add_argument("--exports-dir", default="data/exports")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    result = LalurCheckPddMapper(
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
