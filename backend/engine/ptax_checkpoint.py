from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from services.ptax_service import PtaxService


DEFAULT_CASES = [
    {"month": 4, "year": 2026, "currency": "USD", "label": "abril_2026"},
    {"month": 7, "year": 2026, "currency": "USD", "label": "julho_2026"},
    {"month": 8, "year": 2025, "currency": "USD", "label": "fim_de_semana_agosto_2025"},
]


def run_checkpoint(
    exports_dir: str | Path = EXPORTS_DIR,
    timeout_seconds: int = 20,
    fallback_days: int = 7,
    cases: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    service = PtaxService(timeout_seconds=timeout_seconds)

    results = []
    for case in cases or DEFAULT_CASES:
        quote = service.get_month_end_quote(
            month=int(case["month"]),
            year=int(case["year"]),
            currency=str(case.get("currency") or "USD"),
            fallback_days=fallback_days,
        )
        item = quote.to_dict()
        item["label"] = case.get("label")
        item["future_date_without_quote_expected"] = _is_future_not_found(item)
        if item["future_date_without_quote_expected"]:
            item["status"] = "PTAX_FUTURE_DATE_NOT_AVAILABLE"
            item["fallback_manual_required"] = False
        results.append(item)

    unavailable = sum(1 for item in results if item.get("status") == "PTAX_API_UNAVAILABLE")
    not_found = sum(1 for item in results if item.get("status") == "PTAX_NOT_FOUND")
    ok = sum(1 for item in results if item.get("status") == "PTAX_OK")
    status = "PTAX_API_CHECKPOINT_VALIDATED" if unavailable == 0 and not_found == 0 and ok > 0 else "PTAX_API_CHECKPOINT_PENDING_WITH_FALLBACK_MANUAL"
    report = {
        "status": status,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": "Banco Central do Brasil - Olinda PTAX API",
        "mode": "technical_api_checkpoint_only",
        "cases": results,
        "summary": {
            "total_cases": len(results),
            "ok": ok,
            "unavailable": unavailable,
            "not_found": not_found,
            "future_date_not_available_expected": sum(1 for item in results if item.get("status") == "PTAX_FUTURE_DATE_NOT_AVAILABLE"),
            "fallback_manual_required": any(item.get("fallback_manual_required") for item in results),
        },
        "safety": {
            "vc1_updated": False,
            "vc2_updated": False,
            "official_workbook_written": False,
            "export_generated": False,
            "excel_desktop_opened": False,
            "interface_changed": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
            "depends_on_workbook_macro": False,
        },
        "future_integration": {
            "status": "PTAX_AUTO_FETCH_FUTURE",
            "rule": (
                "Integrar depois a VC1/VC2: buscar PTAX do ultimo dia util do mes selecionado, "
                "usar fallback manual se API falhar e pedir confirmacao da usuaria antes de alimentar calculo/export."
            ),
        },
    }
    report["execution_time_seconds"] = round(time.monotonic() - started, 3)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = exports_path / f"ptax_api_checkpoint_{timestamp}.json"
    md_path = exports_path / f"PTAX_API_CHECKPOINT_{timestamp}.md"
    report["report_files"] = {"json": str(json_path), "markdown": str(md_path)}
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    md_path.write_text(_markdown(report), encoding="utf-8")
    return report


def _is_future_not_found(item: dict[str, Any]) -> bool:
    if item.get("status") != "PTAX_NOT_FOUND":
        return False
    target = item.get("target_date")
    if not target:
        return False
    try:
        return date.fromisoformat(str(target)) > date.today()
    except ValueError:
        return False


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# PTAX API Checkpoint",
        "",
        f"- status: `{report.get('status')}`",
        f"- source: `{report.get('source')}`",
        f"- mode: `{report.get('mode')}`",
        f"- execution_time_seconds: `{report.get('execution_time_seconds')}`",
        "",
        "## Cases",
        "",
        "| label | mes/ano | moeda | target_date | quote_date | compra | venda | boletim | status | fallback_days |",
        "|---|---:|---|---|---|---:|---:|---|---|---:|",
    ]
    for item in report.get("cases", []):
        lines.append(
            "| {label} | {month}/{year} | {currency} | {target_date} | {quote_date} | {buy_rate} | {sell_rate} | {bulletin_type} | {status} | {fallback_days_used} |".format(
                label=item.get("label"),
                month=item.get("month"),
                year=item.get("year"),
                currency=item.get("currency"),
                target_date=item.get("target_date"),
                quote_date=item.get("quote_date"),
                buy_rate=item.get("buy_rate"),
                sell_rate=item.get("sell_rate"),
                bulletin_type=item.get("bulletin_type"),
                status=item.get("status"),
                fallback_days_used=item.get("fallback_days_used"),
            )
        )
    lines.extend([
        "",
        "## Safety",
        "",
        "- VC1 updated: false",
        "- VC2 updated: false",
        "- workbook oficial escrito: false",
        "- export gerado: false",
        "- Excel desktop aberto: false",
        "- write_validated_released: false",
        "- formulas substituidas por valor: 0",
        "- macro antiga usada como dependencia: false",
        "",
        "## Future Integration",
        "",
        report.get("future_integration", {}).get("rule", ""),
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Checkpoint tecnico isolado da API PTAX.")
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR))
    parser.add_argument("--timeout-seconds", type=int, default=20)
    parser.add_argument("--fallback-days", type=int, default=7)
    args = parser.parse_args()
    report = run_checkpoint(args.exports_dir, args.timeout_seconds, args.fallback_days)
    print(json.dumps({
        "status": report.get("status"),
        "summary": report.get("summary"),
        "json": report.get("report_files", {}).get("json"),
        "markdown": report.get("report_files", {}).get("markdown"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
