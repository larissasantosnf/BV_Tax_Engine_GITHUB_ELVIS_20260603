from __future__ import annotations

from datetime import date
from pathlib import Path
import shutil
import sys
import unittest
from uuid import uuid4

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.apuracao_period import (
    INVALID_BACKWARD_PERIOD,
    REPROCESS_SAME_MONTH,
    ROLLFORWARD_NEW_MONTH,
    ApuracaoPeriodService,
)
from core.validation_engine import SimulationOrchestrator


class ApuracaoPeriodContextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = ROOT / "data" / "test_tmp" / uuid4().hex
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.base_file = self.tmp_dir / "base.xlsx"
        workbook = Workbook()
        workbook.active.title = "LALUR"
        workbook["LALUR"]["G8"] = date(2026, 3, 31)
        workbook["LALUR"]["G10"] = 2026
        workbook["LALUR"]["G9"] = 2025
        workbook["LALUR"]["G11"] = "01"
        workbook.create_sheet("01")
        workbook.create_sheet("02")
        workbook.create_sheet("Check PDD")
        iss = workbook.create_sheet("ISS")
        iss.append(["", "COSIF", "DESCRICAO", "SERVICO", "", "Atual", "", "Anterior", "Dif"])
        iss.append(["", "7171000000000000000000000", "Conta 717 A", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B2,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H2-F2"])
        iss.append(["", "7179000000000000000000000", "Conta 717 Z", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B3,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H3-F3"])
        iss.append(["", "7191000000000000000000000", "Conta 719", "150801000.05875", "", '=ROUND(-IFERROR(VLOOKUP($B4,INDIRECT("SEMESTRE"&LALUR!$G$11),21,FALSE),0),2)', "", 0, "=H4-F4"])
        pc = workbook.create_sheet("P&C")
        pc.append(["", "RAZAO - DESCRICAO DA CONTA", "", "", "", "CONTA COSIF", "Valor"])
        pc.append(["", "RECEITAS OPERACIONAIS", "", "", "", "7100000000000000000000000", "=IF($F2<>\"\",1,0)"])
        pc.append(["", "RENDAS 711", "", "", "", "7111000000000000000000000", "=IF($F3<>\"\",1,0)"])
        pc.append(["", "RENDAS 712", "", "", "", "7121000000000000000000000", "=IF($F4<>\"\",1,0)"])
        pc.append(["", "TOTAL DAS RECEITAS", "", "", "", "7000000000000000000000000", "=SUM(G2:G4)"])
        workbook.save(self.base_file)
        workbook.close()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_period_service_builds_rollforward_context_for_first_semester(self) -> None:
        context = ApuracaoPeriodService().build(4, 2026, self.base_file).to_dict()

        self.assertEqual(context["execution_mode"], ROLLFORWARD_NEW_MONTH)
        self.assertEqual(context["active_sheet"], "01")
        self.assertEqual(context["inactive_sheet"], "02")
        self.assertEqual(context["expected_period_cells"]["LALUR!G8"], "2026-04-30")
        self.assertEqual(context["expected_period_cells"]["LALUR!G11"], "01")

    def test_period_service_detects_reprocess_and_backward_modes(self) -> None:
        reprocess = ApuracaoPeriodService().build(3, 2026, self.base_file).to_dict()
        backward = ApuracaoPeriodService().build(2, 2026, self.base_file).to_dict()

        self.assertEqual(reprocess["execution_mode"], REPROCESS_SAME_MONTH)
        self.assertEqual(backward["execution_mode"], INVALID_BACKWARD_PERIOD)

    def test_simulation_orchestrator_registers_period_context_and_preserves_inactive_sheet(self) -> None:
        result = SimulationOrchestrator().run(
            base_file=self.base_file,
            balancete_file=self.base_file,
            session={"month": 7, "year": 2026, "detection": {"pending_accounts": []}, "treatments": {}},
        )

        self.assertEqual(result["status"], "SIMULATION_ORCHESTRATOR_PERIOD_CONTEXT_INTEGRATED")
        self.assertEqual(result["active_sheet"], "02")
        self.assertEqual(result["inactive_sheet"], "01")
        self.assertTrue(result["inactive_sheet_preserved"])
        self.assertEqual(result["sheets"]["02"]["active"], True)
        self.assertEqual(result["sheets"]["01"]["active"], False)
        self.assertEqual(result["sheets"]["Check PDD"]["status"], "CHECK_PDD_COMPARE_ONLY_COMPLETE")
        self.assertEqual(result["write_validated_released"], False)
        self.assertEqual(result["formulas_replaced_by_values"], 0)

    def test_simulation_orchestrator_integrates_iss_treatment_flow_for_717(self) -> None:
        account = "7175000000000000000000000"
        result = SimulationOrchestrator().run(
            base_file=self.base_file,
            balancete_file=self.base_file,
            session={
                "month": 4,
                "year": 2026,
                "detection": {
                    "pending_accounts": [{
                        "account": account,
                        "description": "Nova conta ISS",
                        "balance": 0,
                        "account_type": "A",
                    }]
                },
                "treatments": {
                    account: {
                        "destination": "ISS",
                        "group": "717",
                        "description": "Nova conta ISS",
                    }
                },
            },
        )

        flow = result["treatment_flow"]["ISS"]
        self.assertEqual(flow["status"], "ISS_INSERTION_ENGINE_VALIDATED")
        self.assertEqual(flow["processed_count"], 1)
        self.assertEqual(flow["inserted_count"], 1)
        self.assertEqual(flow["pending_count"], 0)
        self.assertEqual(flow["insert_rows"], [3])
        self.assertEqual(flow["formula_copied"], True)
        self.assertEqual(flow["style_copied"], True)
        self.assertEqual(flow["export_materialization_status"], "ISS_EXPORT_MATERIALIZATION_PENDING")
        self.assertEqual(flow["write_validated_released"], False)

    def test_simulation_orchestrator_integrates_pc_treatment_flow_for_revenue_group_7(self) -> None:
        account = "7115000000000000000000000"
        result = SimulationOrchestrator().run(
            base_file=self.base_file,
            balancete_file=self.base_file,
            session={
                "month": 4,
                "year": 2026,
                "detection": {
                    "pending_accounts": [{
                        "account": account,
                        "description": "Nova receita operacional P&C",
                        "balance": 0,
                        "account_type": "A",
                    }]
                },
                "treatments": {
                    account: {
                        "destination": "P&C",
                        "group": "receitas_grupo_7",
                        "description": "Nova receita operacional P&C",
                    }
                },
            },
        )

        flow = result["treatment_flow"]["P&C"]
        self.assertEqual(flow["status"], "PC_INSERTION_ENGINE_VALIDATED")
        self.assertEqual(flow["processed_count"], 1)
        self.assertEqual(flow["inserted_count"], 1)
        self.assertEqual(flow["pending_count"], 0)
        self.assertEqual(flow["insert_rows"], [4])
        self.assertEqual(flow["formula_copied"], True)
        self.assertEqual(flow["style_copied"], True)
        self.assertEqual(flow["export_materialization_status"], "PC_EXPORT_MATERIALIZATION_PENDING")
        self.assertEqual(flow["write_validated_released"], False)

    def test_simulation_orchestrator_reports_multi_treatment_flow(self) -> None:
        ignored = "1882550000000000000999001"
        lead = "1882550000000000000999002"
        iss = "7175000000000000000000000"
        pc = "7115000000000000000000000"
        lalur = "4999990000000000000999003"
        no_rule = "9999990000000000000999004"
        result = SimulationOrchestrator().run(
            base_file=self.base_file,
            balancete_file=self.base_file,
            session={
                "month": 4,
                "year": 2026,
                "detection": {
                    "pending_accounts": [
                        {"account": ignored, "description": "Ignorar", "balance": 0, "account_type": "A"},
                        {"account": lead, "description": "Lead", "balance": 0, "account_type": "A"},
                        {"account": iss, "description": "ISS", "balance": 0, "account_type": "A"},
                        {"account": pc, "description": "PC", "balance": 0, "account_type": "A"},
                        {"account": lalur, "description": "LALUR", "balance": 0, "account_type": "A"},
                        {"account": no_rule, "description": "Sem regra", "balance": 0, "account_type": "A"},
                    ]
                },
                "treatments": {
                    ignored: {"destination": "Ignorar", "description": "Ignorar"},
                    lead: {"destination": "Lead", "group": "1882550000000000000000000", "description": "Lead"},
                    iss: {"destination": "ISS", "group": "717", "description": "ISS"},
                    pc: {"destination": "P&C", "group": "receitas_grupo_7", "description": "PC"},
                    lalur: {"destination": "LALUR", "description": "LALUR"},
                },
            },
        )

        flow = result["treatment_flow"]
        self.assertEqual(flow["Ignorar"]["ignored_count"], 1)
        self.assertEqual(flow["Lead"]["status"], "LEAD_TREATMENT_FLOW_INTEGRATED")
        self.assertEqual(flow["ISS"]["inserted_count"], 1)
        self.assertEqual(flow["P&C"]["inserted_count"], 1)
        self.assertEqual(flow["LALUR"]["status"], "LALUR_TREATMENT_INSERTION_PENDING")
        self.assertEqual(flow["Sem Regra"]["status"], "SAFE_PENDING_ACCOUNTS_REGISTERED")
        self.assertEqual(result["write_validated_released"], False)


if __name__ == "__main__":
    unittest.main()
