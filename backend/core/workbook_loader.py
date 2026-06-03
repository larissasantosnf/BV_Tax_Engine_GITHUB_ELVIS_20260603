from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from copy import deepcopy
import re
from threading import RLock
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from typing import Any

from openpyxl import load_workbook

from config import HIDDEN_REFERENCE_SHEETS, WORKBOOK_SHEET_CATALOG


@dataclass
class WorkbookSnapshot:
    file_name: str
    file_path: str
    visible_sheets: list[str]
    hidden_sheets: list[str]
    hidden_reference_sheets: dict[str, bool]
    visible_rows_preview: dict[str, list[list[Any]]]
    hidden_rows_preview: dict[str, list[list[Any]]]
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class WorkbookLoader:
    MIN_ACCOUNT_DIGITS = 20
    MAX_ACCOUNT_DIGITS = 30
    PREVIEW_MAX_ROWS = 8
    PREVIEW_MAX_COLS = 12
    VIEWER_MAX_ROWS = 10000
    VIEWER_MAX_COLS = 40
    HEADER_SCAN_ROWS = 20
    _model_cache: dict[tuple[str, int, int, str], dict[str, Any]] = {}
    _viewer_cache: dict[tuple[str, int, int, str, int | None], dict[str, Any]] = {}
    _cache_lock = RLock()

    def load_workbook_snapshot(self, file_path: Path) -> WorkbookSnapshot:
        try:
            return self._load_fast_snapshot(Path(file_path))
        except Exception:
            return self._load_openpyxl_snapshot(Path(file_path))

    def _load_fast_snapshot(self, file_path: Path) -> WorkbookSnapshot:
        with ZipFile(file_path) as archive:
            root = ET.fromstring(archive.read("xl/workbook.xml"))

        ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        visible_sheets: list[str] = []
        hidden_sheets: list[str] = []
        sheet_names: list[str] = []
        for node in root.findall("main:sheets/main:sheet", ns):
            name = node.attrib.get("name")
            if not name:
                continue
            sheet_names.append(name)
            if node.attrib.get("state", "visible") == "visible":
                visible_sheets.append(name)
            else:
                hidden_sheets.append(name)

        hidden_reference_sheets = {
            sheet_name: self.find_sheet_name(sheet_names, sheet_name) is not None
            for sheet_name in HIDDEN_REFERENCE_SHEETS
        }

        metrics = {
            "sheet_count": len(sheet_names),
            "visible_sheet_count": len(visible_sheets),
            "hidden_sheet_count": len(hidden_sheets),
            "file_size_kb": round(file_path.stat().st_size / 1024, 2),
            "has_plano_de_contas": self.find_sheet_name(sheet_names, "PLANO_CONTAS") is not None,
            "has_contas_ignoradas": self.find_sheet_name(sheet_names, "CONTAS_IGNORADAS") is not None,
        }

        return WorkbookSnapshot(
            file_name=file_path.name,
            file_path=str(file_path),
            visible_sheets=visible_sheets,
            hidden_sheets=hidden_sheets,
            hidden_reference_sheets=hidden_reference_sheets,
            visible_rows_preview={sheet_name: [] for sheet_name in visible_sheets},
            hidden_rows_preview={sheet_name: [] for sheet_name in hidden_sheets},
            metrics=metrics,
        )

    def _load_openpyxl_snapshot(self, file_path: Path) -> WorkbookSnapshot:
        workbook = load_workbook(file_path, data_only=False, read_only=True)

        visible_sheets: list[str] = []
        hidden_sheets: list[str] = []
        visible_rows_preview: dict[str, list[list[Any]]] = {}
        hidden_rows_preview: dict[str, list[list[Any]]] = {}

        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            state = getattr(sheet, "sheet_state", "visible")
            preview = self._sheet_preview(sheet)
            if state == "visible":
                visible_sheets.append(sheet_name)
                visible_rows_preview[sheet_name] = preview
            else:
                hidden_sheets.append(sheet_name)
                hidden_rows_preview[sheet_name] = preview

        hidden_reference_sheets = {
            sheet_name: self.find_sheet_name(workbook.sheetnames, sheet_name) is not None
            for sheet_name in HIDDEN_REFERENCE_SHEETS
        }

        metrics = {
            "sheet_count": len(workbook.sheetnames),
            "visible_sheet_count": len(visible_sheets),
            "hidden_sheet_count": len(hidden_sheets),
            "file_size_kb": round(file_path.stat().st_size / 1024, 2),
            "has_plano_de_contas": self.find_sheet_name(workbook.sheetnames, "PLANO_CONTAS") is not None,
            "has_contas_ignoradas": self.find_sheet_name(workbook.sheetnames, "CONTAS_IGNORADAS") is not None,
        }

        snapshot = WorkbookSnapshot(
            file_name=file_path.name,
            file_path=str(file_path),
            visible_sheets=visible_sheets,
            hidden_sheets=hidden_sheets,
            hidden_reference_sheets=hidden_reference_sheets,
            visible_rows_preview=visible_rows_preview,
            hidden_rows_preview=hidden_rows_preview,
            metrics=metrics,
        )
        workbook.close()
        return snapshot

    def extract_accounts(self, file_path: str | Path, only_sheets: list[str] | None = None) -> list[dict[str, Any]]:
        workbook = load_workbook(file_path, data_only=True, read_only=True)
        accounts: list[dict[str, Any]] = []
        sheet_names = only_sheets or workbook.sheetnames
        for sheet_name in sheet_names:
            if sheet_name not in workbook.sheetnames:
                continue
            sheet = workbook[sheet_name]
            if getattr(sheet, "sheet_state", "visible") != "visible" and only_sheets is None:
                continue
            accounts.extend(self._extract_accounts_from_sheet(sheet, sheet_name))
        workbook.close()
        return self._dedupe_accounts(accounts)

    def extract_reference_accounts(self, file_path: str | Path) -> dict[str, list[dict[str, Any]]]:
        workbook = load_workbook(file_path, data_only=True, read_only=True)
        result = {"plano_de_contas": [], "contas_ignoradas": []}
        for sheet_name in workbook.sheetnames:
            canonical = self.canonical_key_for_sheet(sheet_name)
            if canonical == "PLANO_CONTAS":
                result["plano_de_contas"].extend(self._extract_accounts_from_sheet(workbook[sheet_name], sheet_name))
            if canonical == "CONTAS_IGNORADAS":
                result["contas_ignoradas"].extend(self._extract_accounts_from_sheet(workbook[sheet_name], sheet_name))
        workbook.close()
        result["plano_de_contas"] = self._dedupe_accounts(result["plano_de_contas"])
        result["contas_ignoradas"] = self._dedupe_accounts(result["contas_ignoradas"])
        return result

    def diagnose_workbook(self, file_path: str | Path) -> dict[str, Any]:
        workbook = load_workbook(file_path, data_only=False, read_only=True, keep_vba=True)
        sheets = []
        scope_counts = {"current": 0, "auxiliary": 0, "future": 0, "out_of_scope": 0}
        for order, sheet_name in enumerate(workbook.sheetnames, start=1):
            sheet = workbook[sheet_name]
            canonical = self.canonical_key_for_sheet(sheet_name)
            catalog = WORKBOOK_SHEET_CATALOG.get(canonical or "", {})
            scope = catalog.get("scope", "out_of_scope")
            scope_counts[scope] = scope_counts.get(scope, 0) + 1
            sheets.append({
                "order": order,
                "sheet_name": sheet_name,
                "canonical_key": canonical,
                "canonical_display_name": catalog.get("display_name"),
                "state": getattr(sheet, "sheet_state", "visible"),
                "scope": scope,
                "description": catalog.get("description", "Fora do escopo atual do motor."),
                "max_row": sheet.max_row,
                "max_column": sheet.max_column,
            })
        workbook.close()
        return {
            "file_name": Path(file_path).name,
            "sheet_count": len(sheets),
            "scope_counts": scope_counts,
            "sheets": sheets,
            "current_scope": [item for item in sheets if item["scope"] == "current"],
            "auxiliary": [item for item in sheets if item["scope"] == "auxiliary"],
            "future": [item for item in sheets if item["scope"] == "future"],
            "out_of_scope": [item for item in sheets if item["scope"] == "out_of_scope"],
        }

    def load_sheet_model(self, file_path: str | Path, sheet_name: str) -> dict[str, Any]:
        cache_key = self._cache_key(file_path, sheet_name)
        with self._cache_lock:
            cached = self._model_cache.get(cache_key)
            if cached is not None:
                return deepcopy(cached)
        workbook = load_workbook(file_path, data_only=False, read_only=True)
        values_workbook = load_workbook(file_path, data_only=True, read_only=True)
        try:
            model = self.load_sheet_model_from_workbook(workbook, sheet_name, values_workbook=values_workbook)
            with self._cache_lock:
                self._model_cache[cache_key] = deepcopy(model)
            return model
        finally:
            workbook.close()
            values_workbook.close()

    def load_sheet_model_for_viewer(self, file_path: str | Path, sheet_name: str, max_columns: int | None = None) -> dict[str, Any]:
        cache_key = (*self._cache_key(file_path, sheet_name), max_columns)
        with self._cache_lock:
            cached = self._viewer_cache.get(cache_key)
            if cached is not None:
                return deepcopy(cached)
        workbook = load_workbook(file_path, data_only=True, read_only=True, keep_vba=False)
        try:
            matched = self.find_sheet_name(workbook.sheetnames, sheet_name)
            if not matched:
                return {"sheet_name": sheet_name, "exists": False, "rows": [], "max_row": 0, "max_column": 0}
            sheet = workbook[matched]
            rows: list[list[dict[str, Any]]] = []
            max_row = min(sheet.max_row or 0, self.VIEWER_MAX_ROWS)
            max_col = min(sheet.max_column or 0, max_columns or self.VIEWER_MAX_COLS)
            for row_index, row in enumerate(sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col), start=1):
                row_payload = []
                for col_index, cell in enumerate(row, start=1):
                    address = getattr(cell, "coordinate", f"{self._column_name(col_index)}{row_index}")
                    row_payload.append({
                        "address": address,
                        "value": self._clean_value(getattr(cell, "value", None)),
                        "formula": False,
                        "formula_text": None,
                        "formula_display": "viewer_value",
                        "number_format": getattr(cell, "number_format", "General"),
                        "style": {"bold": self._cell_bold(cell), "fill": self._cell_fill(cell)},
                        "origin": "base",
                    })
                rows.append(row_payload)
            model = {
                "sheet_name": matched,
                "exists": True,
                "rows": rows,
                "max_row": sheet.max_row,
                "max_column": sheet.max_column,
            }
            with self._cache_lock:
                self._viewer_cache[cache_key] = deepcopy(model)
            return model
        finally:
            workbook.close()

    @staticmethod
    def _cache_key(file_path: str | Path, sheet_name: str) -> tuple[str, int, int, str]:
        path = Path(file_path).resolve()
        stat = path.stat()
        return (
            str(path),
            stat.st_mtime_ns,
            stat.st_size,
            WorkbookLoader._normalize_sheet_name(sheet_name),
        )

    def load_sheet_summary_from_workbook(self, workbook, sheet_name: str) -> dict[str, Any]:
        matched = self.find_sheet_name(workbook.sheetnames, sheet_name)
        if not matched:
            return {"sheet_name": sheet_name, "exists": False, "rows": [], "max_row": 0, "max_column": 0}
        sheet = workbook[matched]
        return {
            "sheet_name": matched,
            "exists": True,
            "rows": [],
            "max_row": sheet.max_row or 0,
            "max_column": sheet.max_column or 0,
        }

    def load_sheet_summaries_fast(self, file_path: str | Path, sheet_names: list[str]) -> dict[str, dict[str, Any]]:
        workbook_sheets = self._xlsx_sheet_dimensions(Path(file_path))
        names = list(workbook_sheets.keys())
        summaries: dict[str, dict[str, Any]] = {}
        for sheet_name in sheet_names:
            matched = self.find_sheet_name(names, sheet_name)
            if not matched:
                summaries[sheet_name] = {"sheet_name": sheet_name, "exists": False, "rows": [], "max_row": 0, "max_column": 0}
                continue
            dimensions = workbook_sheets.get(matched) or {}
            summaries[sheet_name] = {
                "sheet_name": matched,
                "exists": True,
                "rows": [],
                "max_row": dimensions.get("max_row", 0),
                "max_column": dimensions.get("max_column", 0),
            }
        return summaries

    def _xlsx_sheet_dimensions(self, file_path: Path) -> dict[str, dict[str, int]]:
        with ZipFile(file_path) as archive:
            workbook_root = ET.fromstring(archive.read("xl/workbook.xml"))
            rels_root = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))

            rels = {
                node.attrib.get("Id"): node.attrib.get("Target", "")
                for node in rels_root
                if node.attrib.get("Id")
            }
            namespaces = {
                "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
                "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
            }
            result: dict[str, dict[str, int]] = {}
            for node in workbook_root.findall("main:sheets/main:sheet", namespaces):
                name = node.attrib.get("name")
                rel_id = node.attrib.get(f"{{{namespaces['rel']}}}id")
                target = rels.get(rel_id or "")
                if not name or not target:
                    continue
                worksheet_path = "xl/" + target.lstrip("/")
                if worksheet_path.startswith("xl/../"):
                    worksheet_path = worksheet_path.replace("xl/../", "", 1)
                if worksheet_path not in archive.namelist():
                    continue
                result[name] = self._worksheet_dimension(archive.read(worksheet_path))
            return result

    def _worksheet_dimension(self, xml_payload: bytes) -> dict[str, int]:
        root = ET.fromstring(xml_payload)
        ns = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        dimension = root.find("main:dimension", ns)
        if dimension is not None:
            ref = dimension.attrib.get("ref", "")
            parsed = self._dimension_ref_size(ref)
            if parsed:
                return parsed
        max_row = 0
        max_column = 0
        for row in root.findall("main:sheetData/main:row", ns):
            row_number = int(row.attrib.get("r") or 0)
            max_row = max(max_row, row_number)
            for cell in row.findall("main:c", ns):
                ref = cell.attrib.get("r", "")
                column = "".join(char for char in ref if char.isalpha())
                if column:
                    max_column = max(max_column, self._column_index(column))
        return {"max_row": max_row, "max_column": max_column}

    def _dimension_ref_size(self, ref: str) -> dict[str, int] | None:
        if not ref:
            return None
        end_ref = ref.split(":")[-1]
        column = "".join(char for char in end_ref if char.isalpha())
        row = "".join(char for char in end_ref if char.isdigit())
        if not column or not row:
            return None
        return {"max_row": int(row), "max_column": self._column_index(column)}

    def load_sheet_model_from_workbook(self, workbook, sheet_name: str, values_workbook=None) -> dict[str, Any]:
        matched = self.find_sheet_name(workbook.sheetnames, sheet_name)
        if not matched:
            return {"sheet_name": sheet_name, "exists": False, "rows": [], "max_row": 0, "max_column": 0}
        sheet = workbook[matched]
        values_sheet = None
        if values_workbook is not None:
            values_matched = self.find_sheet_name(values_workbook.sheetnames, sheet_name)
            if values_matched:
                values_sheet = values_workbook[values_matched]
        rows: list[list[dict[str, Any]]] = []
        max_row = min(sheet.max_row or 0, self.VIEWER_MAX_ROWS)
        max_col = min(sheet.max_column or 0, self.VIEWER_MAX_COLS)
        value_rows = values_sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col) if values_sheet is not None else None
        for row_index, row in enumerate(sheet.iter_rows(min_row=1, max_row=max_row, max_col=max_col), start=1):
            value_row = next(value_rows, None) if value_rows is not None else None
            row_payload = []
            for col_index, cell in enumerate(row, start=1):
                fill = self._cell_fill(cell)
                formula_value = getattr(cell, "value", None)
                is_formula = isinstance(formula_value, str) and formula_value.startswith("=")
                display_value = formula_value
                if value_row is not None and col_index <= len(value_row):
                    display_value = getattr(value_row[col_index - 1], "value", None)
                if is_formula and display_value == formula_value:
                    display_value = None
                address = getattr(cell, "coordinate", f"{self._column_name(col_index)}{row_index}")
                row_payload.append({
                    "address": address,
                    "value": self._clean_value(display_value),
                    "formula": is_formula,
                    "formula_text": formula_value if is_formula else None,
                    "formula_display": "cached_value" if is_formula and display_value is not None else "blank",
                    "number_format": getattr(cell, "number_format", "General"),
                    "style": {"bold": self._cell_bold(cell), "fill": fill},
                    "origin": "base",
                })
            rows.append(row_payload)
        payload = {
            "sheet_name": matched,
            "exists": True,
            "rows": rows,
            "max_row": sheet.max_row,
            "max_column": sheet.max_column,
        }
        return payload

    @staticmethod
    def find_sheet_name(sheet_names: list[str], desired: str) -> str | None:
        desired_norm = WorkbookLoader._normalize_sheet_name(desired)
        for name in sheet_names:
            if WorkbookLoader._normalize_sheet_name(name) == desired_norm:
                return name
        desired_set = WorkbookLoader.aliases_for(desired)
        for name in sheet_names:
            if WorkbookLoader._normalize_sheet_name(name) in desired_set:
                return name
        return None

    @staticmethod
    def canonical_key_for_sheet(sheet_name: str) -> str | None:
        normalized = WorkbookLoader._normalize_sheet_name(sheet_name)
        for key, payload in WORKBOOK_SHEET_CATALOG.items():
            for alias in payload.get("aliases", []):
                if WorkbookLoader._normalize_sheet_name(alias) == normalized:
                    return key
        return None

    @staticmethod
    def aliases_for(desired: str) -> set[str]:
        normalized = WorkbookLoader._normalize_sheet_name(desired)
        aliases = {normalized}
        for key, payload in WORKBOOK_SHEET_CATALOG.items():
            keys = {WorkbookLoader._normalize_sheet_name(key), WorkbookLoader._normalize_sheet_name(payload["display_name"])}
            keys.update(WorkbookLoader._normalize_sheet_name(alias) for alias in payload.get("aliases", []))
            if normalized in keys:
                aliases.update(keys)
                break
        return aliases

    def _sheet_preview(self, sheet) -> list[list[Any]]:
        preview: list[list[Any]] = []
        for row in sheet.iter_rows(min_row=1, max_row=self.PREVIEW_MAX_ROWS, max_col=self.PREVIEW_MAX_COLS, values_only=True):
            values = []
            for cell in row:
                if cell is None:
                    values.append("")
                else:
                    values.append(self._clean_value(cell))
            preview.append(values)
        return preview

    def _extract_accounts_from_sheet(self, sheet, sheet_name: str) -> list[dict[str, Any]]:
        accounts: list[dict[str, Any]] = []
        headers = self._find_header_indexes(sheet)
        for index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            if headers and index <= headers["row_number"]:
                continue
            values = list(row or [])
            account_idx = headers.get("account_idx") if headers and headers.get("account_idx") is not None else self._find_account_index(values)
            if account_idx is None:
                continue
            if account_idx >= len(values):
                continue
            account = self._normalize_account(values[account_idx])
            if not account:
                continue
            description = self._find_description(values, account_idx, headers.get("description_idx") if headers else None)
            balance = self._find_balance(values, headers.get("balance_idx") if headers else None)
            account_type = self._find_account_type(values, headers.get("type_idx") if headers else None)
            accounts.append({
                "account": account,
                "description": description,
                "balance": balance,
                "account_type": account_type,
                "is_analytic": account_type == "A",
                "sheet_name": sheet_name,
                "row_number": index,
                "raw": [self._clean_value(value) for value in values[:20]],
            })
        return accounts

    def _find_header_indexes(self, sheet) -> dict[str, int | None] | None:
        best: dict[str, int | None] | None = None
        best_score = 0
        for row_number, row in enumerate(sheet.iter_rows(min_row=1, max_row=self.HEADER_SCAN_ROWS, values_only=True), start=1):
            values = list(row or [])
            header_map: dict[str, int | None] = {
                "row_number": row_number,
                "account_idx": None,
                "description_idx": None,
                "balance_idx": None,
                "type_idx": None,
            }
            for index, value in enumerate(values):
                label = self._normalize_header(value)
                if not label:
                    continue
                if header_map["account_idx"] is None and label in {"conta", "conta contabil", "conta contábil", "cosif"}:
                    header_map["account_idx"] = index
                if header_map["description_idx"] is None and label in {"descricao", "descrição", "desc", "nome", "historico", "histórico"}:
                    header_map["description_idx"] = index
                if header_map["balance_idx"] is None and label in {"saldo atual", "saldo", "valor saldo atual", "saldo final"}:
                    header_map["balance_idx"] = index
                if header_map["type_idx"] is None and label in {"tipo de conta", "tipo conta", "tipo", "ident grau c contabil", "ident grau c contábil"}:
                    header_map["type_idx"] = index
            score = sum(1 for key in ("account_idx", "description_idx", "balance_idx", "type_idx") if header_map[key] is not None)
            if header_map["account_idx"] is not None and header_map["description_idx"] is not None and score > best_score:
                best = header_map
                best_score = score
        return best

    def _find_account_index(self, values: list[Any]) -> int | None:
        if len(values) > 2 and self._normalize_account(values[2]):
            return 2
        for index, value in enumerate(values[:10]):
            normalized = self._normalize_account(value)
            if normalized:
                return index
        return None

    def _find_account_type(self, values: list[Any], type_idx: int | None = None) -> str:
        index = type_idx if type_idx is not None else 11
        if len(values) <= index:
            return ""
        text = str(values[index] or "").strip().upper()
        if text in {"A", "ANALITICA", "ANALÍTICA"}:
            return "A"
        if text in {"S", "SINTETICA", "SINTÉTICA"}:
            return "S"
        return text

    def _find_description(self, values: list[Any], account_idx: int, description_idx: int | None = None) -> str:
        if description_idx is not None and description_idx < len(values):
            value = values[description_idx]
            if value is not None and str(value).strip():
                return str(value).strip()
        for value in values[account_idx + 1: account_idx + 6]:
            if isinstance(value, str) and value.strip() and not self._normalize_account(value):
                return value.strip()
        return ""

    def _find_balance(self, values: list[Any], balance_idx: int | None = None) -> float:
        if balance_idx is not None and balance_idx < len(values):
            value = values[balance_idx]
            if isinstance(value, int | float):
                return float(value)
        numeric_values = [value for value in values if isinstance(value, int | float)]
        return float(numeric_values[-1]) if numeric_values else 0.0

    @staticmethod
    def _normalize_account(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        text = str(value).strip()
        digits = re.sub(r"\D", "", text)
        if len(digits) < WorkbookLoader.MIN_ACCOUNT_DIGITS or len(digits) > WorkbookLoader.MAX_ACCOUNT_DIGITS:
            return ""
        return digits

    @staticmethod
    def _normalize_sheet_name(value: str) -> str:
        normalized = str(value or "").strip().lower()
        replacements = {
            "ç": "c",
            "ã": "a",
            "á": "a",
            "à": "a",
            "â": "a",
            "é": "e",
            "ê": "e",
            "í": "i",
            "ó": "o",
            "ô": "o",
            "õ": "o",
            "ú": "u",
        }
        for old, new in replacements.items():
            normalized = normalized.replace(old, new)
        normalized = normalized.replace("/", " ").replace("-", " ").replace("_", " ")
        return " ".join(normalized.split())

    @staticmethod
    def _normalize_header(value: Any) -> str:
        return WorkbookLoader._normalize_sheet_name(str(value or ""))

    @staticmethod
    def _clean_value(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool | int | float | str):
            return value
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, datetime):
            return value.isoformat(sep=" ", timespec="seconds")
        if isinstance(value, date | time):
            return value.isoformat()
        return str(value)

    @staticmethod
    def _cell_fill(cell) -> str | None:
        try:
            return cell.fill.fgColor.rgb if cell.fill and cell.fill.fgColor and cell.fill.fgColor.type == "rgb" else None
        except AttributeError:
            return None

    @staticmethod
    def _cell_bold(cell) -> bool:
        try:
            return bool(cell.font and cell.font.bold)
        except AttributeError:
            return False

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

    def _dedupe_accounts(self, accounts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        result: list[dict[str, Any]] = []
        for account in accounts:
            key = account["account"]
            if key in seen:
                continue
            seen.add(key)
            result.append(account)
        return result
