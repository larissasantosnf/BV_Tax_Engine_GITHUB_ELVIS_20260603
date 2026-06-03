from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import unittest

from openpyxl import Workbook
from openpyxl.workbook.defined_name import DefinedName

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engines.partial_formula_engine import SafeFormulaEvaluator, formula_family


class PartialFormulaEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workbook = Workbook()
        self.workbook.active.title = "IRPJ"
        self.workbook["IRPJ"]["A1"] = 10
        self.workbook["IRPJ"]["A2"] = 5
        self.workbook["IRPJ"]["A3"] = "OK"
        self.workbook.create_sheet("LALUR")
        self.workbook["LALUR"]["G11"] = "01"
        self.workbook.create_sheet("Lead")
        self.workbook["Lead"]["G283"] = 36573.34
        self.workbook.create_sheet("P&C")
        self.workbook["P&C"]["R36"] = 12
        self.workbook.create_sheet("Datas")
        self.workbook["Datas"]["B3"] = None
        self.workbook.create_sheet("Lookup")
        self.workbook["Lookup"]["A1"] = "100"
        self.workbook["Lookup"]["B1"] = 42
        self.workbook["Lookup"]["A2"] = "200"
        self.workbook["Lookup"]["B2"] = 10
        self.workbook["Lookup"]["C1"] = "A"
        self.workbook["Lookup"]["C2"] = "B"
        self.workbook["Lookup"]["D1"] = "JAN"
        self.workbook["Lookup"]["D2"] = 99
        self.workbook["Lookup"]["D3"] = 123
        self.workbook.defined_names.add(DefinedName("SEMESTRE01", attr_text="'Lookup'!$A:$B"))
        self.evaluator = SafeFormulaEvaluator(self.workbook, "IRPJ", today=datetime(2026, 5, 12))

    def tearDown(self) -> None:
        self.workbook.close()

    def test_evaluates_safe_formula_families(self) -> None:
        self.assertEqual(self.evaluator.evaluate("=A1"), 10)
        self.assertEqual(self.evaluator.evaluate("=A1+A2"), 15)
        self.assertEqual(self.evaluator.evaluate("=SUM(A1:A2)"), 15)
        self.workbook["IRPJ"]["A4"] = "Acumulado"
        self.assertEqual(self.evaluator.evaluate("=SUM(A1:A4)"), 15)
        self.assertEqual(self.evaluator.evaluate("=A1/SUM(A1:A2)"), 10 / 15)
        self.assertEqual(self.evaluator.evaluate("=ROUND(A1/3,2)"), 3.33)
        self.assertEqual(self.evaluator.evaluate("=TRUNC(A1/3)"), 3)
        self.assertEqual(self.evaluator.evaluate("=ABS(-A1)"), 10)
        self.assertEqual(self.evaluator.evaluate('=IF(A1>A2,"OK","NOK")'), "OK")
        self.assertEqual(self.evaluator.evaluate("=IFERROR(A1/A2,0)"), 2)
        self.assertEqual(self.evaluator.evaluate("=LALUR!G11"), "01")
        self.assertEqual(self.evaluator.evaluate("=-Lead!G283"), -36573.34)
        self.assertEqual(self.evaluator.evaluate("=-'P&C'!R36"), -12)
        self.assertEqual(self.evaluator.evaluate('=VLOOKUP("100",Lookup!A:B,2,FALSE)'), 42)
        self.assertEqual(self.evaluator.evaluate('=HLOOKUP("JAN",Lookup!D1:D3,3,FALSE)'), 123)
        self.assertEqual(self.evaluator.evaluate('=VLOOKUP("100",INDIRECT("SEMESTRE"&LALUR!G11),2,FALSE)'), 42)
        self.assertEqual(self.evaluator.evaluate('=SUMIF(Lookup!C:C,"A",Lookup!B:B)'), 42)
        self.assertEqual(self.evaluator.evaluate('=SUMIFS(Lookup!B:B,Lookup!C:C,"A",Lookup!B:B,">0")'), 42)
        self.assertEqual(self.evaluator.evaluate("=YEAR(DATE(2026,4,30))"), 2026)
        self.assertEqual(self.evaluator.evaluate('=TEXT(0.012,"0%")'), "1%")
        self.assertEqual(self.evaluator.evaluate('=TEXT(1,"00")'), "01")
        self.assertEqual(self.evaluator.evaluate("=CHAR(65)"), "A")
        self.assertEqual(self.evaluator.evaluate('=UPPER("jan")'), "JAN")
        self.assertEqual(self.evaluator.evaluate('=RIGHT("MAR/2026",4)'), "2026")
        self.assertEqual(self.evaluator.evaluate("=COLUMN(G4)"), 7)
        self.assertEqual(self.evaluator.evaluate('=LEFT("894199",4)'), "8941")
        self.assertEqual(self.evaluator.evaluate("=MAX(A1:A2)"), 10)
        self.assertEqual(self.evaluator.evaluate('="BASE "&TEXT(0.012,"0%")&" OK"'), "BASE 1% OK")
        self.assertEqual(self.evaluator.evaluate('=TEXT(DATE(2026,2,1),"MMM/AAAA")'), "FEV/2026")
        self.assertEqual(self.evaluator.evaluate('=TEXT(DATE(2026,3,31),"MMM/AA")'), "mar/26")
        self.assertEqual(self.evaluator.evaluate("=WORKDAY(DATE(2026,4,1),-1,Datas!B3:B3)").date().isoformat(), "2026-03-31")
        self.assertEqual(self.evaluator.evaluate("=WORKDAY(EOMONTH(DATE(2026,3,1),0)+1,-1,Datas!B3:B3)").date().isoformat(), "2026-03-31")
        self.assertTrue(self.evaluator.evaluate("=EOMONTH(DATE(2026,4,1),0)>=DATE(2026,4,30)"))
        self.assertEqual(self.evaluator.evaluate("=TODAY()").date().isoformat(), "2026-05-12")
        self.assertEqual(self.evaluator.evaluate("=TODAY()-1"), (datetime(2026, 5, 11) - datetime(1899, 12, 30)).days)

    def test_classifies_priority_families(self) -> None:
        self.assertEqual(formula_family("=A1"), "direct_reference")
        self.assertEqual(formula_family("=A1+A2"), "direct_arithmetic")
        self.assertEqual(formula_family("=SUM(A1:A2)"), "sum_arithmetic")
        self.assertEqual(formula_family("=ROUND(A1,2)"), "round_arithmetic")
        self.assertEqual(formula_family('=IF(A1=0,"OK","NÃO")'), "ok_nok_check")
        self.assertEqual(formula_family("=VLOOKUP(A1,AA,2,0)"), "lookup_vlookup")
        self.assertEqual(formula_family("=HLOOKUP(A1,A1:A3,2,0)"), "lookup_hlookup")
        self.assertEqual(formula_family("=TODAY()"), "date_text_or_error_function")


if __name__ == "__main__":
    unittest.main()
