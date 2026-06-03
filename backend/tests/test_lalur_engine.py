from __future__ import annotations

from pathlib import Path
import shutil
import sys
import unittest
from uuid import uuid4
from datetime import date

from openpyxl import Workbook, load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.workbook_loader import WorkbookLoader
from engine.lalur.lalur_audit_runner import LalurAuditRunner
from engine.lalur.lalur_engine import Engine
from engine.lalur.lalur_exporter import LalurExporter
from engine.lalur.lalur_formula_evaluator import LalurFormulaContext, LalurFormulaEvaluator
from engine.lalur.rules.period_rules import LalurPeriodService
from engine.lalur.rules.semester_lookup_rules import SemesterLookupService


class LalurEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        lalur = workbook.active
        lalur.title = "LALUR"
        lalur["G8"] = date(2026, 7, 31)
        lalur["G9"] = "=G10-1"
        lalur["G10"] = "=YEAR(G8)"
        lalur["G11"] = '=TEXT(ROUNDUP(MONTH(G8)/6,0),"00")'
        lalur["B17"] = "12345678901234567890"
        lalur["E17"] = "=IFERROR(VLOOKUP($B17,SEMESTRE01,20,FALSE),0)"
        lalur["F17"] = '=IF($G$11="02",IFERROR(VLOOKUP($B17,SEMESTRE02,20,FALSE),0),0)'
        lalur["G17"] = "=F17+E17"
        lalur["H17"] = "=UNKNOWNFUNC(A1)"
        lalur["I17"] = "=IRPJ!P11"
        lalur["G20"] = "=ROUND(E17+F17,2)"
        lalur["G21"] = "=(E17+F17)"
        lalur["I20"] = '=G17&"-IRPJ"'
        lalur["G22"] = "=EOMONTH(G8,1)"
        lalur["I21"] = '=IF(E17=F17,"VERDADEIRO","FALSO")'
        lalur["I22"] = "=IF(F17<0,0,F17)"
        lalur["G23"] = '=ROUND(IF(I21="SIM",E17*F17,0),2)'
        lalur["F24"] = "=DATE(YEAR(G8),1,31)"
        lalur["G25"] = 10
        lalur["G26"] = -4
        lalur["G27"] = '=ROUND(SUMIF(G25:G26,">0",G25:G26),2)'
        lalur["G28"] = '=SUMIF(H25:H26,0,G25:G26)'
        lalur["H25"] = "A"
        lalur["H26"] = "B"
        lalur["K27"] = "B"
        lalur["L27"] = "=SUMIF(H25:H26,K27,G25:G26)"
        lalur["B30"] = "VR/VA Administradores"
        lalur["B31"] = "8172700000000000018000000"
        lalur["C31"] = "(-) Vale Alimentação - Administração"
        lalur["E31"] = "=IFERROR(VLOOKUP($B31,SEMESTRE01,20,FALSE),0)"
        lalur["F31"] = '=IF($G$11="02",IFERROR(VLOOKUP($B31,SEMESTRE02,20,FALSE),0),0)'
        lalur["G31"] = "=F31+E31"
        lalur["B32"] = "8172700000000000019000000"
        lalur["C32"] = "(-) Vale Refeição - Administração"
        lalur["E32"] = "=IFERROR(VLOOKUP($B32,SEMESTRE01,20,FALSE),0)"
        lalur["F32"] = '=IF($G$11="02",IFERROR(VLOOKUP($B32,SEMESTRE02,20,FALSE),0),0)'
        lalur["G32"] = "=F32+E32"
        lalur["B33"] = "Outro Grupo"
        lalur["A2304"] = "Linha manual Dani"

        sheet_01 = workbook.create_sheet("01")
        sheet_01["C2"] = "12345678901234567890"
        sheet_01["V2"] = 123.45

        sheet_02 = workbook.create_sheet("02")
        sheet_02["C2"] = "12345678901234567890"
        sheet_02["V2"] = 456.78

        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_period_rules_interpret_g8_and_g11(self) -> None:
        rows = WorkbookLoader().load_sheet_model(self.base_file, "LALUR")["rows"]
        context = LalurFormulaContext(self.base_file, self.base_file, {"month": 7, "year": 2026}, rows, WorkbookLoader())
        try:
            payload = LalurPeriodService(context).apply(rows)
        finally:
            context.close()

        self.assertEqual(payload["closing_date"], "2026-07-31")
        self.assertEqual(payload["semester"], "02")
        self.assertEqual(rows[10][6]["value"], "02")

    def test_semester_lookup_service_reads_01_and_02(self) -> None:
        loader = WorkbookLoader()
        service_01 = SemesterLookupService("01", self.base_file, self.base_file, {"month": 7, "year": 2026}, loader, "02")
        service_02 = SemesterLookupService("02", self.base_file, self.base_file, {"month": 5, "year": 2026}, loader, "01")

        self.assertEqual(service_01.lookup("12345678901234567890", 20), 123.45)
        self.assertEqual(service_02.lookup("12345678901234567890", 20), 456.78)

    def test_iferror_vlookup_formula_is_recognized(self) -> None:
        rows = WorkbookLoader().load_sheet_model(self.base_file, "LALUR")["rows"]
        context = LalurFormulaContext(self.base_file, self.base_file, {"month": 5, "year": 2026}, rows, WorkbookLoader())
        try:
            result = LalurFormulaEvaluator(context).evaluate("=IFERROR(VLOOKUP($B17,SEMESTRE02,20,FALSE),0)")
        finally:
            context.close()

        self.assertTrue(result.supported)
        self.assertEqual(result.value, 456.78)

    def test_direct_sheet_range_vlookup_is_recognized(self) -> None:
        rows = WorkbookLoader().load_sheet_model(self.base_file, "LALUR")["rows"]
        context = LalurFormulaContext(
            self.base_file,
            self.base_file,
            {"month": 5, "year": 2026, "_simulate_semester_lookup": False},
            rows,
            WorkbookLoader(),
        )
        try:
            result_01 = LalurFormulaEvaluator(context).evaluate("=IFERROR(VLOOKUP($B17,'01'!C:W,20,FALSE),0)")
            result_02 = LalurFormulaEvaluator(context).evaluate("=IFERROR(VLOOKUP($B17,'02'!C:W,20,FALSE),0)")
        finally:
            context.close()

        self.assertTrue(result_01.supported)
        self.assertTrue(result_02.supported)
        self.assertEqual(result_01.value, 123.45)
        self.assertEqual(result_02.value, 456.78)

    def test_uncovered_formula_is_registered_and_preserved(self) -> None:
        result = Engine("LALUR").simulate(self.base_file, self.base_file, [], {"month": 7, "year": 2026})

        pending_cells = {item["cell"] for item in result["pending_formula_table"]}
        self.assertIn("H17", pending_cells)
        self.assertEqual(result["rows"][16][7]["formula_text"], "=UNKNOWNFUNC(A1)")
        self.assertEqual(result["status"], "PARTIAL")

    def test_structural_changes_are_reported_without_overwriting_manual_rows(self) -> None:
        result = Engine("LALUR").simulate(self.base_file, self.base_file, [], {"month": 7, "year": 2026})
        structure = result["updated_totals"]["structure_report"]

        alert_types = {item["type"] for item in structure["alerts"]}
        self.assertIn("linha_nova_nao_mapeada", alert_types)
        self.assertEqual(result["rows"][2303][0]["value"], "Linha manual Dani")

    def test_lalur_manual_group_treatment_inserts_in_memory(self) -> None:
        result = Engine("LALUR").simulate(
            self.base_file,
            self.base_file,
            [
                {
                    "account": "8172700000000000018500000",
                    "description": "Conta teste VR VA",
                    "destination": "LALUR",
                    "grupo_lalur": "VR/VA Administradores",
                    "group": "VR/VA Administradores",
                }
            ],
            {"month": 7, "year": 2026, "_include_rows": False},
        )
        insertion = result["updated_totals"]["treatment_insertion"]

        self.assertEqual(result["status"], "LALUR_TREATMENT_FLOW_INTEGRATED")
        self.assertEqual(insertion["inserted_count"], 1)
        self.assertEqual(insertion["pending_count"], 0)
        self.assertEqual(insertion["insertion_reports"][0]["insert_row"], 32)
        self.assertEqual(insertion["insertion_reports"][0]["reference_row"], 31)
        self.assertEqual(result["rows"][31][1]["value"], "8172700000000000018500000")
        self.assertEqual(result["rows"][31][2]["value"], "Conta teste VR VA")
        self.assertEqual(result["rows"][31][4]["formula_text"], "=IFERROR(VLOOKUP($B32,SEMESTRE01,20,FALSE),0)")
        self.assertEqual(insertion["formulas_replaced_by_values"], 0)
        self.assertFalse(insertion["write_validated_released"])

    def test_lalur_treatment_without_manual_group_stays_pending(self) -> None:
        result = Engine("LALUR").simulate(
            self.base_file,
            self.base_file,
            [
                {
                    "account": "8172700000000000018500000",
                    "description": "Conta teste sem grupo",
                    "destination": "LALUR",
                }
            ],
            {"month": 7, "year": 2026, "_include_rows": False},
        )
        insertion = result["updated_totals"]["treatment_insertion"]

        self.assertEqual(result["status"], "LALUR_TREATMENT_INSERTION_PENDING")
        self.assertEqual(insertion["inserted_count"], 0)
        self.assertEqual(insertion["pending_accounts"][0]["reason_code"], "LALUR_GROUP_REQUIRED")

    def test_lalur_exporter_preserves_original_formula_structure(self) -> None:
        output = self.tmp_dir / "exported.xlsx"
        payload = LalurExporter().export_preserving_original(self.base_file, output)

        exported = load_workbook(output, data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["H17"].value, "=UNKNOWNFUNC(A1)")
            self.assertGreaterEqual(payload["preserved_formulas"], 4)
        finally:
            exported.close()

    def test_compare_only_calculates_safe_families_in_memory_without_replacing_formulas(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        self.assertEqual(report["mode"], "compare_only")
        self.assertGreater(report["classified_formulas"], 0)
        self.assertGreater(report["python_calculable_formulas"], 0)
        self.assertGreater(report["calculated_formulas"], 0)
        self.assertEqual(report["formulas_replaced_by_values"], 0)
        self.assertIn("excel_compared_formulas", report)
        self.assertIn("validated_formulas", report)

        exported = load_workbook(report["exported_file"], data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["G17"].value, "=F17+E17")
            self.assertEqual(exported["LALUR"]["H17"].value, "=UNKNOWNFUNC(A1)")
        finally:
            exported.close()

    def test_compare_only_keeps_external_dependency_as_pending(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_by_cell = {item["cell"]: item for item in report["pending_formula_table"]}
        self.assertIn("I17", pending_by_cell)
        self.assertIn("IRPJ", pending_by_cell["I17"]["dependencias_detectadas"])
        self.assertGreaterEqual(report["pending_external_dependency_formulas"], 1)

    def test_compare_only_promotes_internal_round_subgroup(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("G20", pending_cells)
        self.assertGreaterEqual(report["python_calculable_formulas"], 1)
        self.assertIn("no_rule_pattern_report_file", report)

    def test_compare_only_promotes_simple_internal_sum_and_concat(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("G21", pending_cells)
        self.assertNotIn("I20", pending_cells)
        rows = WorkbookLoader().load_sheet_model(report["exported_file"], "LALUR")["rows"]
        self.assertEqual(rows[20][6]["formula_text"], "=(E17+F17)")
        self.assertEqual(rows[19][8]["formula_text"], '=G17&"-IRPJ"')

    def test_compare_only_promotes_internal_eomonth(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("G22", pending_cells)
        exported = load_workbook(report["exported_file"], data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["G22"].value, "=EOMONTH(G8,1)")
        finally:
            exported.close()

    def test_compare_only_promotes_internal_if_patterns(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("I21", pending_cells)
        self.assertNotIn("I22", pending_cells)
        self.assertNotIn("G23", pending_cells)
        exported = load_workbook(report["exported_file"], data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["I21"].value, '=IF(E17=F17,"VERDADEIRO","FALSO")')
            self.assertEqual(exported["LALUR"]["I22"].value, "=IF(F17<0,0,F17)")
            self.assertEqual(exported["LALUR"]["G23"].value, '=ROUND(IF(I21="SIM",E17*F17,0),2)')
        finally:
            exported.close()

    def test_compare_only_promotes_internal_date(self) -> None:
        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("F24", pending_cells)
        exported = load_workbook(report["exported_file"], data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["F24"].value, "=DATE(YEAR(G8),1,31)")
        finally:
            exported.close()

    def test_compare_only_promotes_internal_sumif_patterns(self) -> None:
        rows = WorkbookLoader().load_sheet_model(self.base_file, "LALUR")["rows"]
        context = LalurFormulaContext(self.base_file, self.base_file, {"month": 7, "year": 2026}, rows, WorkbookLoader())
        try:
            evaluator = LalurFormulaEvaluator(context)
            positive = evaluator.evaluate('=ROUND(SUMIF(G25:G26,">0",G25:G26),2)')
            by_cell = evaluator.evaluate("=SUMIF(H25:H26,K27,G25:G26)")
            numeric_zero = evaluator.evaluate("=SUMIF(H25:H26,0,G25:G26)")
        finally:
            context.close()

        self.assertTrue(positive.supported)
        self.assertEqual(positive.value, 10)
        self.assertTrue(by_cell.supported)
        self.assertEqual(by_cell.value, -4)
        self.assertTrue(numeric_zero.supported)
        self.assertEqual(numeric_zero.value, 0)

        report = LalurAuditRunner(
            self.base_file,
            self.tmp_dir,
            mode="compare_only",
            session={"month": 7, "year": 2026},
            timeout_seconds=15,
        ).run()

        pending_cells = {item["cell"] for item in report["pending_formula_table"]}
        self.assertNotIn("G27", pending_cells)
        self.assertNotIn("L27", pending_cells)
        exported = load_workbook(report["exported_file"], data_only=False)
        try:
            self.assertEqual(exported["LALUR"]["G27"].value, '=ROUND(SUMIF(G25:G26,">0",G25:G26),2)')
            self.assertEqual(exported["LALUR"]["L27"].value, "=SUMIF(H25:H26,K27,G25:G26)")
        finally:
            exported.close()


if __name__ == "__main__":
    unittest.main()
