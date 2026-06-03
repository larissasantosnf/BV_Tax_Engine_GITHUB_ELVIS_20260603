from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader
from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine
from engines.base_engine import GenericSheetEngine


class Engine(GenericSheetEngine):
    status = "SIMULATED"

    FORMULAS = {
        "F7": '="Acumulado"&" "&LALUR!$G$10',
        "H7": '="Acumulado"&" "&LALUR!$G$10',
        "I7": '="Acumulado"&" "&LALUR!$G$10',
        "D8": '=IF(LALUR!$G$11="01",-\'P&C\'!$AA$255,0)',
        "E8": '=IF(LALUR!$G$11="02",-\'P&C\'!$AA$255,0)',
        "D9": '=IF(LALUR!$G$11="01",-\'P&C\'!$AA$261,0)',
        "E9": '=IF(LALUR!$G$11="02",-\'P&C\'!$AA$261,0)',
        "D10": '=ROUND(IF(LALUR!$G$11="01",-\'P&C\'!$AA$242,0),2)',
        "E10": '=ROUND(IF(LALUR!$G$11="02",-\'P&C\'!$AA$242,0),2)',
        "D11": '=ROUND(IF(LALUR!$G$11="01",-\'P&C\'!$AA$246,0),2)',
        "E11": '=ROUND(IF(LALUR!$G$11="02",-\'P&C\'!$AA$246,0),2)',
        "D14": "=-IFERROR(VLOOKUP(B14,SEMESTRE01,20,0),0)",
        "E14": '=-IF(LALUR!$G$11="01",0,IFERROR(VLOOKUP(B14,SEMESTRE02,20,0),0))',
        "F14": "=C14+E14+D14",
        "I14": "=F14-H14",
        "D16": "=ROUND(-IFERROR(VLOOKUP(B16,SEMESTRE01,20,0),0)+SUM(D8:D11),2)",
        "E16": '=ROUND(-IF(LALUR!$G$11="01",0,IFERROR(VLOOKUP(B16,SEMESTRE02,20,0),0))+SUM(E8:E11),2)',
        "F16": "=C16+E16+D16",
        "I16": "=F16-H16",
        "D18": "=D14+D16",
        "E18": "=E14+E16",
        "F18": "=C18+E18+D18",
        "I18": "=F18-H18",
        "D20": "=-IFERROR(VLOOKUP(B20,SEMESTRE01,20,0),0)",
        "E20": "=-IFERROR(VLOOKUP(B20,SEMESTRE02,20,0),0)",
        "F20": "=C20+E20+D20",
        "I20": "=F20-H20",
        "D21": "=-IFERROR(VLOOKUP(B21,SEMESTRE01,20,0),0)",
        "E21": '=-IF(LALUR!$G$11="01",0,IFERROR(VLOOKUP(B21,SEMESTRE02,20,0),0))',
        "F21": "=C21+E21+D21",
        "I21": "=F21-H21",
        "D23": "=D18-D21-D20",
        "E23": "=E18-E21-E20",
        "F23": "=F18-F21-F20",
        "I23": "=I18-I21-I20",
    }

    def simulate(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        treatments: list[dict[str, Any]],
        session: dict[str, Any],
    ) -> dict[str, Any]:
        model = (session.get("_sheet_models") or {}).get(self.sheet_name)
        if model is None or session.get("_include_rows", True):
            model = self.loader.load_sheet_model(base_file, self.sheet_name)

        include_rows = session.get("_include_rows", True)
        rows_before = model.get("max_row") or len(model.get("rows", []))
        rows_after = []
        pending_rules: list[str] = []
        runtime_dependency: dict[str, Any] = {}
        if include_rows:
            rows_after, pending_rules, runtime_dependency = self._build_rows(base_file, balancete_file, session, model)

        pc_dependency_source = session.get("_dependency_sheet_source", {}).get("P&C") or "not_requested"
        pc_dependency_status = session.get("_dependency_sheet_status", {}).get("P&C")
        if include_rows:
            pc_dependency_status = runtime_dependency.get("pc_dependency_status") or pc_dependency_status or "LIVE_WORKBOOK_CACHE"
            if runtime_dependency.get("used_cached_pc"):
                pc_dependency_source = "live_workbook_cache_fallback"
        status = self.status
        if include_rows:
            status = "LAIR_VIEWER_CALCULATION_VALIDATED" if not pending_rules else "LAIR_COMPARE_ONLY_PENDING_DEPENDENCY"

        return {
            "sheet_name": model.get("sheet_name", self.sheet_name),
            "exists": model.get("exists", False),
            "rows_before": rows_before,
            "rows_after": len(rows_after) if include_rows else rows_before,
            "rows": rows_after,
            "inserted_accounts": [],
            "updated_totals": {
                "mode": "lair_formula_engine",
                "formulas": len(self.FORMULAS),
                "calculated_formulas": len(self.FORMULAS) if include_rows else 0,
                "dependencies": ["LALUR", "P&C", "SEMESTRE01", "SEMESTRE02"],
                "pc_dependency_status": pc_dependency_status,
                "pc_dependency_source": pc_dependency_source,
                "used_cached_pc": bool(runtime_dependency.get("used_cached_pc")),
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
            },
            "validations": self._validate(model, []),
            "pending_rules": pending_rules,
            "status": status,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        }

    def _build_rows(
        self,
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
        model: dict[str, Any],
    ) -> tuple[list[list[dict[str, Any]]], list[str], dict[str, Any]]:
        rows = [[dict(cell) for cell in row] for row in model.get("rows", [])]
        context = LairFormulaContext(base_file, balancete_file, session, self.loader)
        try:
            for address, formula in self.FORMULAS.items():
                row_number, column = self._split_address(address)
                value = self._evaluate(address, rows, context)
                self._set_formula_cell(rows, row_number, column, value, formula)
            pending = []
            if context.used_cached_pc:
                pending.append("Dependência P&C lida da planilha base até o motor P&C ser migrado.")
            elif context.pc_dependency_status not in ("PC_INSERTION_ENGINE_VALIDATED", "SIMULATED"):
                pending.append(f"Dependência P&C usada em memória com status {context.pc_dependency_status or 'desconhecido'}; exige validação posterior.")
            runtime_dependency = {
                "used_cached_pc": context.used_cached_pc,
                "pc_dependency_status": context.pc_dependency_status,
            }
            return rows, pending, runtime_dependency
        finally:
            context.close()

    def _evaluate(self, address: str, rows: list[list[dict[str, Any]]], context: "LairFormulaContext") -> Any:
        semester = context.semester_code
        year_label = f"Acumulado {context.year_label}"
        pc = context.pc_value
        value = self._value

        match address:
            case "F7" | "H7" | "I7":
                return year_label
            case "D8":
                return -pc("AA255") if semester == "01" else 0
            case "E8":
                return -pc("AA255") if semester == "02" else 0
            case "D9":
                return -pc("AA261") if semester == "01" else 0
            case "E9":
                return -pc("AA261") if semester == "02" else 0
            case "D10":
                return round(-pc("AA242") if semester == "01" else 0, 2)
            case "E10":
                return round(-pc("AA242") if semester == "02" else 0, 2)
            case "D11":
                return round(-pc("AA246") if semester == "01" else 0, 2)
            case "E11":
                return round(-pc("AA246") if semester == "02" else 0, 2)
            case "D14":
                return -context.semester_lookup("01", self._raw_value(rows, "B14"))
            case "E14":
                return 0 if semester == "01" else -context.semester_lookup("02", self._raw_value(rows, "B14"))
            case "F14":
                return value(rows, "C14") + value(rows, "E14") + value(rows, "D14")
            case "I14":
                return value(rows, "F14") - value(rows, "H14")
            case "D16":
                return round(-context.semester_lookup("01", self._raw_value(rows, "B16")) + self._sum(rows, "D8", "D11"), 2)
            case "E16":
                base = 0 if semester == "01" else context.semester_lookup("02", self._raw_value(rows, "B16"))
                return round(-base + self._sum(rows, "E8", "E11"), 2)
            case "F16":
                return value(rows, "C16") + value(rows, "E16") + value(rows, "D16")
            case "I16":
                return value(rows, "F16") - value(rows, "H16")
            case "D18":
                return value(rows, "D14") + value(rows, "D16")
            case "E18":
                return value(rows, "E14") + value(rows, "E16")
            case "F18":
                return value(rows, "C18") + value(rows, "E18") + value(rows, "D18")
            case "I18":
                return value(rows, "F18") - value(rows, "H18")
            case "D20":
                return -context.semester_lookup("01", self._raw_value(rows, "B20"))
            case "E20":
                return -context.semester_lookup("02", self._raw_value(rows, "B20"))
            case "F20":
                return value(rows, "C20") + value(rows, "E20") + value(rows, "D20")
            case "I20":
                return value(rows, "F20") - value(rows, "H20")
            case "D21":
                return -context.semester_lookup("01", self._raw_value(rows, "B21"))
            case "E21":
                return 0 if semester == "01" else -context.semester_lookup("02", self._raw_value(rows, "B21"))
            case "F21":
                return value(rows, "C21") + value(rows, "E21") + value(rows, "D21")
            case "I21":
                return value(rows, "F21") - value(rows, "H21")
            case "D23":
                return value(rows, "D18") - value(rows, "D21") - value(rows, "D20")
            case "E23":
                return value(rows, "E18") - value(rows, "E21") - value(rows, "E20")
            case "F23":
                return value(rows, "F18") - value(rows, "F21") - value(rows, "F20")
            case "I23":
                return value(rows, "I18") - value(rows, "I21") - value(rows, "I20")
        return None

    def _set_formula_cell(self, rows: list[list[dict[str, Any]]], row_number: int, column: int, value: Any, formula: str) -> None:
        while len(rows) < row_number:
            rows.append([])
        row = rows[row_number - 1]
        while len(row) < column:
            row.append(GenericSheetEngine._cell(f"{self._column_name(len(row) + 1)}{row_number}", ""))
        row[column - 1].update({
            "address": f"{self._column_name(column)}{row_number}",
            "value": value if value is not None else "",
            "formula": True,
            "formula_text": formula,
            "formula_display": "simulated_value",
            "origin": "alterada",
        })

    @classmethod
    def _sum(cls, rows: list[list[dict[str, Any]]], start: str, end: str) -> float:
        start_row, col = cls._split_address(start)
        end_row, end_col = cls._split_address(end)
        if col != end_col:
            return 0.0
        return sum(cls._number(cls._cell_value(rows, row, col)) for row in range(start_row, end_row + 1))

    @classmethod
    def _value(cls, rows: list[list[dict[str, Any]]], address: str) -> float:
        row, column = cls._split_address(address)
        return cls._number(cls._cell_value(rows, row, column))

    @classmethod
    def _raw_value(cls, rows: list[list[dict[str, Any]]], address: str) -> Any:
        row, column = cls._split_address(address)
        return cls._cell_value(rows, row, column)

    @staticmethod
    def _cell_value(rows: list[list[dict[str, Any]]], row: int, column: int) -> Any:
        if row <= 0 or row > len(rows):
            return None
        cells = rows[row - 1]
        if column <= 0 or column > len(cells):
            return None
        return cells[column - 1].get("value")

    @classmethod
    def _split_address(cls, address: str) -> tuple[int, int]:
        letters = "".join(char for char in address if char.isalpha())
        digits = "".join(char for char in address if char.isdigit())
        return int(digits), cls._column_index(letters)

    @staticmethod
    def _number(value: Any) -> float:
        if value in (None, ""):
            return 0.0
        if isinstance(value, str):
            text = value.strip()
            if text and text.count(",") == 1 and all(char.isdigit() or char in ",.-" for char in text):
                try:
                    return float(text.replace(".", "").replace(",", "."))
                except ValueError:
                    return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def _column_name(index: int) -> str:
        name = ""
        while index > 0:
            rem = (index - 1) % 26
            name = chr(65 + rem) + name
            index = (index - 1) // 26
        return name


