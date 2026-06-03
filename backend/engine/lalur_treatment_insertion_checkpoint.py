from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any
import sys

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from engines.lalur_engine import Engine as LalurEngine


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
DEFAULT_ACCOUNT = "8172700000000000018500000"
DEFAULT_DESCRIPTION = "CONTA TESTE LALUR VR VA CONTROLADA"
DEFAULT_GROUP = "VR/VA Administradores"


def run_checkpoint(base_file: str | Path, account: str, description: str, grupo_lalur: str) -> dict[str, Any]:
    result = LalurEngine("LALUR").simulate(
        base_file=base_file,
        balancete_file=base_file,
        treatments=[
            {
                "account": account,
                "description": description,
                "destination": "LALUR",
                "group": grupo_lalur,
                "grupo_lalur": grupo_lalur,
            }
        ],
        session={"month": 4, "year": 2026, "_include_rows": False},
    )
    insertion = (result.get("updated_totals") or {}).get("treatment_insertion") or {}
    return {
        "status": insertion.get("status"),
        "module_status": result.get("status"),
        "engine": "engines.lalur_engine",
        "test_account": account,
        "test_description": description,
        "grupo_lalur": grupo_lalur,
        "manual_group_required": insertion.get("manual_group_required"),
        "auto_suggestion_status": insertion.get("auto_suggestion_status"),
        "processed_count": insertion.get("processed_count"),
        "inserted_count": insertion.get("inserted_count"),
        "pending_count": insertion.get("pending_count"),
        "insertion_reports": insertion.get("insertion_reports", []),
        "pending_accounts": insertion.get("pending_accounts", []),
        "safety": {
            "official_workbook_written": False,
            "export_generated": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    rows = report.get("insertion_reports") or []
    first = rows[0] if rows else {}
    return "\n".join(
        [
            "# LALUR Treatment Insertion Checkpoint",
            "",
            f"- status: `{report.get('status')}`",
            f"- module_status: `{report.get('module_status')}`",
            f"- grupo_lalur: `{report.get('grupo_lalur')}`",
            f"- conta: `{report.get('test_account')}`",
            f"- processed_count: `{report.get('processed_count')}`",
            f"- inserted_count: `{report.get('inserted_count')}`",
            f"- pending_count: `{report.get('pending_count')}`",
            f"- group_row: `{first.get('group_row')}`",
            f"- insert_row: `{first.get('insert_row')}`",
            f"- reference_row: `{first.get('reference_row')}`",
            f"- formula_columns_copied: `{first.get('formula_columns_copied')}`",
            f"- style_copied: `{first.get('style_copied')}`",
            f"- structure_preserved: `{first.get('structure_preserved')}`",
            f"- auto_suggestion_status: `{report.get('auto_suggestion_status')}`",
            "",
            "## Safety",
            "",
            f"- official_workbook_written: `{str(report['safety']['official_workbook_written']).lower()}`",
            f"- export_generated: `{str(report['safety']['export_generated']).lower()}`",
            f"- write_validated_released: `{str(report['safety']['write_validated_released']).lower()}`",
            f"- formulas_replaced_by_values: `{report['safety']['formulas_replaced_by_values']}`",
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint controlado da LALUR como destino com grupo manual.")
    parser.add_argument("--base-file", default=str(DEFAULT_BASE))
    parser.add_argument("--account", default=DEFAULT_ACCOUNT)
    parser.add_argument("--description", default=DEFAULT_DESCRIPTION)
    parser.add_argument("--grupo-lalur", default=DEFAULT_GROUP)
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    args = parser.parse_args()

    report = run_checkpoint(args.base_file, args.account, args.description, args.grupo_lalur)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    exports_dir = Path(args.exports_dir)
    exports_dir.mkdir(parents=True, exist_ok=True)
    json_path = exports_dir / f"lalur_treatment_insertion_checkpoint_{timestamp}.json"
    md_path = exports_dir / f"LALUR_TREATMENT_INSERTION_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps({"status": report.get("status"), "report_files": report["report_files"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
