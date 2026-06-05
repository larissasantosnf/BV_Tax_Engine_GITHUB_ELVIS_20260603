from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from threading import Thread
from uuid import uuid4

from flask import Flask, jsonify, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from config import ALLOWED_EXTENSIONS, DATA_DIR, EXPORTS_DIR, HOST, LEAD_GROUPS, LOGS_DIR, PORT, SESSIONS_DIR, SHEET_NAMES, UPLOADS_DIR
from core.account_detector import AccountDetector
from core.audit_logger import AuditLogger
from core.session_manager import SessionManager
from core.treatment_engine import TreatmentEngine
from core.validation_engine import SimulationOrchestrator
from core.workbook_loader import WorkbookLoader
from engines.easyway import register_easyway_routes
from engines.send_email_engine import register_email_routes


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["JSON_AS_ASCII"] = False

    for folder in (DATA_DIR, SESSIONS_DIR, UPLOADS_DIR, EXPORTS_DIR, LOGS_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    @app.after_request
    def allow_local_frontend_shell(response):
        origin = request.headers.get("Origin") or ""
        if origin == "null" or origin.startswith(("http://127.0.0.1:", "http://localhost:")):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        return response

    session_manager = SessionManager(SESSIONS_DIR)
    audit_logger = AuditLogger(LOGS_DIR)
    workbook_loader = WorkbookLoader()
    account_detector = AccountDetector(workbook_loader)
    treatment_engine = TreatmentEngine()
    simulation_orchestrator = SimulationOrchestrator()

    @app.errorhandler(Exception)
    def handle_api_error(exc: Exception):
        if not request.path.startswith("/api/"):
            raise exc
        status_code = exc.code if isinstance(exc, HTTPException) else 500
        message = exc.description if isinstance(exc, HTTPException) else str(exc)
        return jsonify({"ok": False, "error": message or "Erro interno no backend Flask."}), status_code

    @app.post("/api/sessions")
    def create_session():
        payload = request.get_json(silent=True) or {}
        company = payload.get("company") or "Banco BV"
        month = int(payload.get("month") or 1)
        year = int(payload.get("year") or 2026)
        session_id = uuid4().hex
        session_data = session_manager.create_session(
            session_id=session_id,
            company=company,
            month=month,
            year=year,
        )
        audit_logger.log(session_id, "INFO", "Sessão criada", {"company": company, "month": month, "year": year})
        return jsonify({"ok": True, "session": session_data})

    @app.get("/api/sessions/<session_id>")
    def get_session(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        return jsonify({"ok": True, "session": session_data})

    @app.get("/api/sessions/<session_id>/ui-summary")
    def get_ui_summary(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        summary = _build_ui_summary(session_id, session_data, audit_logger.read_logs(session_id))
        return jsonify({"ok": True, "summary": summary})

    @app.get("/api/sessions/<session_id>/diagnostic/base")
    def get_base_diagnostic(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        if not base_file:
            return jsonify({"ok": False, "error": "Planilha base ainda não carregada."}), 400
        diagnostic = workbook_loader.diagnose_workbook(base_file)
        return jsonify({"ok": True, "diagnostic": diagnostic})

    @app.get("/api/sessions/<session_id>/references")
    def get_references(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        if not base_file:
            return jsonify({"ok": False, "error": "Planilha base ainda não carregada."}), 400
        references = workbook_loader.extract_reference_accounts(base_file)
        treatments = session_data.get("treatments", {})
        pending = {
            item.get("account"): item
            for item in session_data.get("detection", {}).get("pending_accounts", [])
        }
        additions = {"plano_de_contas": [], "contas_ignoradas": []}
        for account, decision in treatments.items():
            source = pending.get(account, {})
            row = {
                "account": account,
                "description": source.get("description") or "",
                "destination": decision.get("destination") or "",
                "group": decision.get("group") or "",
                "notes": decision.get("notes") or "",
            }
            if decision.get("destination") == "Ignorar":
                additions["contas_ignoradas"].append(row)
            elif decision.get("destination"):
                additions["plano_de_contas"].append(row)
        return jsonify({
            "ok": True,
            "references": {
                "plano_de_contas": {
                    "count": len(references["plano_de_contas"]),
                    "preview": references["plano_de_contas"][:500],
                    "pending_additions": additions["plano_de_contas"],
                },
                "contas_ignoradas": {
                    "count": len(references["contas_ignoradas"]),
                    "preview": references["contas_ignoradas"][:500],
                    "pending_additions": additions["contas_ignoradas"],
                },
            },
        })

    @app.get("/api/sessions/<session_id>/lead/groups")
    def get_lead_groups(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        return jsonify({"ok": True, "groups": LEAD_GROUPS})

    @app.post("/api/sessions/<session_id>/upload/base")
    def upload_base(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404

        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return jsonify({"ok": False, "error": "Arquivo não enviado."}), 400
        if not _is_allowed(uploaded.filename):
            return jsonify({"ok": False, "error": "Extensão não suportada para planilha base."}), 400

        filename = _build_filename(session_id, uploaded.filename)
        file_path = UPLOADS_DIR / filename
        _save_uploaded_file(uploaded, file_path)

        try:
            snapshot = workbook_loader.load_workbook_snapshot(file_path)
        except Exception as exc:
            return jsonify({"ok": False, "error": f"Falha ao ler planilha base: {exc}"}), 400
        session_manager.update_base(session_id, snapshot)
        audit_logger.log(session_id, "INFO", "Planilha base carregada", {
            "file_name": snapshot.file_name,
            "visible_sheets": snapshot.visible_sheets,
            "hidden_sheets": snapshot.hidden_sheets,
            "metrics": snapshot.metrics,
        })
        return jsonify({"ok": True, "snapshot": _upload_snapshot_payload(snapshot)})

    @app.post("/api/sessions/<session_id>/upload/balancete")
    def upload_balancete(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404

        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return jsonify({"ok": False, "error": "Arquivo não enviado."}), 400
        if not _is_allowed(uploaded.filename):
            return jsonify({"ok": False, "error": "Extensão não suportada para balancete."}), 400

        filename = _build_filename(session_id, uploaded.filename)
        file_path = UPLOADS_DIR / filename
        _save_uploaded_file(uploaded, file_path)

        try:
            snapshot = workbook_loader.load_workbook_snapshot(file_path)
        except Exception as exc:
            return jsonify({"ok": False, "error": f"Falha ao ler balancete: {exc}"}), 400
        session_manager.update_balancete(session_id, snapshot)
        audit_logger.log(session_id, "INFO", "Balancete carregado", {
            "file_name": snapshot.file_name,
            "visible_sheets": snapshot.visible_sheets,
            "hidden_sheets": snapshot.hidden_sheets,
            "metrics": snapshot.metrics,
        })
        return jsonify({"ok": True, "snapshot": _upload_snapshot_payload(snapshot)})

    @app.post("/api/sessions/<session_id>/cross")
    def cross_accounts(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        bal_file = (session_data.get("balancete_workbook") or {}).get("file_path")
        if not base_file or not bal_file:
            return jsonify({"ok": False, "error": "Carregue planilha base e balancete antes de cruzar."}), 400

        detection = account_detector.detect_new_accounts(base_file, bal_file)
        updated = session_manager.update_detection(session_id, detection)
        audit_logger.log(session_id, "INFO", "Cruzamento executado", {
            "pending_count": detection["pending_count"],
            "known_accounts": detection["known_accounts"],
            "ignored_accounts": detection["ignored_accounts"],
        })
        return jsonify({"ok": True, "detection": detection, "session": updated})

    @app.get("/api/sessions/<session_id>/treatments")
    def get_treatments(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        accounts = treatment_engine.merge_decisions(
            session_data.get("detection", {}).get("pending_accounts", []),
            session_data.get("treatments", {}),
        )
        return jsonify({"ok": True, "accounts": accounts, "treatments": session_data.get("treatments", {})})

    @app.post("/api/sessions/<session_id>/treatments")
    def save_treatments(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        payload = request.get_json(silent=True) or {}
        decisions = payload.get("treatments") or []
        errors = treatment_engine.validate_decisions(decisions)
        if errors:
            return jsonify({"ok": False, "error": "; ".join(errors)}), 400
        updated = session_manager.save_treatments(session_id, decisions)
        audit_logger.log(session_id, "INFO", "Tratamentos salvos", {"count": len(decisions)})
        return jsonify({"ok": True, "session": updated})

    @app.post("/api/sessions/<session_id>/manual-inputs")
    def save_manual_inputs(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        payload = request.get_json(silent=True) or {}
        manual_inputs = payload.get("manual_inputs", payload)
        if manual_inputs is None:
            manual_inputs = {}
        if not isinstance(manual_inputs, dict):
            return jsonify({"ok": False, "error": "manual_inputs deve ser um objeto JSON."}), 400
        updated = session_manager.save_manual_inputs(session_id, manual_inputs)
        audit_logger.log(session_id, "INFO", "Inputs manuais salvos para simulação em memória", {
            "sections": list(manual_inputs.keys()),
            "status": "MANUAL_INPUTS_SAVED_FOR_MEMORY_SIMULATION",
        })
        return jsonify({
            "ok": True,
            "status": "MANUAL_INPUTS_SAVED_FOR_MEMORY_SIMULATION",
            "manual_inputs": updated.get("manual_inputs", {}),
            "session": updated,
        })

    @app.post("/api/sessions/<session_id>/simulate")
    def simulate(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        bal_file = (session_data.get("balancete_workbook") or {}).get("file_path")
        if not base_file or not bal_file:
            return jsonify({"ok": False, "error": "Carregue planilha base e balancete antes da simulação."}), 400
        simulation = simulation_orchestrator.run(base_file, bal_file, session_data)
        updated = session_manager.update_simulation(session_id, simulation)
        _prewarm_viewer_sheets(session_id, updated, ["Lead", "LALUR", "P&C", "LAIR"])
        audit_logger.log(session_id, "INFO", "Simulação final gerada", {
            "inserted_accounts": simulation["inserted_accounts"],
            "sheet_count": len(simulation["sheets"]),
        })
        return jsonify({"ok": True, "simulation": simulation, "session": updated})

    def _prewarm_viewer_sheets(session_id: str, session_data: dict, sheet_names: list[str]) -> None:
        def worker() -> None:
            base_file = (session_data.get("base_workbook") or {}).get("file_path")
            bal_file = (session_data.get("balancete_workbook") or {}).get("file_path")
            simulation = session_data.get("simulation") or {}
            if not base_file or not bal_file or not simulation.get("sheets"):
                return
            for name in sheet_names:
                try:
                    simulation_key, _ = _simulation_sheet_for(simulation, name)
                    is_lalur_sheet = WorkbookLoader.canonical_key_for_sheet(name) == "LALUR"
                    sheet = simulation_orchestrator.run_sheet(
                        base_file,
                        bal_file,
                        {**session_data, "_viewer_mode": True},
                        simulation_key or name,
                    )
                    if sheet and (sheet.get("rows") or sheet.get("cells")):
                        payload = _sheet_viewer_payload(sheet, max_columns=14 if is_lalur_sheet else 40)
                        session_manager.cache_viewer_sheet(session_id, simulation_key or name, payload)
                except Exception as exc:
                    audit_logger.log(session_id, "WARN", f"Pré-cache viewer falhou para {name}", {"error": str(exc)})

        Thread(target=worker, name=f"viewer-prewarm-{session_id[:8]}", daemon=True).start()

    @app.get("/api/sessions/<session_id>/sheets")
    def list_sheets(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        return jsonify({"ok": True, "sheets": SHEET_NAMES, "simulation": session_data.get("simulation")})

    @app.get("/api/sessions/<session_id>/sheets/<path:sheet_name>")
    def view_sheet(session_id: str, sheet_name: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        simulation = session_data.get("simulation") or {}
        simulation_key, sheet = _simulation_sheet_for(simulation, sheet_name)
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        bal_file = (session_data.get("balancete_workbook") or {}).get("file_path")
        is_lalur_sheet = WorkbookLoader.canonical_key_for_sheet(sheet_name) == "LALUR"
        cached_sheet = _cached_viewer_sheet_for(simulation, simulation_key or sheet_name, sheet_name)
        if cached_sheet:
            return jsonify({"ok": True, "sheet": cached_sheet, "source": "viewer_cache"})
        if sheet and (sheet.get("rows") or sheet.get("cells")):
            return jsonify({"ok": True, "sheet": _sheet_viewer_payload(sheet, max_columns=14 if is_lalur_sheet else 40), "source": "simulation"})
        if is_lalur_sheet and simulation.get("sheets") and base_file and bal_file:
            sheet = simulation_orchestrator.run_sheet(
                base_file,
                bal_file,
                {**session_data, "_viewer_mode": True},
                simulation_key or sheet_name,
            )
            if sheet and (sheet.get("rows") or sheet.get("cells")):
                payload = _sheet_viewer_payload(sheet, max_columns=14)
                session_manager.cache_viewer_sheet(session_id, simulation_key or sheet_name, payload)
                return jsonify({"ok": True, "sheet": payload, "source": "simulation"})
        if base_file and is_lalur_sheet:
            model = workbook_loader.load_sheet_model_for_viewer(base_file, sheet_name, max_columns=14)
            return jsonify({"ok": True, "sheet": model, "source": "base"})
        if simulation.get("sheets") and base_file and bal_file:
            sheet = simulation_orchestrator.run_sheet(
                base_file,
                bal_file,
                {**session_data, "_viewer_mode": True},
                simulation_key or sheet_name,
            )
            payload = _sheet_viewer_payload(sheet, max_columns=40)
            session_manager.cache_viewer_sheet(session_id, simulation_key or sheet_name, payload)
            return jsonify({"ok": True, "sheet": payload, "source": "simulation"})
        if sheet:
            return jsonify({"ok": True, "sheet": sheet, "source": "simulation"})
        if base_file and bal_file and WorkbookLoader.canonical_key_for_sheet(sheet_name) == "LEAD":
            sheet = simulation_orchestrator.run_sheet(base_file, bal_file, {**session_data, "_viewer_mode": True}, sheet_name)
            payload = _sheet_viewer_payload(sheet, max_columns=40)
            session_manager.cache_viewer_sheet(session_id, simulation_key or sheet_name, payload)
            return jsonify({"ok": True, "sheet": payload, "source": "memory_engine"})
        if not base_file:
            return jsonify({"ok": False, "error": "Planilha base ainda não carregada."}), 400
        model = workbook_loader.load_sheet_model(base_file, sheet_name)
        return jsonify({"ok": True, "sheet": model, "source": "base"})

    def _cached_viewer_sheet_for(simulation: dict[str, Any], *names: str | None):
        viewer_sheets = simulation.get("viewer_sheets") or {}
        for name in names:
            if not name:
                continue
            cached = viewer_sheets.get(name)
            if isinstance(cached, dict):
                sheet = cached.get("sheet")
                if sheet and (sheet.get("rows") or sheet.get("cells")):
                    return sheet
            requested_key = WorkbookLoader.canonical_key_for_sheet(name)
            requested_norm = WorkbookLoader._normalize_sheet_name(name)
            for cached_name, cached_payload in viewer_sheets.items():
                if not isinstance(cached_payload, dict):
                    continue
                if WorkbookLoader._normalize_sheet_name(cached_name) != requested_norm:
                    cached_key = WorkbookLoader.canonical_key_for_sheet(cached_name)
                    if not requested_key or cached_key != requested_key:
                        continue
                sheet = cached_payload.get("sheet")
                if sheet and (sheet.get("rows") or sheet.get("cells")):
                    return sheet
        return None

    def _simulation_sheet_for(simulation: dict[str, Any], requested_name: str):
        sheets = simulation.get("sheets") or {}
        if requested_name in sheets:
            return requested_name, sheets[requested_name]
        requested_key = WorkbookLoader.canonical_key_for_sheet(requested_name)
        requested_norm = WorkbookLoader._normalize_sheet_name(requested_name)
        for name, sheet in sheets.items():
            if WorkbookLoader._normalize_sheet_name(name) == requested_norm:
                return name, sheet
            if requested_key and WorkbookLoader.canonical_key_for_sheet(name) == requested_key:
                return name, sheet
        return None, None

    def _sheet_viewer_payload(sheet: dict[str, Any], max_columns: int | None = None) -> dict[str, Any]:
        payload = {**sheet}
        rows = payload.get("rows")
        if max_columns and isinstance(rows, list):
            payload["rows"] = [
                row[:max_columns] if isinstance(row, list) else row
                for row in rows
            ]
            if isinstance(payload.get("max_column"), int):
                payload["max_column"] = min(payload["max_column"], max_columns)
        pending_table = payload.get("pending_formula_table")
        if isinstance(pending_table, list):
            payload["pending_formula_table"] = pending_table[:50]
        totals = payload.get("updated_totals")
        if isinstance(totals, dict):
            totals_payload = {**totals}
            totals_pending = totals_payload.get("pending_formula_table")
            if isinstance(totals_pending, list):
                totals_payload["pending_formula_table"] = totals_pending[:50]
            payload["updated_totals"] = totals_payload
        return payload

    @app.post("/api/sessions/<session_id>/export/xlsx")
    def export_xlsx(session_id: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada."}), 404
        payload = {
            "ok": False,
            "status": "EXPORT_TECHNICALLY_BLOCKED_DURING_MEMORY_PHASE",
            "error": "Export ainda bloqueado nesta fase. Motor em memória validado, materialização em planilha será liberada em etapa futura.",
            "write_validated_released": False,
            "export_generated": False,
        }
        audit_logger.log(session_id, "WARN", "Export bloqueado durante fase de memória", payload)
        return jsonify(payload), 423

    @app.get("/api/sessions/<session_id>/logs")
    def session_logs(session_id: str):
        return jsonify({"ok": True, "logs": audit_logger.read_logs(session_id)})

    @app.get("/downloads/logs/<path:filename>")
    def download_log(filename: str):
        return send_from_directory(LOGS_DIR, filename, as_attachment=True)

    @app.get("/downloads/exports/<path:filename>")
    def download_export(filename: str):
        return send_from_directory(EXPORTS_DIR, filename, as_attachment=True)

    register_easyway_routes(app, UPLOADS_DIR, EXPORTS_DIR)
    register_email_routes(app, session_manager)

    return app


def _is_allowed(filename: str) -> bool:
    suffix = Path(filename).suffix.lower()
    return suffix in ALLOWED_EXTENSIONS


def _build_filename(session_id: str, original_name: str) -> str:
    safe_name = secure_filename(original_name)
    return f"{session_id}_{safe_name}"


def _save_uploaded_file(uploaded, file_path: Path) -> None:
    uploaded.stream.seek(0)
    with file_path.open("wb") as output:
        shutil.copyfileobj(uploaded.stream, output, length=1024 * 1024)


def _upload_snapshot_payload(snapshot) -> dict:
    return {
        "file_name": snapshot.file_name,
        "visible_sheets": snapshot.visible_sheets,
        "hidden_sheets": snapshot.hidden_sheets,
        "metrics": snapshot.metrics,
    }


def _build_ui_summary(session_id: str, session_data: dict, logs: list[dict]) -> dict:
    simulation = session_data.get("simulation") or {}
    sheets = simulation.get("sheets") or {}
    detection = session_data.get("detection") or {}
    treatments = session_data.get("treatments") or {}
    pending = detection.get("pending_accounts") or []
    pending_count = int(detection.get("pending_count") or len(pending) or 0)
    treated_count = sum(1 for item in treatments.values() if (item or {}).get("destination"))
    decided_count = min(treated_count, pending_count) if pending_count else treated_count
    base_metrics = ((session_data.get("base_workbook") or {}).get("metrics") or {})
    bal_metrics = ((session_data.get("balancete_workbook") or {}).get("metrics") or {})
    sheet_summaries = [_sheet_ui_summary(name, sheets.get(name)) for name in SHEET_NAMES]
    simulated_sheets = [item for item in sheet_summaries if item["has_data"]]
    alert_sheets = [item for item in sheet_summaries if item["status"] == "alert"]
    progress = _session_progress(session_data, pending_count, decided_count)
    month = int(session_data.get("month") or 1)
    year = int(session_data.get("year") or 2026)

    return {
        "session_id": session_id,
        "company": session_data.get("company") or "Banco BV",
        "status": session_data.get("status") or "created",
        "state": session_data.get("state") or "",
        "period": {
            "month": month,
            "year": year,
            "label": f"{_month_name(month)} {year}",
            "closing_date": _closing_date_label(month, year),
        },
        "progress": progress,
        "export_blocked": True,
        "write_validated_released": False,
        "formulas_replaced_by_values": 0,
        "manual_inputs": session_data.get("manual_inputs") or {},
        "uploads": {
            "base": bool(session_data.get("base_workbook")),
            "balancete": bool(session_data.get("balancete_workbook")),
            "base_file": (session_data.get("base_workbook") or {}).get("file_name") or "",
            "balancete_file": (session_data.get("balancete_workbook") or {}).get("file_name") or "",
            "base_size_kb": float(base_metrics.get("file_size_kb") or 0),
            "balancete_size_kb": float(bal_metrics.get("file_size_kb") or 0),
            "base_sheets": int(base_metrics.get("sheet_count") or 0),
            "balancete_sheets": int(bal_metrics.get("visible_sheet_count") or bal_metrics.get("sheet_count") or 0),
        },
        "counts": {
            "pending_accounts": pending_count,
            "treated_accounts": treated_count,
            "decided_accounts": decided_count,
            "known_accounts": int(detection.get("known_accounts") or 0),
            "balancete_accounts": int(detection.get("balancete_account_count") or 0),
            "plano_accounts": int(detection.get("plano_account_count") or 0),
            "ignored_accounts": int(detection.get("ignored_accounts") or 0),
            "sheets_total": len(SHEET_NAMES),
            "sheets_with_data": len(simulated_sheets),
            "sheets_alert": len(alert_sheets),
            "inserted_accounts": int(simulation.get("inserted_accounts") or 0),
            "manual_input_sections": len(session_data.get("manual_inputs") or {}),
        },
        "pipeline": _pipeline_ui_summary(session_data, pending_count, decided_count),
        "alerts": _alerts_ui_summary(session_data, pending_count, decided_count, alert_sheets),
        "sheets": sheet_summaries,
        "activity": _activity_ui_summary(logs, session_data),
        "summary_cards": _summary_cards_ui_summary(session_data, sheet_summaries),
    }


def _sheet_ui_summary(name: str, sheet: dict | None) -> dict:
    sheet = sheet or {}
    status = str(sheet.get("status") or "")
    rows_before = int(sheet.get("rows_before") or 0)
    rows_after = int(sheet.get("rows_after") or 0)
    rows = sheet.get("rows") or []
    inserted = len(sheet.get("inserted_accounts") or [])
    updated_totals = sheet.get("updated_totals") or {}
    validation = (
        updated_totals.get("partial_formula_validation")
        or updated_totals.get("formula_validation")
        or updated_totals.get("check_pdd_compare_only")
        or {}
    )
    divergences = int(
        validation.get("divergent_formulas")
        or validation.get("divergences")
        or updated_totals.get("divergences")
        or 0
    )
    calculated = int(
        validation.get("calculated")
        or validation.get("calculated_formulas")
        or updated_totals.get("calculated_formulas")
        or 0
    )
    pending = int(
        validation.get("pending")
        or validation.get("not_calculated_formulas")
        or updated_totals.get("pending_formulas")
        or 0
    )
    has_data = bool(sheet)
    ui_status = "pending"
    if has_data:
        ui_status = "alert" if inserted or divergences or pending or status in {"PARTIAL", "NOT_MIGRATED"} else "ok"
    return {
        "key": _sheet_key(name),
        "title": name,
        "subtitle": _sheet_subtitle(name),
        "status": ui_status,
        "engine_status": status or "PENDING",
        "rows": rows_after or rows_before or len(rows),
        "rows_before": rows_before,
        "rows_after": rows_after,
        "inserted_accounts": inserted,
        "calculated": calculated,
        "pending": pending,
        "divergences": divergences,
        "has_data": has_data,
    }


def _pipeline_ui_summary(session_data: dict, pending_count: int, decided_count: int) -> list[dict]:
    base_done = bool(session_data.get("base_workbook"))
    bal_done = bool(session_data.get("balancete_workbook"))
    crossed = session_data.get("status") in {"crossed", "simulated"}
    treatments_done = crossed and (pending_count == 0 or decided_count >= pending_count)
    simulated = bool(session_data.get("simulation"))
    return [
        _pipeline_step("base", "Base", "Planilha de apuração", base_done),
        _pipeline_step("balancete", "Balancete", "Arquivo mensal", bal_done),
        _pipeline_step("cross", "Cruzamento", "Contas novas", crossed, current=base_done and bal_done and not crossed),
        _pipeline_step("treatments", "Tratamento", f"{decided_count}/{pending_count} decisões", treatments_done, current=crossed and not treatments_done),
        _pipeline_step("simulation", "Simulação", "Motor em memória", simulated, current=treatments_done and not simulated),
    ]


def _pipeline_step(key: str, label: str, note: str, done: bool, current: bool = False) -> dict:
    return {
        "key": key,
        "label": label,
        "note": note,
        "status": "done" if done else ("current" if current else "todo"),
    }


def _alerts_ui_summary(session_data: dict, pending_count: int, decided_count: int, alert_sheets: list[dict]) -> list[dict]:
    alerts: list[dict] = []
    if not session_data.get("base_workbook") or not session_data.get("balancete_workbook"):
        alerts.append({"tone": "warn", "title": "Insumos pendentes", "detail": "Carregue a base e o balancete para iniciar o fluxo real."})
    if pending_count and decided_count < pending_count:
        alerts.append({"tone": "warn", "title": "Tratamento incompleto", "detail": f"{pending_count - decided_count} conta(s) ainda precisam de decisão."})
    if alert_sheets:
        names = ", ".join(item["title"] for item in alert_sheets[:4])
        alerts.append({"tone": "warn", "title": "Sheets com atenção", "detail": names})
    if session_data.get("simulation") and not alerts:
        alerts.append({"tone": "ok", "title": "Simulação pronta", "detail": "Dados exibidos a partir do motor em memória."})
    return alerts


def _activity_ui_summary(logs: list[dict], session_data: dict) -> list[dict]:
    activity = []
    for entry in reversed(logs[-8:]):
        activity.append({
            "time": _short_time(entry.get("timestamp")),
            "level": str(entry.get("level") or "INFO").lower(),
            "title": entry.get("message") or "Evento da sessão",
            "detail": _activity_detail(entry.get("context") or {}),
        })
    if activity:
        return activity[:6]
    return [{
        "time": _short_time(session_data.get("created_at")),
        "level": "info",
        "title": "Sessão criada",
        "detail": "Aguardando insumos reais.",
    }]


def _summary_cards_ui_summary(session_data: dict, sheets: list[dict]) -> list[dict]:
    lookup = {item["title"].upper(): item for item in sheets}
    cards = []
    for title, related in [
        ("LAIR / LEAD", ["LAIR", "LEAD"]),
        ("LALUR", ["LALUR"]),
        ("ISS", ["ISS"]),
        ("P&C", ["P&C", "P&C PGTO"]),
        ("IRPJ / CSLL", ["IRPJ", "CSLL"]),
    ]:
        items = [lookup.get(name.upper()) for name in related if lookup.get(name.upper())]
        done = sum(1 for item in items if item["status"] == "ok")
        alert = sum(1 for item in items if item["status"] == "alert")
        total = len(items) or 1
        cards.append({
            "title": title,
            "progress": round(done / total * 100),
            "status": "alert" if alert else ("ok" if done == total else "pending"),
            "note": f"{done}/{total} sheet(s) sem alerta",
        })
    return cards


def _activity_detail(context: dict) -> str:
    if "pending_count" in context:
        return f"{context.get('pending_count')} pendência(s) detectada(s)."
    if "sheet_count" in context:
        return f"{context.get('sheet_count')} sheet(s) processada(s)."
    if "count" in context:
        return f"{context.get('count')} item(ns)."
    if "file_name" in context:
        return str(context.get("file_name") or "")
    return ""


def _session_progress(session_data: dict, pending_count: int, decided_count: int) -> int:
    score = 0
    crossed = session_data.get("status") in {"crossed", "simulated"}
    if session_data.get("base_workbook"):
        score += 20
    if session_data.get("balancete_workbook"):
        score += 20
    if crossed:
        score += 20
    if crossed and (pending_count == 0 or decided_count >= pending_count):
        score += 20
    elif crossed and pending_count:
        score += round(20 * decided_count / pending_count)
    if session_data.get("simulation"):
        score += 20
    return min(score, 100)


def _month_name(month: int) -> str:
    names = ["", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
    return names[month] if 1 <= month <= 12 else f"Mês {month}"


def _closing_date_label(month: int, year: int) -> str:
    days = [31, 29 if _is_leap_year(year) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    day = days[month - 1] if 1 <= month <= 12 else 31
    return f"{day:02d}/{month:02d}/{year}"


def _is_leap_year(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _short_time(value: str | None) -> str:
    if not value:
        return "agora"
    try:
        return datetime.fromisoformat(value).strftime("%H:%M")
    except ValueError:
        return value[-5:] if len(value) >= 5 else value


def _sheet_key(name: str) -> str:
    return str(name or "").lower().replace("&", "c").replace(" ", "-")


def _sheet_subtitle(name: str) -> str:
    subtitles = {
        "LAIR": "Apuração do Resultado antes do IRPJ e CSLL",
        "LEAD": "Validação das contas de impostos x Apurações",
        "LALUR": "Apuração e ajustes IRPJ / CSLL",
        "ISS": "Apuração do imposto sobre serviços",
        "P&C": "Base de cálculo PIS / COFINS",
        "P&C PGTO": "Pagamentos PIS / COFINS",
        "IRPJ": "Memória de cálculo do IRPJ",
        "CSLL": "Memória de cálculo da CSLL",
    }
    return subtitles.get(str(name).upper(), "Sheet fiscal monitorada")


app = create_app()


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False)
