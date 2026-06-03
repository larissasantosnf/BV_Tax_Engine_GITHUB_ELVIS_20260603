from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import re
import shutil
import time
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from core.workbook_loader import WorkbookLoader


AUDITED_SHEETS = ["01", "02", "LAIR", "Lead", "LALUR"]

RELEVANT_REGIONS = {
    "01": [
        {"name": "balancete_colunas_motor", "rows": (1, 200), "cols": (1, 26)},
        {"name": "lookup_semestre", "rows": (1, 500), "cols": (3, 23)},
    ],
    "02": [
        {"name": "balancete_colunas_motor", "rows": (1, 200), "cols": (1, 27)},
        {"name": "lookup_semestre", "rows": (1, 500), "cols": (3, 23)},
    ],
    "LAIR": [
        {"name": "resultado_lair", "rows": (1, 30), "cols": (1, 9)},
    ],
    "Lead": [
        {"name": "blocos_contas_check", "rows": (1, 260), "cols": (1, 10)},
    ],
    "LALUR": [
        {"name": "parametros_periodo", "rows": (8, 17), "cols": (1, 14)},
        {"name": "adicoes_permanentes", "rows": (13, 147), "cols": (1, 14)},
        {"name": "exclusoes_permanentes", "rows": (151, 225), "cols": (1, 14)},
        {"name": "temporarias_inicio", "rows": (234, 330), "cols": (1, 14)},
        {"name": "pdd_checks", "rows": (597, 607), "cols": (1, 14)},
        {"name": "valor_justo_mtm", "rows": (1775, 1806), "cols": (1, 14)},
        {"name": "fechamento_lalur", "rows": (2259, 2303), "cols": (1, 14)},
    ],
}


class AuditTimeout(Exception):
    pass


