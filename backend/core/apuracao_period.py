from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from core.workbook_loader import WorkbookLoader


ROLLFORWARD_NEW_MONTH = "ROLLFORWARD_NEW_MONTH"
REPROCESS_SAME_MONTH = "REPROCESS_SAME_MONTH"
INVALID_BACKWARD_PERIOD = "INVALID_BACKWARD_PERIOD"
PERIOD_MISMATCH_REQUIRES_CONFIRMATION = "PERIOD_MISMATCH_REQUIRES_CONFIRMATION"


@dataclass(frozen=True)
class SelectedMonthContext:
    official_month: int
    official_year: int
    official_closing_date: str
    active_semester: str
    active_sheet: str
    inactive_sheet: str
    execution_mode: str
    expected_period_cells: dict[str, Any]
    base_period: dict[str, Any] = field(default_factory=dict)
    period_alerts: list[str] = field(default_factory=list)
    write_validated_released: bool = False
    formulas_replaced_by_values: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "official_month": self.official_month,
            "official_year": self.official_year,
            "official_closing_date": self.official_closing_date,
            "active_semester": self.active_semester,
            "active_sheet": self.active_sheet,
            "inactive_sheet": self.inactive_sheet,
            "execution_mode": self.execution_mode,
            "expected_period_cells": self.expected_period_cells,
            "base_period": self.base_period,
            "period_alerts": self.period_alerts,
            "write_validated_released": self.write_validated_released,
            "formulas_replaced_by_values": self.formulas_replaced_by_values,
        }


class ApuracaoPeriodService:
    def build(
        self,
        month: int | str | None,
        year: int | str | None,
        base_file: str | Path | None = None,
        base_workbook_info: dict[str, Any] | None = None,
    ) -> SelectedMonthContext:
        official_month = self._coerce_month(month)
        official_year = self._coerce_year(year)
        active_semester = "01" if official_month <= 6 else "02"
        inactive_sheet = "02" if active_semester == "01" else "01"
        closing_date = date(
            official_year,
            official_month,
            monthrange(official_year, official_month)[1],
        )
        expected_cells = {
            "LALUR!G8": closing_date.isoformat(),
            "LALUR!G10": official_year,
            "LALUR!G9": official_year - 1,
            "LALUR!G11": active_semester,
            "formulas": {
                "LALUR!G10": "=YEAR(G8)",
                "LALUR!G9": "=G10-1",
                "LALUR!G11": '=TEXT(ROUNDUP(MONTH(G8)/6,0),"00")',
            },
        }

        alerts: list[str] = []
        base_period = self._base_period(base_file, base_workbook_info)
        execution_mode = self._execution_mode(
            official_month=official_month,
            official_year=official_year,
            active_semester=active_semester,
            base_period=base_period,
            alerts=alerts,
        )

        return SelectedMonthContext(
            official_month=official_month,
            official_year=official_year,
            official_closing_date=closing_date.isoformat(),
            active_semester=active_semester,
            active_sheet=active_semester,
            inactive_sheet=inactive_sheet,
            execution_mode=execution_mode,
            expected_period_cells=expected_cells,
            base_period=base_period,
            period_alerts=alerts,
        )

    @staticmethod
    def _coerce_month(value: int | str | None) -> int:
        month = int(value or 1)
        if month < 1 or month > 12:
            raise ValueError("Mes de apuracao deve estar entre 1 e 12.")
        return month

    @staticmethod
    def _coerce_year(value: int | str | None) -> int:
        year = int(value or datetime.now().year)
        if year < 1900 or year > 9999:
            raise ValueError("Ano de apuracao invalido.")
        return year

    def _base_period(self, base_file: str | Path | None, base_workbook_info: dict[str, Any] | None) -> dict[str, Any]:
        if base_workbook_info and base_workbook_info.get("period"):
            return dict(base_workbook_info["period"])
        if not base_file:
            return {"available": False, "reason": "base_file_not_available"}

        path = Path(base_file)
        if not path.exists():
            return {"available": False, "reason": "base_file_not_found", "file": str(path)}

        workbook = load_workbook(path, data_only=True, read_only=True, keep_vba=path.suffix.lower() == ".xlsm")
        try:
            sheet_name = WorkbookLoader.find_sheet_name(workbook.sheetnames, "LALUR")
            if not sheet_name:
                return {"available": False, "reason": "lalur_sheet_not_found", "file": str(path)}
            sheet = workbook[sheet_name]
            g8 = sheet["G8"].value
            g10 = sheet["G10"].value
            g11 = sheet["G11"].value
            parsed = self._parse_date(g8)
            if not parsed:
                return {
                    "available": False,
                    "reason": "lalur_g8_not_parseable",
                    "file": str(path),
                    "raw": {"LALUR!G8": self._clean(g8), "LALUR!G10": self._clean(g10), "LALUR!G11": self._clean(g11)},
                }
            semester = "01" if parsed.month <= 6 else "02"
            return {
                "available": True,
                "source": "LALUR!G8",
                "file": str(path),
                "month": parsed.month,
                "year": parsed.year,
                "closing_date": parsed.isoformat(),
                "semester": semester,
                "raw": {"LALUR!G8": self._clean(g8), "LALUR!G10": self._clean(g10), "LALUR!G11": self._clean(g11)},
            }
        finally:
            workbook.close()

    @staticmethod
    def _execution_mode(
        official_month: int,
        official_year: int,
        active_semester: str,
        base_period: dict[str, Any],
        alerts: list[str],
    ) -> str:
        if not base_period.get("available"):
            alerts.append("Periodo da planilha base nao identificado; confirmar modo antes de materializar export.")
            return PERIOD_MISMATCH_REQUIRES_CONFIRMATION

        base_key = (int(base_period["year"]), int(base_period["month"]))
        official_key = (official_year, official_month)
        if base_period.get("semester") and str(base_period["semester"]).zfill(2) != ("01" if int(base_period["month"]) <= 6 else "02"):
            alerts.append("Semestre da base diverge do mes detectado em LALUR!G8.")
            return PERIOD_MISMATCH_REQUIRES_CONFIRMATION
        if base_key > official_key:
            alerts.append("Mes selecionado e anterior ao periodo da planilha base.")
            return INVALID_BACKWARD_PERIOD
        if base_key == official_key:
            return REPROCESS_SAME_MONTH
        if active_semester not in {"01", "02"}:
            alerts.append("Semestre ativo invalido.")
            return PERIOD_MISMATCH_REQUIRES_CONFIRMATION
        return ROLLFORWARD_NEW_MONTH

    @staticmethod
    def _parse_date(value: Any) -> date | None:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            text = value.strip()
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
                try:
                    return datetime.strptime(text, fmt).date()
                except ValueError:
                    continue
        return None

    @staticmethod
    def _clean(value: Any) -> Any:
        if isinstance(value, datetime):
            return value.isoformat(sep=" ", timespec="seconds")
        if isinstance(value, date):
            return value.isoformat()
        return WorkbookLoader._clean_value(value)
