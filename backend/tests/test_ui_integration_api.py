from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app


class UiIntegrationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = create_app().test_client()
        response = self.client.post(
            "/api/sessions",
            json={"company": "Banco BV", "month": 4, "year": 2026},
        )
        self.assertEqual(response.status_code, 200)
        self.session_id = response.get_json()["session"]["session_id"]

    def test_manual_inputs_endpoint_persists_session_contract(self) -> None:
        payload = {
            "manual_inputs": {
                "PREV": {"remuneracao_abril": 123456.78},
                "ANT-IRCS": {"irpj_opcao_04": "Estimativa", "csll_opcao_04": "Estimativa"},
                "P&C PGTO": {"pis_fonte_04": 100, "cofins_darf_04": 600},
                "VC1": {"ptax_manual": 5.1234},
                "VC2": {},
            }
        }

        response = self.client.post(f"/api/sessions/{self.session_id}/manual-inputs", json=payload)

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["status"], "MANUAL_INPUTS_SAVED_FOR_MEMORY_SIMULATION")
        self.assertEqual(data["manual_inputs"]["PREV"]["remuneracao_abril"], 123456.78)
        self.assertEqual(data["session"]["manual_inputs_status"], "MANUAL_INPUTS_SAVED_FOR_MEMORY_SIMULATION")

    def test_export_endpoint_is_technically_blocked_during_memory_phase(self) -> None:
        response = self.client.post(f"/api/sessions/{self.session_id}/export/xlsx")

        self.assertEqual(response.status_code, 423)
        data = response.get_json()
        self.assertFalse(data["ok"])
        self.assertEqual(data["status"], "EXPORT_TECHNICALLY_BLOCKED_DURING_MEMORY_PHASE")
        self.assertFalse(data["write_validated_released"])
        self.assertFalse(data["export_generated"])

    def test_ui_summary_endpoint_exposes_real_session_contract_for_layout_shell(self) -> None:
        response = self.client.get(f"/api/sessions/{self.session_id}/ui-summary")

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["ok"])
        summary = data["summary"]
        self.assertEqual(summary["company"], "Banco BV")
        self.assertEqual(summary["period"]["label"], "Abril 2026")
        self.assertEqual(summary["period"]["closing_date"], "30/04/2026")
        self.assertFalse(summary["write_validated_released"])
        self.assertTrue(summary["export_blocked"])
        self.assertIn("pipeline", summary)
        self.assertIn("sheets", summary)
        self.assertIn("activity", summary)
        self.assertGreaterEqual(len(summary["sheets"]), 1)
        self.assertEqual(summary["uploads"]["base"], False)
        self.assertEqual(summary["counts"]["pending_accounts"], 0)

    def test_static_adapter_exposes_only_operational_destinations(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        destinations = re.search(r"const DESTINATIONS = \[(.*?)\];", static_js, flags=re.S)

        self.assertIsNotNone(destinations)
        self.assertIn('const DESTINATIONS = ["Ignorar", "Lead", "ISS", "P&C", "LALUR"];', static_js)
        self.assertNotIn("CT", destinations.group(1))
        self.assertNotIn("OFD", destinations.group(1))
        self.assertIn("Grupo LALUR", static_js)

    def test_static_adapter_has_operational_sheet_views(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("renderOperationalSheetView", static_js)
        self.assertIn("renderSheetWorkbook", static_js)
        self.assertIn("renderPrevOperationalView", static_js)
        self.assertIn("renderAntIrcsOperationalView", static_js)
        self.assertIn("renderPcPgtoOperationalView", static_js)
        self.assertIn("renderVcOperationalView", static_js)
        self.assertIn("renderContOperationalView", static_js)
        self.assertIn('data-section="PREV"', static_js)
        self.assertIn('data-section="ANT-IRCS"', static_js)
        self.assertIn('data-section="P&C PGTO"', static_js)

    def test_static_adapter_uses_refined_spreadsheet_viewer(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("sheet-excel-shell", static_js)
        self.assertIn("sheet-grid-refined", static_js)
        self.assertIn("manual-cell", static_js)
        self.assertIn("cell-badge", static_js)
        self.assertIn("ptax-strip", static_js)
        self.assertIn("compact-view", static_js)
        self.assertNotIn('data-sheet-view="compact"', static_js)
        self.assertIn("data-sheet-zoom", static_js)
        self.assertIn("sheetColumnStats", static_js)
        self.assertIn("sheetRowKind", static_js)
        self.assertIn("bindSheetViewerControls", static_js)
        self.assertIn("empty-col", static_js)
        self.assertIn("sheet-title-row", static_js)
        self.assertIn("sheet-lair-fit", static_js)
        self.assertIn("isLeadGroupRow", static_js)
        self.assertIn("leadTitleMergeAB", static_js)
        self.assertIn("Validação das contas de impostos x Apurações", static_js)
        self.assertIn("sheet-lead-group-row", static_js)
        self.assertIn("border-top:1px dotted #1E6676", static_js)
        self.assertIn("font-size:.95em", static_js)
        self.assertIn("sheet-title-block", static_js)
        self.assertIn("sheet-apuracao-row", static_js)
        self.assertIn("sheet-account-label-row", static_js)
        self.assertIn("sheet-profit-row", static_js)
        self.assertIn("overflow:visible", static_js)
        self.assertIn("td[colspan=\\\"2\\\"]", static_js)
        self.assertIn("display:table-cell!important", static_js)
        self.assertIn("height:29px", static_js)
        self.assertIn("SIMULATION_TIMEOUT_MS = 600000", static_js)
        self.assertIn("timeoutMs: SIMULATION_TIMEOUT_MS", static_js)
        self.assertIn("AbortController", static_js)
        self.assertIn("sheet-technical-rules", static_js)
        self.assertIn('text.includes("PC_INSERTION_ENGINE_READY")', static_js)
        self.assertIn("Math.min(options.maxRows || 23, 23)", static_js)
        self.assertIn("fitSheet && index > 8", static_js)
        self.assertIn("tr:nth-child(n+24)", static_js)
        self.assertIn('data-zoom="', static_js)
        self.assertIn('"70"', static_js)
        self.assertIn("Grade da CONT", static_js)
        self.assertIn("Grade da P&C PGTO", static_js)
        self.assertIn("sheet-summary-cards", static_js)
        self.assertIn('SHEETS_WITHOUT_SUMMARY_CARDS = ["LEAD", "LAIR", "LALUR"]', static_js)
        self.assertIn("SHEETS_WITHOUT_SUMMARY_CARDS.includes(sheetName)", static_js)
        self.assertIn("sheet-lalur-fit", static_js)
        self.assertIn("LALUR_VIEWER_HEADER_TEXT", static_js)
        self.assertIn("sheet-lalur-block-row", static_js)
        self.assertIn("sheet-lalur-total-row", static_js)
        self.assertIn("if (isLalurSheet) return false", static_js)
        self.assertIn("buildSheetSummary", static_js)
        self.assertIn("Checks OK", static_js)
        self.assertIn("Diferença total", static_js)
        self.assertIn("Status da engine", static_js)

    def test_static_adapter_uses_confirm_then_manual_simulation_flow(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("confirmTreatmentsBeforeSimulation", static_js)
        self.assertIn("renderSimulationStartScreen", static_js)
        self.assertIn("Executar Simulação Final", static_js)
        self.assertIn("window.confirm", static_js)
        self.assertIn("body.innerHTML = '<div class=\"py-treatment-confirm-hint\">", static_js)
        self.assertNotIn("body.innerHTML = manualPanel +", static_js)
        self.assertNotIn("setTimeout(simularPython, 80)", static_js)

    def test_static_adapter_renders_assisted_treatment_decision_cards(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("buildTreatmentSuggestion", static_js)
        self.assertIn("py-suggestion-box", static_js)
        self.assertIn("confiança", static_js.lower())
        self.assertIn("Usar sugestão", static_js)
        self.assertIn("Escolher destino", static_js)
        self.assertIn("Ignorar conta", static_js)
        self.assertIn("btnConcluirTratamentosInline", static_js)
        self.assertIn("showConditionalTreatmentFields", static_js)
        self.assertIn("treatmentGroupValue", static_js)

    def test_static_adapter_does_not_default_generic_result_accounts_to_pc(self) -> None:
        static_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn('code.startsWith("817") || code.startsWith("819")', static_js)
        self.assertIn("Conta de resultado tipo A. O destino fiscal depende do parecer/critério de tratamento; não há regra automática segura.", static_js)
        self.assertIn('possibleDestinations = ["LALUR", "Lead", "P&C", "Ignorar"]', static_js)
        self.assertIn("requiresManualChoice = true", static_js)
        self.assertIn("Escolher destino...", static_js)
        self.assertNotIn("Conta começa com classe de resultado normalmente tratada em P&C, Lead ou LALUR.", static_js)


if __name__ == "__main__":
    unittest.main()