class IntegratedAuditRunner:
    def __init__(
        self,
        base_file: str | Path,
        exports_dir: str | Path,
        audited_sheets: list[str] | None = None,
        timeout_seconds: float = 45.0,
    ) -> None:
        self.base_file = Path(base_file)
        self.exports_dir = Path(exports_dir)
        self.audited_sheets = audited_sheets or AUDITED_SHEETS
        self.timeout_seconds = timeout_seconds
        self.started_at = 0.0

    def run(self) -> dict[str, Any]:
        self.started_at = time.monotonic()
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        exported_file = self.exports_dir / f"integrated_light_audit_export_{timestamp}{self.base_file.suffix}"
        report_file = self.exports_dir / f"integrated_light_audit_report_{timestamp}.json"

        report: dict[str, Any] = {
            "mode": "integrated_light_audit_only",
            "source_file": str(self.base_file),
            "exported_file": str(exported_file),
            "report_file": str(report_file),
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "audited_sheets": self.audited_sheets,
            "contract": "LER -> DETECTAR MUDANCA -> PRESERVAR -> REPORTAR -> EXPORTAR",
            "execution_policy": {
                "full_workbook_scan": False,
                "heavy_openpyxl_scan": False,
                "deep_scan": "sob_demanda",
                "timeout_seconds": self.timeout_seconds,
            },
            "audit_scope_note": (
                "Auditoria completa célula a célula não executada por peso. "
                "Auditoria leve executada por metadados XML, regiões relevantes e amostras controladas."
            ),
        }

        try:
            profiles = self._read_light_profiles(self.base_file)
            shutil.copy2(self.base_file, exported_file)
            exported_profiles = self._read_light_profiles(exported_file)
            export_validation = self._validate_export(profiles, exported_profiles, exported_file)
            sheet_reports = {name: self._sheet_report(name, profiles.get(name, {})) for name in self.audited_sheets}
            report.update({
                "sheet_reports": sheet_reports,
                "dependency_trace": self._dependency_trace(profiles),
                "export_validation": export_validation,
                "summary": self._summary(sheet_reports, export_validation),
                "status": "completed",
            })
        except AuditTimeout as exc:
            report.update({
                "status": "timeout",
                "timeout_stage": str(exc),
                "sheet_reports": report.get("sheet_reports", {}),
                "summary": {"completed": False, "reason": "timeout"},
            })

        report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    def _read_light_profiles(self, workbook_path: Path) -> dict[str, dict[str, Any]]:
        self._check_timeout("open_zip")
        with ZipFile(workbook_path) as archive:
            sheet_paths = self._sheet_paths(archive)
            profiles: dict[str, dict[str, Any]] = {}
            for requested_name in self.audited_sheets:
                self._check_timeout(f"profile:{requested_name}")
                matched_name = WorkbookLoader.find_sheet_name(list(sheet_paths), requested_name)
                if not matched_name:
                    profiles[requested_name] = {"exists": False, "requested_sheet": requested_name}
                    continue
                xml_path = sheet_paths[matched_name]
                profile = self._parse_sheet_xml(archive, xml_path, requested_name, matched_name)
                profiles[requested_name] = profile
            return profiles

    def _sheet_paths(self, archive: ZipFile) -> dict[str, str]:
        workbook_root = ET.fromstring(archive.read("xl/workbook.xml"))
        rels_root = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        ns = {
            "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
            "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
            "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
        }
        rel_targets = {}
        for rel in rels_root.findall("pkg:Relationship", ns):
            target = rel.attrib.get("Target", "")
            if not target.endswith(".xml"):
                continue
            if target.startswith("/"):
                normalized_target = target.lstrip("/")
            elif target.startswith("xl/"):
                normalized_target = target
            else:
                normalized_target = "xl/" + target
            rel_targets[rel.attrib["Id"]] = normalized_target
        result = {}
        for sheet in workbook_root.findall("main:sheets/main:sheet", ns):
            name = sheet.attrib.get("name", "")
            rel_id = sheet.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            target = rel_targets.get(rel_id or "")
            if name and target:
                result[name] = posixpath.normpath(target)
        return result

    def _parse_sheet_xml(self, archive: ZipFile, xml_path: str, requested_name: str, sheet_name: str) -> dict[str, Any]:
        regions = RELEVANT_REGIONS.get(requested_name, [])
        formula_count = 0
        filled_count = 0
        merge_count = 0
        max_row = 0
        max_col = 0
        formula_functions: dict[str, int] = {}
        dependencies: set[str] = set()
        formula_samples: dict[str, str] = {}
        style_samples: dict[str, str] = {}
        region_summaries = {
            region["name"]: {
                "name": region["name"],
                "rows": region["rows"],
                "cols": region["cols"],
                "filled_cells": 0,
                "formula_cells": 0,
                "sample_cells": {},
            }
            for region in regions
        }

        with archive.open(xml_path) as handle:
            context = ET.iterparse(handle, events=("start", "end"))
            for event, elem in context:
                tag = self._strip_ns(elem.tag)
                if event == "start" and tag == "dimension":
                    max_row, max_col = self._dimension_size(elem.attrib.get("ref", ""))
                if event == "end" and tag == "mergeCell":
                    merge_count += 1
                if event == "end" and tag == "c":
                    address = elem.attrib.get("r", "")
                    row, col = self._split_cell(address)
                    if row:
                        max_row = max(max_row, row)
                        max_col = max(max_col, col)
                    has_formula = elem.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}f") is not None
                    has_value = (
                        has_formula
                        or elem.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v") is not None
                        or elem.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}is") is not None
                    )
                    if has_value:
                        filled_count += 1
                    if has_formula:
                        formula_count += 1
                        formula_text = elem.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}f").text or ""
                        formula_samples.setdefault(address, "=" + formula_text)
                        if len(formula_samples) > 500:
                            formula_samples.pop(next(iter(formula_samples)))
                        for fn in re.findall(r"\b([A-Z][A-Z0-9\.]*)\s*\(", formula_text.upper()):
                            formula_functions[fn] = formula_functions.get(fn, 0) + 1
                        dependencies.update(self._extract_dependencies_from_formula(formula_text))
                    if address and len(style_samples) < 300:
                        style_samples[address] = elem.attrib.get("s", "0")
                    self._update_region_summaries(region_summaries, row, col, address, has_value, has_formula)
                    if filled_count % 5000 == 0:
                        self._check_timeout(f"parse:{requested_name}")
                    elem.clear()

        signature_payload = json.dumps({
            "sheet": sheet_name,
            "max_row": max_row,
            "max_col": max_col,
            "formula_count": formula_count,
            "merge_count": merge_count,
            "regions": region_summaries,
        }, sort_keys=True, default=str)
        return {
            "exists": True,
            "requested_sheet": requested_name,
            "sheet_name": sheet_name,
            "source": "live_workbook_xml",
            "max_row": max_row,
            "max_column": max_col,
            "formula_count": formula_count,
            "merge_count": merge_count,
            "filled_cells_approx": filled_count,
            "structure_signature": sha256(signature_payload.encode("utf-8")).hexdigest(),
            "regions_checked": list(region_summaries.values()),
            "formula_functions": formula_functions,
            "formula_samples": formula_samples,
            "style_samples": style_samples,
            "dependencies": sorted(dependencies),
            "deep_scan_needed": self._deep_scan_needed(requested_name, formula_count, dependencies),
            "audit_level": "light_xml_metadata_regions_samples",
        }

    @staticmethod
    def _update_region_summaries(
        region_summaries: dict[str, dict[str, Any]],
        row: int,
        col: int,
        address: str,
        has_value: bool,
        has_formula: bool,
    ) -> None:
        for summary in region_summaries.values():
            row_start, row_end = summary["rows"]
            col_start, col_end = summary["cols"]
            if row_start <= row <= row_end and col_start <= col <= col_end:
                if has_value:
                    summary["filled_cells"] += 1
                if has_formula:
                    summary["formula_cells"] += 1
                if len(summary["sample_cells"]) < 25:
                    summary["sample_cells"][address] = "formula" if has_formula else "value"

    def _validate_export(
        self,
        source_profiles: dict[str, dict[str, Any]],
        exported_profiles: dict[str, dict[str, Any]],
        exported_file: Path,
    ) -> dict[str, Any]:
        validation = {
            "export_strategy": "copy_preserve_template",
            "exported_file": str(exported_file),
            "zip_opened_without_error": True,
            "excel_desktop_opened_without_repair": None,
            "excel_desktop_note": "Não aberto automaticamente no Excel desktop; validação leve conferiu integridade ZIP/XML e amostras.",
            "formula_sample_mismatches": [],
            "style_sample_mismatches": [],
            "merge_count_mismatches": [],
            "structure_signature_mismatches": [],
            "formulas_replaced_by_values": 0,
        }
        for sheet_name, source in source_profiles.items():
            exported = exported_profiles.get(sheet_name, {})
            if source.get("structure_signature") != exported.get("structure_signature"):
                validation["structure_signature_mismatches"].append(sheet_name)
            if source.get("merge_count") != exported.get("merge_count"):
                validation["merge_count_mismatches"].append(sheet_name)
            for address, formula in source.get("formula_samples", {}).items():
                exported_formula = exported.get("formula_samples", {}).get(address)
                if exported_formula != formula:
                    validation["formula_sample_mismatches"].append({"sheet": sheet_name, "cell": address})
                    if not str(exported_formula or "").startswith("="):
                        validation["formulas_replaced_by_values"] += 1
            for address, style_id in source.get("style_samples", {}).items():
                if exported.get("style_samples", {}).get(address) != style_id:
                    validation["style_sample_mismatches"].append({"sheet": sheet_name, "cell": address})
        return validation

    def _sheet_report(self, name: str, profile: dict[str, Any]) -> dict[str, Any]:
        if not profile.get("exists"):
            return {"exists": False, "status": "missing"}
        return {
            "exists": True,
            "source": profile["source"],
            "status": "audit_only",
            "audit_level": profile["audit_level"],
            "rows": profile["max_row"],
            "columns": profile["max_column"],
            "filled_cells_approx": profile["filled_cells_approx"],
            "formulas": profile["formula_count"],
            "merges": profile["merge_count"],
            "structure_signature": profile["structure_signature"],
            "regions_checked": profile["regions_checked"],
            "formula_functions": profile["formula_functions"],
            "classified_formulas": profile["formula_count"],
            "python_calculable_formulas": 0,
            "calculated_formulas": 0,
            "validated_formulas": 0,
            "preserved_formulas": profile["formula_count"],
            "pending_formulas": 0,
            "dependencies": profile["dependencies"],
            "deep_scan_needed": profile["deep_scan_needed"],
            "structural_alerts": self._structural_alerts_for_profile(profile),
        }

    @staticmethod
    def _structural_alerts_for_profile(profile: dict[str, Any]) -> list[dict[str, Any]]:
        alerts = []
        for region in profile.get("regions_checked", []):
            if region["filled_cells"] == 0 and region["formula_cells"] == 0:
                alerts.append({
                    "type": "empty_relevant_region",
                    "severity": "warn",
                    "region": region["name"],
                    "status": "deep_scan_recomendado",
                })
        if profile.get("deep_scan_needed"):
            alerts.append({
                "type": "deep_scan_needed",
                "severity": "info",
                "reasons": profile["deep_scan_needed"],
                "status": "sob_demanda",
            })
        return alerts

    def _dependency_trace(self, profiles: dict[str, dict[str, Any]]) -> dict[str, Any]:
        normalized_targets = {WorkbookLoader._normalize_sheet_name(name): name for name in self.audited_sheets}
        trace = {}
        for sheet_name, profile in profiles.items():
            deps = profile.get("dependencies", [])
            trace[sheet_name] = {
                "all_dependencies": deps,
                "tracked_dependencies": [
                    normalized_targets[WorkbookLoader._normalize_sheet_name(dep)]
                    for dep in deps
                    if WorkbookLoader._normalize_sheet_name(dep) in normalized_targets
                ],
            }
        return trace

    @staticmethod
    def _summary(sheet_reports: dict[str, Any], export_validation: dict[str, Any]) -> dict[str, Any]:
        return {
            "light_audit_executed": True,
            "full_cell_by_cell_audit_executed": False,
            "total_formulas_by_sheet": {name: report.get("formulas", 0) for name, report in sheet_reports.items()},
            "structural_alerts_by_sheet": {name: len(report.get("structural_alerts", [])) for name, report in sheet_reports.items()},
            "pending_formulas_by_sheet": {name: report.get("pending_formulas", 0) for name, report in sheet_reports.items()},
            "classified_formulas_by_sheet": {name: report.get("classified_formulas", 0) for name, report in sheet_reports.items()},
            "python_calculable_formulas_by_sheet": {name: report.get("python_calculable_formulas", 0) for name, report in sheet_reports.items()},
            "calculated_formulas_by_sheet": {name: report.get("calculated_formulas", 0) for name, report in sheet_reports.items()},
            "preserved_formulas_by_sheet": {name: report.get("preserved_formulas", 0) for name, report in sheet_reports.items()},
            "export_opened_without_error": export_validation.get("zip_opened_without_error"),
            "formulas_replaced_by_values": export_validation.get("formulas_replaced_by_values"),
            "formula_sample_mismatches": len(export_validation.get("formula_sample_mismatches", [])),
            "style_sample_mismatches": len(export_validation.get("style_sample_mismatches", [])),
            "merge_count_mismatches": len(export_validation.get("merge_count_mismatches", [])),
            "structure_signature_mismatches": len(export_validation.get("structure_signature_mismatches", [])),
        }

    def _check_timeout(self, stage: str) -> None:
        if time.monotonic() - self.started_at > self.timeout_seconds:
            raise AuditTimeout(stage)

    @staticmethod
    def _strip_ns(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    @staticmethod
    def _dimension_size(ref: str) -> tuple[int, int]:
        if not ref:
            return 0, 0
        end = ref.split(":")[-1]
        return IntegratedAuditRunner._split_cell(end)

    @staticmethod
    def _split_cell(address: str) -> tuple[int, int]:
        if not address:
            return 0, 0
        letters = "".join(char for char in address if char.isalpha())
        digits = "".join(char for char in address if char.isdigit())
        return int(digits or 0), IntegratedAuditRunner._column_index(letters)

    @staticmethod
    def _column_index(column: str) -> int:
        total = 0
        for char in column.upper():
            total = total * 26 + (ord(char) - 64)
        return total

    @staticmethod
    def _extract_dependencies_from_formula(formula: str) -> set[str]:
        dependencies = set()
        for quoted in re.findall(r"'([^']+)'!", formula):
            dependencies.add(quoted)
        for bare in re.findall(r"([A-Za-z0-9_ .&/ÇÃÁÉÍÓÚçãáéíóú-]+)!", formula):
            clean = bare.strip("' ")
            if clean and not re.fullmatch(r"[A-Z]{1,3}", clean):
                dependencies.add(clean)
        if "SEMESTRE01" in formula.upper():
            dependencies.add("01")
        if "SEMESTRE02" in formula.upper():
            dependencies.add("02")
        return dependencies

    @staticmethod
    def _deep_scan_needed(sheet_name: str, formula_count: int, dependencies: set[str]) -> list[str]:
        reasons = []
        if formula_count > 1000:
            reasons.append("sheet_com_muitas_formulas")
        if dependencies:
            reasons.append("dependencias_detectadas")
        if sheet_name == "LALUR":
            reasons.append("lalur_permanece_em_modo_auditoria")
        return reasons
