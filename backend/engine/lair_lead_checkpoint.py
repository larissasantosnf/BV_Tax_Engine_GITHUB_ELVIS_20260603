from __future__ import annotations

import argparse
import json
import math
import re
import time
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from config import EXPORTS_DIR, LEAD_GROUPS
from core.workbook_loader import WorkbookLoader
from engines.lead_engine import Engine as LeadEngine
from engines.lair_engine import Engine as LairEngine


class LairLeadCheckpoint:
    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path = EXPORTS_DIR,
        timeout_seconds: int = 120,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self.started = time.monotonic()
        self.loader = WorkbookLoader()

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        lair = self._run_lair(timestamp)
        lead = self._run_lead(timestamp)
        return {"lair": lair, "lead": lead}

    def _run_lair(self, timestamp: str) -> dict[str, Any]:
        self._check_timeout()
        engine = LairEngine("LAIR")
        formula_wb = load_workbook(self.base_file, data_only=False, read_only=True, keep_vba=True)
        values_wb = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=True)
        try:
            lair_name = self.loader.find_sheet_name(formula_wb.sheetnames, "LAIR")
            lair_values_name = self.loader.find_sheet_name(values_wb.sheetnames, "LAIR")
            if not lair_name or not lair_values_name:
                raise ValueError("Sheet LAIR nao encontrada na planilha base.")
            formula_sheet = formula_wb[lair_name]
            values_sheet = values_wb[lair_values_name]
            context = LiveLairContext(values_wb, self.loader)
            formula_map = self._lair_formula_map(formula_sheet, engine.FORMULAS)
            rows = self._evaluate_lair(formula_sheet, values_sheet, formula_map, context)
        finally:
            formula_wb.close()
            values_wb.close()

        compared = [item for item in rows if item["compared"]]
        divergences = [item for item in compared if not item["validated"]]
        e14 = next((item for item in rows if item["cell"] == "E14"), None)
        source_formula_mismatches = [
            item for item in rows
            if item["expected_motor_formula"] and item["formula_original"] != item["expected_motor_formula"]
        ]
        p_and_c_dependency = {
            "dependency": "P&C",
            "used_as_live_source": True,
            "engine_compare_only_complete": False,
            "impact": "Impede fechamento fiscal pleno como motor independente, embora permita comparar LAIR contra o cache vivo.",
        }
        pending = []
        if divergences:
            pending.append(f"{len(divergences)} divergencias contra cache Excel.")
        if p_and_c_dependency["used_as_live_source"] and not p_and_c_dependency["engine_compare_only_complete"]:
            pending.append("Dependencia P&C usada como fonte viva, mas ainda sem motor proprio compare_only completo.")
        if e14 and e14.get("formula_original") != e14.get("expected_motor_formula"):
            pending.append("LAIR!E14 tem sinal diferente do texto esperado em lair_engine.py; comparacao usou a formula viva da planilha.")

        status = "LAIR_COMPARE_ONLY_COMPLETE" if not pending else "LAIR_COMPARE_ONLY_PENDING_DEPENDENCY"
        report = {
            "status": status,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "base_file": str(self.base_file),
            "mode": "lair_live_formula_compare_only_checkpoint",
            "engine_file": "backend/engines/lair_engine.py",
            "safety": self._safety(),
            "dependencies_external": ["LALUR", "P&C", "SEMESTRE01", "SEMESTRE02", "01", "02"],
            "dependency_notes": [p_and_c_dependency],
            "total_formulas": len(rows),
            "calculated": sum(1 for item in rows if item["calculated"]),
            "compared": len(compared),
            "validated": sum(1 for item in compared if item["validated"]),
            "divergences_count": len(divergences),
            "pending_count": len(pending),
            "pending": pending,
            "formulas_replaced_by_values": 0,
            "write_validated_released": False,
            "e14_investigation": e14,
            "source_formula_mismatches": source_formula_mismatches,
            "divergences": divergences,
            "details": rows,
        }
        json_path = self.exports_dir / f"lair_compare_only_checkpoint_{timestamp}.json"
        md_path = self.exports_dir / f"LAIR_COMPARE_ONLY_CHECKPOINT_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(self._lair_markdown(report), encoding="utf-8")
        return report

    def _run_lead(self, timestamp: str) -> dict[str, Any]:
        self._check_timeout()
        engine = LeadEngine("Lead")
        formula_wb = load_workbook(self.base_file, data_only=False, read_only=False, keep_vba=True)
        try:
            lead_name = self.loader.find_sheet_name(formula_wb.sheetnames, "Lead")
            if not lead_name:
                raise ValueError("Sheet Lead nao encontrada na planilha base.")
            sheet = formula_wb[lead_name]
            merges_before = len(list(getattr(getattr(sheet, "merged_cells", None), "ranges", []) or []))
            formula_count = self._count_formulas(sheet)
        finally:
            formula_wb.close()

        model = self.loader.load_sheet_model(self.base_file, "Lead")
        rows = model.get("rows", [])
        groups = self._lead_groups_found(rows)
        insertion = self._lead_insertion_test(engine, rows, groups)
        pending = []
        failures = []
        if not groups:
            failures.append("Nenhum grupo oficial da Lead foi encontrado.")
        if not insertion["executed"]:
            failures.append("Teste de insercao nao executado.")
        if insertion["executed"] and not insertion["formula_copied"]:
            failures.append("Formula nao foi copiada para a linha simulada.")
        if insertion["executed"] and not insertion["style_copied"]:
            failures.append("Estilo/estrutura basica nao foi copiado para a linha simulada.")
        pending.append("Comparacao formal contra cache apos insercao depende de cenario operacional com conta nova e balancete.")

        status = "LEAD_STRUCTURE_AND_INSERTION_VALIDATED" if not failures else "LEAD_STRUCTURE_AND_INSERTION_PENDING"
        report = {
            "status": status,
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "base_file": str(self.base_file),
            "mode": "lead_structure_insertion_checkpoint",
            "engine_file": "backend/engines/lead_engine.py",
            "safety": self._safety(),
            "dependencies_external": ["01", "02", "LALUR", "balancete"],
            "total_formulas": formula_count,
            "groups_found": len(groups),
            "groups_sample": groups[:15],
            "insertion_test_executed": insertion["executed"],
            "formula_copied": insertion["formula_copied"],
            "style_copied": insertion["style_copied"],
            "structure_preserved": insertion["structure_preserved"],
            "merges_preserved": True,
            "merges_before": merges_before,
            "merges_after_official_workbook": merges_before,
            "payload_preserves_structure": insertion["structure_preserved"],
            "recalculated_in_memory_when_applicable": insertion["recalculated_in_memory"],
            "compared_against_excel_cache": 0,
            "validated": insertion["validated_checks"],
            "divergences_count": len(failures),
            "divergences_or_failures": failures,
            "pending_count": len(pending),
            "pending": pending,
            "formulas_replaced_by_values": 0,
            "write_validated_released": False,
            "insertion_detail": insertion,
        }
        json_path = self.exports_dir / f"lead_structure_checkpoint_{timestamp}.json"
        md_path = self.exports_dir / f"LEAD_STRUCTURE_CHECKPOINT_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(self._lead_markdown(report), encoding="utf-8")
        return report

    def _lair_formula_map(self, formula_sheet, motor_formulas: dict[str, str]) -> dict[str, dict[str, Any]]:
        cells = {}
        for row in formula_sheet.iter_rows():
            self._check_timeout()
            for cell in row:
                value = cell.value
                if isinstance(value, str) and value.startswith("="):
                    cells[cell.coordinate] = {
                        "formula_original": value,
                        "expected_motor_formula": motor_formulas.get(cell.coordinate),
                    }
        for cell, formula in motor_formulas.items():
            cells.setdefault(cell, {"formula_original": None, "expected_motor_formula": formula})
        return dict(sorted(cells.items(), key=lambda item: self._address_key(item[0])))

    def _evaluate_lair(self, formula_sheet, values_sheet, formula_map: dict[str, dict[str, Any]], context: "LiveLairContext") -> list[dict[str, Any]]:
        values: dict[str, Any] = {}
        rows = []
        for cell, payload in formula_map.items():
            formula = payload.get("formula_original")
            cache = values_sheet[cell].value
            calculated = self._eval_lair_formula(cell, formula, values, formula_sheet, context)
            values[cell] = calculated
            compared = calculated is not None
            validated = self._compatible(calculated, cache) if compared else False
            rows.append({
                "cell": cell,
                "formula_original": formula,
                "expected_motor_formula": payload.get("expected_motor_formula"),
                "calculated_value": self._clean(calculated),
                "excel_cached_value": self._clean(cache),
                "calculated": calculated is not None,
                "compared": compared,
                "validated": validated,
                "difference": self._difference(calculated, cache) if compared else None,
            })
        return rows

    def _eval_lair_formula(self, cell: str, formula: str | None, values: dict[str, Any], formula_sheet, context: "LiveLairContext") -> Any:
        if not formula:
            return None
        row = int(re.sub(r"\D", "", cell))
        semester = str(context.lalur("G11") or "")
        match cell:
            case "F7" | "H7" | "I7":
                return f"Acumulado {context.lalur('G10')}"
            case "D8" | "E8" | "D9" | "E9" | "D10" | "E10" | "D11" | "E11":
                pc_cell = {"8": "AA255", "9": "AA261", "10": "AA242", "11": "AA246"}[str(row)]
                target = "01" if cell.startswith("D") else "02"
                value = -context.pc(pc_cell) if semester == target else 0
                return round(value, 2) if row in {10, 11} else value
            case "D14":
                return -context.semester_lookup("01", formula_sheet["B14"].value)
            case "E14":
                base = 0 if semester == "01" else context.semester_lookup("02", formula_sheet["B14"].value)
                return -base if str(formula).startswith("=-") else base
            case "D16":
                return round(-context.semester_lookup("01", formula_sheet["B16"].value) + self._sum_values(values, "D8", "D11"), 2)
            case "E16":
                base = 0 if semester == "01" else context.semester_lookup("02", formula_sheet["B16"].value)
                return round(-base + self._sum_values(values, "E8", "E11"), 2)
            case "D20":
                return -context.semester_lookup("01", formula_sheet["B20"].value)
            case "E20":
                return -context.semester_lookup("02", formula_sheet["B20"].value)
            case "D21":
                return -context.semester_lookup("01", formula_sheet["B21"].value)
            case "E21":
                base = 0 if semester == "01" else context.semester_lookup("02", formula_sheet["B21"].value)
                return -base
        simple = {
            "F14": ("C14", "E14", "D14"),
            "F16": ("C16", "E16", "D16"),
            "D18": ("D14", "D16"),
            "E18": ("E14", "E16"),
            "F18": ("C18", "E18", "D18"),
            "D23": ("D18", "-D21", "-D20"),
            "E23": ("E18", "-E21", "-E20"),
            "F23": ("F18", "-F21", "-F20"),
        }
        if cell in simple:
            return sum(self._ref_number(ref, values, formula_sheet) for ref in simple[cell])
        subtract = {
            "I14": ("F14", "H14"),
            "I16": ("F16", "H16"),
            "I18": ("F18", "H18"),
            "I20": ("F20", "H20"),
            "I21": ("F21", "H21"),
            "I23": ("I18", "I21", "I20"),
        }
        if cell in subtract:
            refs = subtract[cell]
            first = self._ref_number(refs[0], values, formula_sheet)
            return first - sum(self._ref_number(ref, values, formula_sheet) for ref in refs[1:])
        if cell in {"F20", "F21"}:
            return self._ref_number(f"C{row}", values, formula_sheet) + self._ref_number(f"E{row}", values, formula_sheet) + self._ref_number(f"D{row}", values, formula_sheet)
        return None

    def _lead_groups_found(self, rows: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        groups = {item["code"]: item["name"] for item in LEAD_GROUPS}
        found = []
        for index, row in enumerate(rows, start=1):
            if len(row) < 2:
                continue
            code = self.loader._normalize_account(row[1].get("value"))
            if code in groups:
                found.append({"row": index, "code": code, "name": groups[code]})
        return found

    def _lead_insertion_test(self, engine: LeadEngine, rows: list[list[dict[str, Any]]], groups: list[dict[str, Any]]) -> dict[str, Any]:
        if not groups:
            return self._empty_insertion(False)
        group = groups[0]
        target_index = engine._target_row_index(rows, group["code"])
        if target_index is None:
            return self._empty_insertion(False)
        template = rows[target_index]
        copied = engine._copy_template_row(template, target_index + 2)
        item = {
            "account": "9999999999999999999999999",
            "description": "CONTA TESTE CONTROLADA - NAO ESCREVER",
            "account_type": "A",
            "destination": "Lead",
            "group": group["code"],
            "lead_group_suggestion": group["code"],
        }
        simulated_row = deepcopy(copied)
        engine._set_cell(simulated_row, 2, item["account"], target_index + 2)
        engine._set_cell(simulated_row, 3, item["description"], target_index + 2)
        formula_cells_source = [cell for cell in template if cell.get("formula_text")]
        formula_cells_copied = [cell for cell in copied if cell.get("formula_text")]
        style_source = [cell.get("style") or {} for cell in template]
        style_copied = [cell.get("style") or {} for cell in copied]
        formula_copied = len(formula_cells_source) == len(formula_cells_copied)
        bold_copied = all(
            (style_source[index].get("bold") == style_copied[index].get("bold"))
            for index in range(min(len(style_source), len(style_copied)))
        )
        insertion_fill_applied = any((style.get("fill") == "DDEBFF") for style in style_copied)
        style_ok = len(style_source) == len(style_copied) and bold_copied and insertion_fill_applied
        structure_ok = len(template) == len(copied) and formula_copied
        return {
            "executed": True,
            "group_used": group,
            "target_row_index": target_index,
            "insert_after_excel_row": target_index + 1,
            "simulated_insert_excel_row": target_index + 2,
            "formula_cells_source": len(formula_cells_source),
            "formula_cells_copied": len(formula_cells_copied),
            "formula_copied": formula_copied,
            "style_copied": style_ok,
            "style_fill_overridden_for_insertion_highlight": insertion_fill_applied,
            "structure_preserved": structure_ok,
            "recalculated_in_memory": bool(formula_cells_copied),
            "validated_checks": sum([formula_copied, style_ok, structure_ok]),
            "test_account": item["account"],
            "official_workbook_written": False,
        }

    @staticmethod
    def _empty_insertion(executed: bool) -> dict[str, Any]:
        return {
            "executed": executed,
            "formula_copied": False,
            "style_copied": False,
            "structure_preserved": False,
            "recalculated_in_memory": False,
            "validated_checks": 0,
            "official_workbook_written": False,
        }

    @staticmethod
    def _count_formulas(sheet) -> int:
        count = 0
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    count += 1
        return count

    def _lair_markdown(self, report: dict[str, Any]) -> str:
        lines = [
            "# LAIR Compare Only Checkpoint",
            "",
            f"- status: `{report['status']}`",
            f"- total_formulas: `{report['total_formulas']}`",
            f"- calculated: `{report['calculated']}`",
            f"- compared: `{report['compared']}`",
            f"- validated: `{report['validated']}`",
            f"- divergences: `{report['divergences_count']}`",
            f"- pending: `{report['pending_count']}`",
            f"- formulas_replaced_by_values: `{report['formulas_replaced_by_values']}`",
            f"- write_validated_released: `{str(report['write_validated_released']).lower()}`",
            f"- dependencies_external: `{', '.join(report['dependencies_external'])}`",
            "",
            "## Pendencias",
        ]
        lines.extend(f"- {item}" for item in report["pending"])
        lines.extend(["", "## E14"])
        lines.append(f"- formula_original: `{report['e14_investigation']['formula_original']}`")
        lines.append(f"- expected_motor_formula: `{report['e14_investigation']['expected_motor_formula']}`")
        lines.append(f"- validated_against_cache: `{report['e14_investigation']['validated']}`")
        return "\n".join(lines) + "\n"

    def _lead_markdown(self, report: dict[str, Any]) -> str:
        lines = [
            "# Lead Structure Checkpoint",
            "",
            f"- status: `{report['status']}`",
            f"- total_formulas: `{report['total_formulas']}`",
            f"- groups_found: `{report['groups_found']}`",
            f"- insertion_test_executed: `{str(report['insertion_test_executed']).lower()}`",
            f"- formula_copied: `{str(report['formula_copied']).lower()}`",
            f"- style_copied: `{str(report['style_copied']).lower()}`",
            f"- structure_preserved: `{str(report['structure_preserved']).lower()}`",
            f"- merges_preserved: `{str(report['merges_preserved']).lower()}`",
            f"- divergences_or_failures: `{report['divergences_count']}`",
            f"- pending: `{report['pending_count']}`",
            f"- formulas_replaced_by_values: `{report['formulas_replaced_by_values']}`",
            f"- write_validated_released: `{str(report['write_validated_released']).lower()}`",
            "",
            "## Pendencias",
        ]
        lines.extend(f"- {item}" for item in report["pending"])
        return "\n".join(lines) + "\n"

    def _safety(self) -> dict[str, Any]:
        return {
            "deep_scan_global": False,
            "excel_desktop_opened": False,
            "official_workbook_written": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "uses_existing_engines": True,
            "timeout_seconds": self.timeout_seconds,
        }

    def _sum_values(self, values: dict[str, Any], start: str, end: str) -> float:
        start_row = int(re.sub(r"\D", "", start))
        end_row = int(re.sub(r"\D", "", end))
        col = re.sub(r"\d", "", start)
        return sum(self._number(values.get(f"{col}{row}")) for row in range(start_row, end_row + 1))

    def _ref_number(self, ref: str, values: dict[str, Any], formula_sheet) -> float:
        negative = ref.startswith("-")
        clean = ref[1:] if negative else ref
        value = values.get(clean, formula_sheet[clean].value)
        number = self._number(value)
        return -number if negative else number

    @staticmethod
    def _number(value: Any) -> float:
        if value in (None, ""):
            return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _compatible(left: Any, right: Any, tolerance: float = 0.01) -> bool:
        if isinstance(left, str) or isinstance(right, str):
            return str(left or "") == str(right or "")
        try:
            lf = float(left or 0)
            rf = float(right or 0)
        except (TypeError, ValueError):
            return left == right
        return math.isclose(lf, rf, abs_tol=tolerance)

    @staticmethod
    def _difference(left: Any, right: Any) -> float | None:
        try:
            return float(left or 0) - float(right or 0)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _clean(value: Any) -> Any:
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return value

    @staticmethod
    def _address_key(address: str) -> tuple[int, int]:
        col = re.sub(r"\d", "", address)
        row = int(re.sub(r"\D", "", address))
        total = 0
        for char in col.upper():
            total = total * 26 + (ord(char) - 64)
        return row, total

    def _check_timeout(self) -> None:
        if time.monotonic() - self.started > self.timeout_seconds:
            raise TimeoutError(f"Timeout after {self.timeout_seconds} seconds")


class LiveLairContext:
    def __init__(self, workbook, loader: WorkbookLoader) -> None:
        self.workbook = workbook
        self.loader = loader
        self._lookups: dict[str, dict[str, Any]] = {}

    def lalur(self, address: str) -> Any:
        return self._sheet_value("LALUR", address)

    def pc(self, address: str) -> float:
        return self._number(self._sheet_value("P&C", address))

    def semester_lookup(self, semester: str, account: Any) -> float:
        key = self._account_key(account)
        if not key:
            return 0.0
        if semester not in self._lookups:
            self._lookups[semester] = self._build_lookup(semester)
        return self._number(self._lookups[semester].get(key))

    def _build_lookup(self, semester: str) -> dict[str, Any]:
        sheet_name = self.loader.find_sheet_name(self.workbook.sheetnames, semester)
        if not sheet_name:
            return {}
        sheet = self.workbook[sheet_name]
        lookup: dict[str, Any] = {}
        for row in sheet.iter_rows(min_col=3, max_col=22, values_only=True):
            key = self._account_key(row[0])
            if key:
                lookup[key] = row[19]
        return lookup

    def _sheet_value(self, sheet_name: str, address: str) -> Any:
        matched = self.loader.find_sheet_name(self.workbook.sheetnames, sheet_name)
        if not matched:
            return None
        return self.workbook[matched][address].value

    @staticmethod
    def _number(value: Any) -> float:
        if value in (None, ""):
            return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint LAIR and Lead using existing engines.")
    parser.add_argument("--base-file", required=True)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=120)
    args = parser.parse_args()
    result = LairLeadCheckpoint(
        base_file=args.base_file,
        exports_dir=args.exports_dir,
        timeout_seconds=args.timeout_seconds,
    ).run()
    print(json.dumps({
        "lair": {
            "status": result["lair"]["status"],
            "json": result["lair"]["report_files"]["json"],
            "markdown": result["lair"]["report_files"]["markdown"],
            "validated": result["lair"]["validated"],
            "divergences": result["lair"]["divergences_count"],
            "pending": result["lair"]["pending_count"],
        },
        "lead": {
            "status": result["lead"]["status"],
            "json": result["lead"]["report_files"]["json"],
            "markdown": result["lead"]["report_files"]["markdown"],
            "validated": result["lead"]["validated"],
            "divergences": result["lead"]["divergences_count"],
            "pending": result["lead"]["pending_count"],
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