class LairFormulaContext:
    def __init__(self, base_file: str | Path, balancete_file: str | Path, session: dict[str, Any], loader: WorkbookLoader) -> None:
        self.base_file = base_file
        self.balancete_file = balancete_file
        self.session = session
        self.loader = loader
        self.values_workbook = load_workbook(base_file, data_only=True, read_only=True)
        self.semester_code = "01" if int(session.get("month") or 1) <= 6 else "02"
        self.year_label = self._lalur_value("G10") or session.get("year") or ""
        self.dependency_rows = session.get("_dependency_sheet_rows") or {}
        self.dependency_status = session.get("_dependency_sheet_status") or {}
        self._semester_lookups: dict[str, dict[str, Any]] = {}
        self.used_cached_pc = False
        self.pc_dependency_status = self.dependency_status.get("P&C")

    def close(self) -> None:
        self.values_workbook.close()

    def pc_value(self, address: str) -> float:
        dependency_value = self._dependency_sheet_value("P&C", address)
        if dependency_value is not None:
            return Engine._number(dependency_value)
        self.used_cached_pc = True
        self.pc_dependency_status = "LIVE_WORKBOOK_CACHE"
        sheet_name = WorkbookLoader.find_sheet_name(self.values_workbook.sheetnames, "P&C")
        if not sheet_name:
            return 0.0
        return Engine._number(self.values_workbook[sheet_name][address].value)

    def semester_lookup(self, semester: str, account: Any) -> float:
        if not account or str(account).strip() == "":
            return 0.0
        lookup = self._semester_lookups.get(semester)
        if lookup is None:
            lookup = self._build_semester_lookup(semester)
            self._semester_lookups[semester] = lookup
        return Engine._number(lookup.get(self._account_key(account)))

    def _build_semester_lookup(self, semester: str) -> dict[str, Any]:
        model = self.loader.load_sheet_model(self.base_file, semester)
        if semester == self.semester_code:
            model = BalanceteSheetEngine(semester).simulate(
                base_file=self.base_file,
                balancete_file=self.balancete_file,
                treatments=[],
                session={**self.session, "_sheet_models": {semester: model}, "_include_rows": True},
            )
        lookup: dict[str, Any] = {}
        for row in model.get("rows", []):
            if len(row) < 22:
                continue
            account = self._account_key(row[2].get("value"))
            if account:
                lookup[account] = row[21].get("value")
        return lookup

    def _lalur_value(self, address: str) -> Any:
        sheet_name = WorkbookLoader.find_sheet_name(self.values_workbook.sheetnames, "LALUR")
        if not sheet_name:
            return None
        return self.values_workbook[sheet_name][address].value

    def _dependency_sheet_value(self, sheet_name: str, address: str) -> Any:
        rows = self.dependency_rows.get(sheet_name) or []
        if not rows:
            return None
        row_number, column = Engine._split_address(address)
        if row_number <= 0 or row_number > len(rows):
            return None
        row = rows[row_number - 1]
        if column <= 0 or column > len(row):
            return None
        return row[column - 1].get("value")

    @staticmethod
    def _account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()
