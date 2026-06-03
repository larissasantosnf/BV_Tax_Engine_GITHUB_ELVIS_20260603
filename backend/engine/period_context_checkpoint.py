from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import EXPORTS_DIR
from core.apuracao_period import ApuracaoPeriodService


class PeriodContextCheckpoint:
    def __init__(
        self,
        base_file: str | Path | None = None,
        exports_dir: str | Path = EXPORTS_DIR,
        timeout_seconds: int = 30,
    ) -> None:
        self.base_file = Path(base_file) if base_file else None
        self.exports_dir = Path(exports_dir)
        self.timeout_seconds = timeout_seconds
        self.started = time.monotonic()

    def run(self) -> dict[str, Any]:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        service = ApuracaoPeriodService()
        scenarios = [
            {"month": 4, "year": 2026, "label": "abril_2026_primeiro_semestre"},
            {"month": 7, "year": 2026, "label": "julho_2026_segundo_semestre"},
        ]
        results = []
        for scenario in scenarios:
            self._check_timeout()
            context = service.build(
                month=scenario["month"],
                year=scenario["year"],
                base_file=self.base_file,
            ).to_dict()
            results.append({**scenario, "period_context": context})

        report = {
            "status": "SIMULATION_ORCHESTRATOR_PERIOD_CONTEXT_INTEGRATED",
            "mode": "period_context_checkpoint_only",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "base_file": str(self.base_file) if self.base_file else None,
            "safety": {
                "deep_scan_global": False,
                "excel_desktop_opened": False,
                "official_workbook_written": False,
                "write_validated_released": False,
                "formulas_replaced_by_values": 0,
                "timeout_seconds": self.timeout_seconds,
            },
            "scenarios": results,
            "integration": {
                "orchestrator": "SimulationOrchestrator.run",
                "parallel_orchestrator_created": False,
                "balancete_engine_reused": "engines.balancete_sheet_engine",
                "lalur_module": "LALUR_COMPARE_ONLY_COMPLETE",
                "check_pdd_module": "CHECK_PDD_COMPARE_ONLY_COMPLETE",
                "export_monthly_gaps": [
                    "periodo",
                    "01_02",
                    "tratamentos",
                    "hidden_sheets",
                    "aa_futura",
                    "inserts",
                ],
            },
            "execution_time_seconds": round(time.monotonic() - self.started, 3),
        }
        json_path = self.exports_dir / f"apuracao_period_context_checkpoint_{timestamp}.json"
        md_path = self.exports_dir / f"APURACAO_PERIOD_CONTEXT_CHECKPOINT_{timestamp}.md"
        report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(self._markdown(report), encoding="utf-8")
        return report

    def _check_timeout(self) -> None:
        if time.monotonic() - self.started > self.timeout_seconds:
            raise TimeoutError("Timeout no checkpoint de contexto de periodo.")

    @staticmethod
    def _markdown(report: dict[str, Any]) -> str:
        lines = [
            "# Apuracao Period Context Checkpoint",
            "",
            f"- status: `{report['status']}`",
            f"- modo: `{report['mode']}`",
            f"- base_file: `{report.get('base_file')}`",
            "- write_validated_released: `false`",
            "- formulas_replaced_by_values: `0`",
            "- excel_desktop_opened: `false`",
            "- deep_scan_global: `false`",
            "",
            "## Cenarios",
            "",
            "| cenario | mes/ano | modo | semestre | sheet ativa | sheet inativa | alertas |",
            "|---|---:|---|---|---|---|---|",
        ]
        for item in report["scenarios"]:
            context = item["period_context"]
            alerts = "; ".join(context.get("period_alerts") or []) or "-"
            lines.append(
                "| "
                + " | ".join(
                    [
                        item["label"],
                        f"{item['month']:02d}/{item['year']}",
                        f"`{context['execution_mode']}`",
                        context["active_semester"],
                        context["active_sheet"],
                        context["inactive_sheet"],
                        alerts,
                    ]
                )
                + " |"
            )
        lines.extend(
            [
                "",
                "## Integracao",
                "",
                "- Orquestrador reaproveitado: `SimulationOrchestrator.run`.",
                "- Motor de balancete reaproveitado: `engines.balancete_sheet_engine`.",
                "- `LALUR_COMPARE_ONLY_COMPLETE` registrado como modulo final.",
                "- `CHECK_PDD_COMPARE_ONLY_COMPLETE` registrado como modulo final.",
                "- Export mensal completo permanece pendente de evolucao controlada.",
            ]
        )
        return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera checkpoint leve do contexto de periodo de apuracao.")
    parser.add_argument("--base-file", default=None)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=30)
    args = parser.parse_args()
    report = PeriodContextCheckpoint(args.base_file, args.exports_dir, args.timeout_seconds).run()
    print(json.dumps({"status": report["status"], "report_files": report["report_files"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
