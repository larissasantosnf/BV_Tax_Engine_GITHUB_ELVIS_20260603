from __future__ import annotations

from typing import Any


class LalurPeriodService:
    family = "parametros_periodo"

    def __init__(self, context: Any) -> None:
        self.context = context

    def apply(self, rows: list[list[dict[str, Any]]]) -> dict[str, Any]:
        closing = self.context.closing_date
        year = closing.year
        previous_year = year - 1
        semester = "01" if closing.month <= 6 else "02"

        self.context.set_cell(rows, "G8", closing)
        self.context.set_cell(rows, "G9", previous_year, formula_text="=G10-1")
        self.context.set_cell(rows, "G10", year, formula_text="=YEAR(G8)")
        self.context.set_cell(rows, "G11", semester, formula_text='=TEXT(ROUNDUP(MONTH(G8)/6,0),"00")')

        return {
            "closing_date": closing.isoformat(),
            "previous_year": previous_year,
            "year": year,
            "semester": semester,
        }

