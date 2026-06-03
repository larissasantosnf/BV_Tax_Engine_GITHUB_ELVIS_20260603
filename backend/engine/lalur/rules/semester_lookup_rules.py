from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from engines.balancete_sheet_engine import Engine as BalanceteSheetEngine

from core.workbook_loader import WorkbookLoader


class SemesterLookupService:
    family = "busca_semestre"

    def __init__(
        self,
        semester: str,
        base_file: str | Path,
        balancete_file: str | Path,
        session: dict[str, Any],
        loader: WorkbookLoader,
        active_semester: str,
        simulate_active: bool = True,
    ) -> None:
        self.semester = semester
        self.base_file = base_file
        self.balancete_file = balancete_file
        self.session = session
        self.loader = loader
        self.active_semester = active_semester
        self.simulate_active = simulate_active
        self._lookups_by_col: dict[tuple[int, int], dict[str, Any]] = {}

    def lookup(self, account: Any, return_col: int, start_col: int = 3) -> Any:
        lookup_key = (start_col, return_col)
        lookup = self._lookups_by_col.get(lookup_key)
        if lookup is None:
            lookup = self._build_lookup(return_col, start_col=start_col)
            self._lookups_by_col[lookup_key] = lookup
        return lookup.get(self.account_key(account), 0)

    def _build_lookup(self, return_col: int, start_col: int = 3) -> dict[str, Any]:
        if not self.simulate_active:
            return self._build_live_lookup(return_col, start_col=start_col)
        model = self.loader.load_sheet_model(self.base_file, self.semester)
        if self.simulate_active and self.semester == self.active_semester:
            model = BalanceteSheetEngine(self.semester).simulate(
                base_file=self.base_file,
                balancete_file=self.balancete_file,
                treatments=[],
                session={**self.session, "_sheet_models": {self.semester: model}, "_include_rows": True},
            )
        target_index = start_col + return_col - 1
        lookup: dict[str, Any] = {}
        for row in model.get("rows", []):
            if len(row) < target_index:
                continue
            account = self.account_key(row[start_col - 1].get("value"))
            if account:
                lookup[account] = row[target_index - 1].get("value")
        return lookup

    def _build_live_lookup(self, return_col: int, start_col: int = 3) -> dict[str, Any]:
        target_index = start_col + return_col - 1
        workbook = load_workbook(self.base_file, data_only=True, read_only=True, keep_vba=False)
        try:
            matched = WorkbookLoader.find_sheet_name(workbook.sheetnames, self.semester)
            if not matched:
                return {}
            sheet = workbook[matched]
            lookup: dict[str, Any] = {}
            for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row, max_col=target_index, values_only=True):
                if len(row) < target_index:
                    continue
                account = self.account_key(row[start_col - 1])
                if account:
                    lookup[account] = row[target_index - 1]
            return lookup
        finally:
            workbook.close()

    @staticmethod
    def account_key(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return str(value).strip()
