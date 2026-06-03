from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from config import EXPORTS_DIR
from engines.csll_engine import Engine as CsllEngine
from engines.ct_engine import Engine as CtEngine
from engines.irpj_engine import Engine as IrpjEngine
from engines.ofd_engine import Engine as OfdEngine


DEFAULT_BASE = Path("backend/data/uploads/0d92cc7717df41c2b330083f9ca62b30_BV_-_IRCSPC_-_26-04_v2_1.xlsm")
SHEET_ENGINES = {
    "IRPJ": IrpjEngine,
    "CSLL": CsllEngine,
    "CT": CtEngine,
    "OFD": OfdEngine,
}
PREVIOUS_VALIDATED = {
    "IRPJ": 565,
    "CSLL": 463,
    "CT": 2036,
    "OFD": 1260,
}


def run_checkpoint(
    base_file: str | Path = DEFAULT_BASE,
    exports_dir: str | Path = EXPORTS_DIR,
    sheets: list[str] | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    started = time.monotonic()
    base_path = Path(base_file)
    exports_path = Path(exports_dir)
    exports_path.mkdir(parents=True, exist_ok=True)
    if not base_path.exists():
        raise FileNotFoundError(f"Planilha base nao encontrada: {base_path}")

    selected = sheets or list(SHEET_ENGINES)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    reports: dict[str, Any] = {}
    generated_files: dict[str, dict[str, str]] = {}
    for sheet in selected:
        canonical = sheet.upper()
        if canonical not in SHEET_ENGINES:
            raise ValueError(f"Sheet nao suportada neste checkpoint: {sheet}")
        engine = SHEET_ENGINES[canonical](canonical)
        result = engine.simulate(
            base_file=base_path,
            balancete_file=base_path,
            treatments=[],
            session={
                "_include_rows": False,
                "_evaluate_partial_formulas": True,
                "_timeout_seconds": timeout_seconds,
            },
        )
        report = _build_report(canonical, base_path, result)
        reports[canonical] = report
        json_path = exports_path / f"{canonical.lower()}_partial_engine_{timestamp}.json"
        md_path = exports_path / f"{canonical}_PARTIAL_ENGINE_{timestamp}.md"
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        md_path.write_text(_markdown(report), encoding="utf-8")
        generated_files[canonical] = {"json": str(json_path), "markdown": str(md_path)}

    summary = {
        "status": "COMPARE_ONLY_ADVANCEMENT_CHECKPOINT_COMPLETE",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_file": str(base_path),
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "write_validated_released": False,
        "formulas_replaced_by_values": 0,
        "sheets": {
            sheet: {
                "status": report["status_final"],
                "total_formulas": report["formula_totals"]["total_formulas"],
                "validated_before": report["formula_totals"]["validated_before"],
                "validated_now": report["formula_totals"]["validated_now"],
                "coverage_percent": report["formula_totals"]["coverage_percent"],
                "compared": report["formula_totals"]["compared"],
                "validated": report["formula_totals"]["validated"],
                "divergences": report["formula_totals"]["divergent_count"],
                "pending": report["formula_totals"]["pending_count"],
                "pending_type_counts": report["pending_type_counts"],
                "report_files": generated_files[sheet],
            }
            for sheet, report in reports.items()
        },
        "generated_files": generated_files,
    }
    summary_json = exports_path / f"partial_formula_engines_summary_{timestamp}.json"
    summary_md = exports_path / f"PARTIAL_FORMULA_ENGINES_SUMMARY_{timestamp}.md"
    summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    summary_md.write_text(_summary_markdown(summary), encoding="utf-8")
    summary["summary_files"] = {"json": str(summary_json), "markdown": str(summary_md)}
    return summary


def _build_report(sheet: str, base_path: Path, result: dict[str, Any]) -> dict[str, Any]:
    partial = result.get("updated_totals", {}).get("partial_formula_validation", {})
    divergent_count = int(partial.get("divergent_count") or 0)
    implemented = int(partial.get("implemented") or 0)
    pending_count = int(partial.get("pending_count") or 0)
    validated = int(partial.get("validated") or 0)
    total_formulas = int(partial.get("total_formulas") or 0)
    validated_before = PREVIOUS_VALIDATED.get(sheet, 0)
    validated_now = max(validated - validated_before, 0)
    coverage = round((validated / total_formulas) * 100, 2) if total_formulas else 0.0
    if total_formulas and not pending_count and not divergent_count:
        status_final = f"{sheet}_COMPARE_ONLY_COMPLETE"
    elif implemented and divergent_count:
        status_final = f"{sheet}_COMPARE_ONLY_WITH_DIVERGENCES"
    elif implemented and not divergent_count:
        status_final = f"{sheet}_COMPARE_ONLY_PENDING_DEPENDENCY"
    elif not implemented:
        status_final = f"{sheet}_COMPARE_ONLY_PENDING_IMPLEMENTATION"
    else:
        status_final = result.get("status")

    return {
        "sheet": sheet,
        "status_final": status_final,
        "module_status": result.get("status"),
        "source_file": str(base_path),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "compare_only_partial_engine",
        "safe_boundaries": {
            "treatment_destination_enabled": False,
            "workbook_written": False,
            "export_materialized": False,
            "write_validated_released": False,
            "formulas_replaced_by_values": 0,
        },
        "families_implemented": result.get("updated_totals", {}).get("implemented_families", []),
        "formula_totals": {
            "total_formulas": total_formulas,
            "implemented": implemented,
            "compared": partial.get("compared", 0),
            "validated": validated,
            "validated_before": validated_before,
            "validated_now": validated_now,
            "coverage_percent": coverage,
            "divergent_count": divergent_count,
            "pending_count": pending_count,
        },
        "family_counts": partial.get("family_counts", {}),
        "implemented_family_counts": partial.get("implemented_family_counts", {}),
        "pending_family_counts": partial.get("pending_family_counts", {}),
        "pending_type_counts": partial.get("pending_type_counts", {}),
        "dependencies_external": partial.get("dependencies", []),
        "divergences": partial.get("divergences", []),
        "pending_sample": partial.get("pending", []),
        "next_layer_pending": _pending_bucket_summary(partial.get("pending_type_counts", {})),
    }


def _pending_bucket_summary(pending_type_counts: dict[str, int]) -> list[str]:
    labels = {
        "VLOOKUP": "VLOOKUP",
        "SUMIF/SUMIFS": "SUMIF/SUMIFS",
        "INDIRECT": "INDIRECT",
        "DATA/TEXTO": "DATA/TEXTO",
        "MISTA": "MISTA",
        "CIRCULAR": "CIRCULAR",
        "BUSINESS_RULE": "BUSINESS_RULE",
    }
    return [
        f"{labels[key]}: {pending_type_counts.get(key, 0)}"
        for key in labels
        if pending_type_counts.get(key, 0)
    ]


def _markdown(report: dict[str, Any]) -> str:
    totals = report["formula_totals"]
    lines = [
        f"# {report['sheet']} partial engine checkpoint",
        "",
        f"- status_final: `{report['status_final']}`",
        f"- modo: `{report['mode']}`",
        f"- total de formulas: {totals['total_formulas']}",
        f"- validadas antes desta rodada: {totals['validated_before']}",
        f"- validadas agora: {totals['validated_now']}",
        f"- cobertura: {totals['coverage_percent']}%",
        f"- formulas implementadas/comparadas nesta camada: {totals['implemented']}",
        f"- comparadas contra cache Excel: {totals['compared']}",
        f"- validadas: {totals['validated']}",
        f"- divergencias: {totals['divergent_count']}",
        f"- pendencias: {totals['pending_count']}",
        "- formulas substituidas por valor: 0",
        "- write_validated_released: false",
        "",
        "## Familias implementadas",
    ]
    lines.extend(f"- `{item}`" for item in report["families_implemented"])
    lines.extend(["", "## Familias encontradas"])
    lines.extend(f"- `{key}`: {value}" for key, value in sorted(report["family_counts"].items()))
    lines.extend(["", "## Pendencias restantes por familia"])
    if report["pending_family_counts"]:
        lines.extend(f"- `{key}`: {value}" for key, value in sorted(report["pending_family_counts"].items()))
    else:
        lines.append("- nenhuma")
    lines.extend(["", "## Pendencias restantes por tipo"])
    if report["pending_type_counts"]:
        lines.extend(f"- `{key}`: {value}" for key, value in sorted(report["pending_type_counts"].items()))
    else:
        lines.append("- nenhuma")
    lines.extend(["", "## Dependencias externas"])
    if report["dependencies_external"]:
        lines.extend(f"- `{item['sheet']}`: {item['formula_count']}" for item in report["dependencies_external"])
    else:
        lines.append("- nenhuma dependencia externa detectada nas formulas avaliadas")
    lines.extend(["", "## Divergencias"])
    if report["divergences"]:
        for item in report["divergences"][:20]:
            lines.append(
                f"- {item.get('cell')}: calculado={item.get('calculated_value')!r}, "
                f"cache={item.get('excel_cached_value')!r}, familia={item.get('family')}"
            )
    else:
        lines.append("- nenhuma")
    lines.extend(["", "## Pendencias por camada futura"])
    lines.extend(f"- `{item}`" for item in report["next_layer_pending"])
    return "\n".join(lines) + "\n"


def _summary_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Partial formula engines summary",
        "",
        f"- status: `{summary['status']}`",
        f"- elapsed_seconds: {summary['elapsed_seconds']}",
        "- write_validated_released: false",
        "- formulas_replaced_by_values: 0",
        "",
        "| sheet | formulas totais | validadas antes | validadas agora | cobertura | divergencias | pendencias restantes | tipo das pendencias | status final |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for sheet, item in summary["sheets"].items():
        pending_types = ", ".join(f"{key}: {value}" for key, value in sorted(item.get("pending_type_counts", {}).items())) or "nenhuma"
        lines.append(
            f"| {sheet} | {item['total_formulas']} | {item['validated_before']} | "
            f"{item['validated_now']} | {item['coverage_percent']}% | {item['divergences']} | "
            f"{item['pending']} | {pending_types} | `{item['status']}` |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run partial formula engines for IRPJ, CSLL, CT and OFD.")
    parser.add_argument("--base", default=str(DEFAULT_BASE), help="Planilha base .xlsm/.xlsx")
    parser.add_argument("--exports-dir", default=str(EXPORTS_DIR), help="Diretorio dos relatorios")
    parser.add_argument("--sheet", action="append", choices=sorted(SHEET_ENGINES), help="Sheet especifica. Pode repetir.")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout por sheet em segundos")
    args = parser.parse_args()
    summary = run_checkpoint(args.base, args.exports_dir, args.sheet, args.timeout)
    print(_summary_markdown(summary))
    print("Relatorios:")
    print(json.dumps(summary.get("summary_files", {}), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
