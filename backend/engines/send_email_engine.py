from __future__ import annotations

import html
import os
import re
import smtplib
from datetime import date, datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from functools import lru_cache
from typing import Any

from flask import jsonify, request
from openpyxl import load_workbook


# EMAIL_SEND_PASSWORD = os.environ.get("EMAIL_SEND_PASSWORD", "123")
# SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
# SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
# SMTP_USER = os.environ.get("SMTP_USER", "")
# SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
# SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER)

EMAIL_SEND_PASSWORD = os.environ.get("EMAIL_SEND_PASSWORD", "123")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "elvisjunior994@gmail.com")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "jxxf jlgw ejcy mbvk")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER)

EMAIL_WORKFLOW = {
    "dctf": {"sheet": "DCTF"},
    "ircs": {"sheet": "Email IR-CS"},
    "pis_cofins": {"sheet": "Email P&C"},
}

EMAIL_PREVIEW_CACHE: dict[tuple, dict[str, Any]] = {}


def _is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (email or "").strip()))


def _normalize_recipients(data: Any) -> list[str]:
    if not data:
        return []
    if isinstance(data, str):
        data = [data]
    return [e.strip() for e in data if _is_valid_email(e)]


def _validate_password(password: str) -> bool:
    return (password or "").strip() == EMAIL_SEND_PASSWORD


def _format_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float):
        return (
            f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
    return str(value)


def _safe_float(value: Any) -> float:
    try:
        return round(float(value or 0), 2)
    except Exception:
        return 0.0


def _cell_float(ws: Any, cell: str) -> float:
    return _safe_float(ws[cell].value)


@lru_cache(maxsize=8)
def _load_workbook(file_path: str):
    return load_workbook(file_path, data_only=True, read_only=True)


def _find_sheet(wb: Any, target: str) -> str:
    for sheet in wb.sheetnames:
        if sheet.strip().lower() == target.strip().lower():
            return sheet
    return target


def _render_table(rows: list) -> str:
    if not rows:
        return "<p>Nenhum dado encontrado.</p>"
    header = rows[0]
    body = rows[1:]
    parts = [
        """
    <table style="
        width:100%;
        border-collapse:collapse;
        font-family:Arial;
        font-size:13px;
        margin-top:10px;
    ">
    """,
        "<thead><tr>",
    ]
    for col in header:
        parts.append(
            f"""
        <th style="
            border:1px solid #d1d5db;
            background:#f3f4f6;
            padding:8px;
            text-align:left;
        ">
            {html.escape(_format_cell(col))}
        </th>
        """
        )
    parts.append("</tr></thead><tbody>")
    for row in body:
        parts.append("<tr>")
        for cell in row:
            parts.append(
                f"""
            <td style="
                border:1px solid #e5e7eb;
                padding:8px;
            ">
                {html.escape(_format_cell(cell))}
            </td>
            """
            )
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def _render_email(email_type: str, data: dict, body_text: str = "") -> str:
    if email_type == "dctf":
        return _render_dctf_email(data, body_text)
    title_map = {"ircs": "IRPJ / CSLL", "pis_cofins": "PIS / COFINS"}
    footer = """
    <div style="
        margin-top:24px;
        font-size:12px;
        color:#666;
    ">
        Atenciosamente,<br>
        Gestão Tributária<br>
        Conglomerado Financeiro Votorantim
    </div>
    """
    return f"""
    <div style="
        font-family:Arial,sans-serif;
        font-size:13px;
        color:#111;
        line-height:1.5;
    ">
        {
            f'''
            <div style="margin-bottom:18px">
                {html.escape(body_text)}
            </div>
            '''
            if body_text else ""
        }
        <h2 style="
            margin:0 0 18px 0;
            color:#14213d;
        ">
            {title_map.get(email_type, "")}
        </h2>
        <div style="
            margin-bottom:18px;
            padding:12px;
            background:#f7f7f7;
            border:1px solid #ddd;
            border-radius:6px;
        ">
            <div>
                <strong>Empresa:</strong>
                {html.escape(str(data.get("empresa", "")))}
            </div>
            <div style="margin-top:4px">
                <strong>CNPJ:</strong>
                {html.escape(str(data.get("cnpj", "")))}
            </div>
            <div style="margin-top:4px">
                <strong>Período:</strong>
                {html.escape(str(data.get("periodo", "")))}
            </div>
        </div>
        {_render_table(data.get("rows", []))}
        {footer}
    </div>
    """


def _render_dctf_email(data: dict, body_text: str = "") -> str:
    footer = """
    <div style="
        margin-top:24px;
        font-size:12px;
        color:#666;
    ">
        Atenciosamente,<br>
        Gestão Tributária<br>
        Conglomerado Financeiro Votorantim
    </div>
    """
    html_parts = []
    html_parts.append(
        """
    <div style="
        font-family:Arial,sans-serif;
        font-size:13px;
        color:#111;
        line-height:1.5;
    ">
    """
    )
    if body_text:
        html_parts.append(
            f"""
        <div style="margin-bottom:18px">
            {html.escape(body_text)}
        </div>
        """
        )
    html_parts.append(
        """
        <h2 style="
            margin:0 0 18px 0;
            color:#14213d;
        ">
            DCTF
        </h2>
    """
    )
    html_parts.append(
        f"""
        <div style="
            margin-bottom:18px;
            padding:12px;
            background:#f7f7f7;
            border:1px solid #ddd;
            border-radius:6px;
        ">
            <div>
                <strong>Empresa:</strong>
                {html.escape(str(data.get("empresa", "")))}
            </div>
            <div style="margin-top:4px">
                <strong>CNPJ:</strong>
                {html.escape(str(data.get("cnpj", "")))}
            </div>
            <div style="margin-top:4px">
                <strong>Período:</strong>
                {html.escape(str(data.get("periodo", "")))}
            </div>
        </div>
    """
    )
    for table in data.get("tables", []):
        html_parts.append(
            f"""
        <div style="
            margin-bottom:24px;
            border:1px solid #ddd;
            border-radius:6px;
            overflow:hidden;
        ">
            <div style="
                padding:10px 12px;
                background:#f3f4f6;
                border-bottom:1px solid #ddd;
                font-weight:bold;
                color:#14213d;
            ">
                {html.escape(table.get("title", ""))}
            </div>
            {_render_table(table.get("rows", []))}
        </div>
        """
        )
    html_parts.append(footer)
    html_parts.append("</div>")
    return "".join(html_parts)


def _eomonth(dt: date) -> date | None:
    if not isinstance(dt, date):
        return None
    if dt.month == 12:
        return date(dt.year, 12, 31)
    return date(dt.year, dt.month + 1, 1) - timedelta(days=1)


def _workday(dt: date, days: int = -1) -> date | None:
    if not isinstance(dt, date):
        return None
    current = dt
    count = 0
    direction = 1 if days > 0 else -1
    days = abs(days)
    while count < days:
        current += timedelta(days=direction)
        if current.weekday() < 5:
            count += 1
    return current


def _find_row_by_date(ws: Any, start_row: int, end_row: int, target_date: Any) -> int | None:
    if not target_date:
        return None
    for row in range(start_row, end_row + 1):
        value = ws[f"B{row}"].value
        if isinstance(value, datetime):
            value = value.date()
        if value == target_date:
            return row
    return None


def _build_ircs_data(file_path: str) -> dict:
    wb = _load_workbook(file_path)
    lalur = wb[_find_sheet(wb, "LALUR")]
    ant_ircs = wb[_find_sheet(wb, "ANT-IRCS")]

    empresa = lalur["B1"].value or "Banco Votorantim S.A."
    periodo_cell = lalur["G8"].value
    periodo = (
        periodo_cell.strftime("%b/%Y").upper()
        if isinstance(periodo_cell, date)
        else ""
    )

    c7_date = _cell_float(ant_ircs, "C7")
    vencimento_date = None
    if isinstance(ant_ircs["C7"].value, date):
        c7_date = ant_ircs["C7"].value
        eomonth_date = _eomonth(c7_date)
        vencimento_date = _workday(eomonth_date + timedelta(days=1), -1)
        vencimento = vencimento_date.strftime("%d/%m/%Y") if vencimento_date else ""
    else:
        vencimento = ""

    lookup_date = vencimento_date
    irpj_row = _find_row_by_date(ant_ircs, 14, 25, lookup_date)

    if irpj_row:
        irpj_base_estimativa = _cell_float(ant_ircs, f"J{irpj_row}")
        irpj_base_reducao = _cell_float(ant_ircs, f"F{irpj_row}") - _cell_float(ant_ircs, f"I{irpj_row}")
    else:
        irpj_base_estimativa = 0
        irpj_base_reducao = 0

    tipo_apuracao = "Suspensão/Redução" if irpj_base_estimativa == 0 else "Estimativa"

    if irpj_row:
        if tipo_apuracao == "Estimativa":
            irpj_principal = _cell_float(ant_ircs, f"J{irpj_row}")
        else:
            irpj_principal = _cell_float(ant_ircs, f"F{irpj_row}") - _cell_float(ant_ircs, f"I{irpj_row}")
    else:
        irpj_principal = 0

    if irpj_row and tipo_apuracao == "Suspensão/Redução":
        antecipacao_m = _cell_float(ant_ircs, f"M{irpj_row}")
        antecipacao_n = _cell_float(ant_ircs, f"N{irpj_row}")
        irpj_antecipacao = -round(antecipacao_m + antecipacao_n, 2)
    else:
        irpj_antecipacao = 0

    irpj_irrf = -_cell_float(ant_ircs, f"K{irpj_row}") if irpj_row else 0
    irpj_darf_pago = -_cell_float(ant_ircs, f"M{irpj_row}") if irpj_row else 0
    total_irpj = max(round(irpj_principal + irpj_antecipacao + irpj_irrf + irpj_darf_pago, 2), 0)

    csll_row = _find_row_by_date(ant_ircs, 48, 59, lookup_date)

    if csll_row:
        csll_estimativa = _cell_float(ant_ircs, f"J{csll_row}")
        csll_reducao = _cell_float(ant_ircs, f"G{csll_row}")
    else:
        csll_estimativa = 0
        csll_reducao = 0

    if csll_row:
        csll_principal = _cell_float(ant_ircs, f"J{csll_row}") if tipo_apuracao == "Estimativa" else _cell_float(ant_ircs, f"G{csll_row}")
    else:
        csll_principal = 0

    if csll_row and tipo_apuracao == "Suspensão/Redução":
        antecipacao_m = _cell_float(ant_ircs, f"M{csll_row}")
        antecipacao_n = _cell_float(ant_ircs, f"N{csll_row}")
        csll_antecipacao = -round(antecipacao_m + antecipacao_n, 2)
    else:
        csll_antecipacao = 0

    csll_fonte = -_cell_float(ant_ircs, f"K{csll_row}") if csll_row else 0
    csll_darf_pago = -_cell_float(ant_ircs, f"M{csll_row}") if csll_row else 0
    total_csll = max(round(csll_principal + csll_antecipacao + csll_fonte + csll_darf_pago, 2), 0)

    if tipo_apuracao == "Estimativa":
        status = "Estimativa"
    else:
        if (-irpj_antecipacao > irpj_principal) and (-csll_antecipacao > csll_principal):
            status = "Suspensão"
        else:
            status = "Redução"

    rows = [
        ["Código", "Tributo", "Fato Gerador", "Vencimento / Descrição", "Valor"],
        ["2319", f"IRPJ ({status})", periodo, vencimento, irpj_principal],
        ["", "", "", "( - ) Antecipação", irpj_antecipacao],
        ["", "", "", "( - ) IRRF", irpj_irrf],
        ["", "", "", "( - ) DARF pago", irpj_darf_pago],
        ["", "", "", "Valor a pagar", total_irpj],
        ["2469", f"CSLL ({status})", periodo, vencimento, csll_principal],
        ["", "", "", "( - ) Antecipação", csll_antecipacao],
        ["", "", "", "( - ) CSLL Fonte", csll_fonte],
        ["", "", "", "( - ) DARF pago", csll_darf_pago],
        ["", "", "", "Valor a pagar", total_csll],
    ]
    return {
        "empresa": empresa,
        "cnpj": "59.588.111/0001-03",
        "periodo": periodo,
        "tipo_apuracao": tipo_apuracao,
        "status": status,
        "rows": rows,
    }


def _build_pis_cofins_data(file_path: str) -> dict:
    wb = _load_workbook(file_path)
    lalur = wb[_find_sheet(wb, "LALUR")]
    pc_pgto = wb[_find_sheet(wb, "P&C PGTO")]

    empresa = lalur["B1"].value or "Banco Votorantim S.A."
    periodo_cell = lalur["G8"].value
    periodo = (
        periodo_cell.strftime("%b/%Y").upper()
        if isinstance(periodo_cell, date)
        else ""
    )

    fechamento = _eomonth(periodo_cell) if isinstance(periodo_cell, date) else None

    if isinstance(periodo_cell, date):
        next_month = periodo_cell.replace(day=1) + timedelta(days=32)
        base = next_month.replace(day=21)
        current = base - timedelta(days=1)
        while current.weekday() >= 5:
            current -= timedelta(days=1)
        vencimento = current
    else:
        vencimento = None

    vencimento_str = vencimento.strftime("%d/%m/%Y") if isinstance(vencimento, date) else ""

    pis_row = _find_row_by_date(pc_pgto, 13, 26, fechamento)
    if pis_row:
        pis_d = _cell_float(pc_pgto, f"D{pis_row}")
        pis_e = _cell_float(pc_pgto, f"E{pis_row}")
        pis_f = _cell_float(pc_pgto, f"F{pis_row}")
        pis_g = _cell_float(pc_pgto, f"G{pis_row}")
    else:
        pis_d = pis_e = pis_f = pis_g = 0

    pis = round(pis_d + pis_e, 2)
    pis_fonte = round(-pis_f, 2)
    pis_susp = round(-pis_e, 2)
    pis_dcomp = round(-pis_g, 2)
    total_pis = round(pis + pis_fonte + pis_susp + pis_dcomp, 2)

    cofins_row = _find_row_by_date(pc_pgto, 45, 58, fechamento)
    if cofins_row:
        cofins_d = _cell_float(pc_pgto, f"D{cofins_row}")
        cofins_e = _cell_float(pc_pgto, f"E{cofins_row}")
        cofins_f = _cell_float(pc_pgto, f"F{cofins_row}")
        cofins_g = _cell_float(pc_pgto, f"G{cofins_row}")
    else:
        cofins_d = cofins_e = cofins_f = cofins_g = 0

    cofins = round(cofins_d + cofins_e, 2)
    cofins_fonte = round(-cofins_f, 2)
    cofins_susp = round(-cofins_e, 2)
    cofins_dcomp = round(-cofins_g, 2)
    total_cofins = round(cofins + cofins_fonte + cofins_susp + cofins_dcomp, 2)

    rows = [
        ["Código", "Tributo", "Fato Gerador", "Vencimento", "Valor"],
        ["4574", "PIS", periodo, vencimento_str, pis],
        ["", "", "", "( - ) PIS Fonte", pis_fonte],
        ["", "", "", "( - ) PIS Suspensa", pis_susp],
        ["", "", "", "( - ) DCOMP", pis_dcomp],
        ["", "", "", "Valor a pagar", total_pis],
        ["7987", "COFINS", periodo, vencimento_str, cofins],
        ["", "", "", "( - ) Cofins Fonte", cofins_fonte],
        ["", "", "", "( - ) Cofins Suspensa", cofins_susp],
        ["", "", "", "( - ) DCOMP", cofins_dcomp],
        ["", "", "", "Valor a pagar", total_cofins],
    ]
    return {
        "empresa": empresa,
        "cnpj": "59.588.111/0001-03",
        "periodo": periodo,
        "rows": rows,
    }


def _build_dctf_data(file_path: str) -> dict:
    wb = _load_workbook(file_path)
    lalur = wb[_find_sheet(wb, "LALUR")]
    ant_ircs = wb[_find_sheet(wb, "ANT-IRCS")]
    pc_pgto = wb[_find_sheet(wb, "P&C PGTO")]

    empresa = lalur["B1"].value or "Banco Votorantim S.A."
    periodo_cell = lalur["G8"].value
    periodo = (
        periodo_cell.strftime("%m/%Y") if isinstance(periodo_cell, date) else ""
    )

    fechamento = _eomonth(periodo_cell) if isinstance(periodo_cell, date) else None

    if isinstance(periodo_cell, date):
        eomonth_date = _eomonth(periodo_cell)
        lookup_date = _workday(eomonth_date + timedelta(days=1), -1)
    else:
        lookup_date = None

    irpj_row = _find_row_by_date(ant_ircs, 14, 25, lookup_date)
    if irpj_row:
        irpj_base_estimativa = _cell_float(ant_ircs, f"J{irpj_row}")
        irpj_base_reducao = _cell_float(ant_ircs, f"F{irpj_row}") - _cell_float(ant_ircs, f"I{irpj_row}")
        irrf = -_cell_float(ant_ircs, f"K{irpj_row}")
        darf_irpj = -_cell_float(ant_ircs, f"M{irpj_row}")
        pagamento_irpj_lookup = _cell_float(ant_ircs, f"M{irpj_row}")
    else:
        irpj_base_estimativa = irpj_base_reducao = irrf = darf_irpj = pagamento_irpj_lookup = 0

    regime = "Suspensão/Redução" if irpj_base_estimativa == 0 else "Estimativa"
    irpj_apuracao = irpj_base_estimativa if regime == "Estimativa" else irpj_base_reducao
    debito_irpj = round(irpj_apuracao + irrf, 2)
    if debito_irpj < 0:
        debito_irpj = 0
    pagamento_irpj = round(pagamento_irpj_lookup + darf_irpj, 2)
    balanco_reducao_irpj = "SIM" if regime == "Suspensão/Redução" and debito_irpj > 0 else "NÃO"

    csll_row = _find_row_by_date(ant_ircs, 48, 59, lookup_date)
    if csll_row:
        csll_estimativa = _cell_float(ant_ircs, f"J{csll_row}")
        csll_reducao = _cell_float(ant_ircs, f"G{csll_row}")
        csll_fonte = -_cell_float(ant_ircs, f"K{csll_row}")
        darf_csll = -_cell_float(ant_ircs, f"M{csll_row}")
        pagamento_csll_lookup = _cell_float(ant_ircs, f"M{csll_row}")
    else:
        csll_estimativa = csll_reducao = csll_fonte = darf_csll = pagamento_csll_lookup = 0

    csll_apuracao = csll_estimativa if regime == "Estimativa" else csll_reducao
    debito_csll = round(csll_apuracao + csll_fonte, 2)
    if debito_csll < 0:
        debito_csll = 0
    pagamento_csll = round(pagamento_csll_lookup + darf_csll, 2)
    balanco_reducao_csll = "SIM" if regime == "Suspensão/Redução" and debito_csll > 0 else "NÃO"

    pis_row = _find_row_by_date(pc_pgto, 13, 26, fechamento)
    if pis_row:
        pis_d = _cell_float(pc_pgto, f"D{pis_row}")
        pis_e = _cell_float(pc_pgto, f"E{pis_row}")
        pis_f = _cell_float(pc_pgto, f"F{pis_row}")
        pis_g = _cell_float(pc_pgto, f"G{pis_row}")
    else:
        pis_d = pis_e = pis_f = pis_g = 0

    debito_pis = round(pis_d + pis_e + (-pis_f), 2)
    if debito_pis < 0:
        debito_pis = 0
    pagamento_pis = round(pis_d + pis_e + (-pis_f) + (-pis_g), 2)
    compensacao_pis = round(pis_g, 2)
    suspensao_pis = round(pis_e, 2)

    cofins_row = _find_row_by_date(pc_pgto, 45, 58, fechamento)
    if cofins_row:
        cofins_d = _cell_float(pc_pgto, f"D{cofins_row}")
        cofins_e = _cell_float(pc_pgto, f"E{cofins_row}")
        cofins_f = _cell_float(pc_pgto, f"F{cofins_row}")
        cofins_g = _cell_float(pc_pgto, f"G{cofins_row}")
    else:
        cofins_d = cofins_e = cofins_f = cofins_g = 0

    debito_cofins = round(cofins_d + cofins_e + (-cofins_f), 2)
    if debito_cofins < 0:
        debito_cofins = 0
    pagamento_cofins = round(cofins_d + cofins_e + (-cofins_f) + (-cofins_g), 2)
    compensacao_cofins = round(cofins_g, 2)
    suspensao_cofins = round(cofins_e, 2)

    tables = [
        {
            "title": "IRPJ - Imposto sobre a Renda das Pessoas Jurídicas",
            "rows": [
                ["Código de Receita", "2319-01"],
                ["Débito Apurado", debito_irpj],
                ["Pagamento", pagamento_irpj],
                ["Compensações", ""],
                ["Parcelamento", ""],
                ["Suspensão", ""],
                ["Soma dos Créditos Vinculados", ""],
                ["Balanço de Redução", balanco_reducao_irpj],
            ],
        },
        {
            "title": "CSLL - Contribuição Social s/ Lucro Líquido",
            "rows": [
                ["Código de Receita", "2469-01"],
                ["Débito Apurado", debito_csll],
                ["Pagamento", pagamento_csll],
                ["Compensações", ""],
                ["Parcelamento", ""],
                ["Suspensão", ""],
                ["Soma dos Créditos Vinculados", ""],
                ["Balanço de Redução", balanco_reducao_csll],
            ],
        },
        {
            "title": "PIS/PASEP - Contrib. p/ Programa de Integração Social",
            "rows": [
                ["Código de Receita", "4574-01"],
                ["Débito Apurado", debito_pis],
                ["Pagamento", pagamento_pis],
                ["Compensações", compensacao_pis],
                ["Parcelamento", ""],
                ["Suspensão", suspensao_pis],
                ["Soma dos Créditos Vinculados", ""],
                ["Balanço de Redução", ""],
            ],
        },
        {
            "title": "COFINS - Contribuição p/ Financiamento da Seguridade Social",
            "rows": [
                ["Código de Receita", "7987-01"],
                ["Débito Apurado", debito_cofins],
                ["Pagamento", pagamento_cofins],
                ["Compensações", compensacao_cofins],
                ["Parcelamento", ""],
                ["Suspensão", suspensao_cofins],
                ["Soma dos Créditos Vinculados", ""],
                ["Balanço de Redução", ""],
            ],
        },
    ]
    return {
        "empresa": empresa,
        "cnpj": "59.588.111/0001-03",
        "periodo": periodo,
        "tables": tables,
    }


def _build_email_cache_key(file_path: str, email_type: str) -> tuple:
    import os as _os
    stat = _os.stat(file_path)
    return (file_path, email_type, stat.st_mtime)


def build_structured_data(file_path: str, email_type: str, workflow: dict) -> dict:
    if email_type == "ircs":
        return _build_ircs_data(file_path)
    if email_type == "pis_cofins":
        return _build_pis_cofins_data(file_path)
    if email_type == "dctf":
        return _build_dctf_data(file_path)
    raise Exception("Tipo de e-mail inválido")


def _send_email(subject: str, to: list[str], cc: list[str], html_body: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["From"] = SMTP_FROM
    msg["To"] = ", ".join(to)
    msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))
    recipients = to + cc
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.sendmail(SMTP_FROM, recipients, msg.as_string())


def register_email_routes(app, session_manager) -> None:
    @app.get("/api/sessions/<session_id>/email-preview/<email_type>")
    def email_preview(session_id: str, email_type: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada"}), 404
        if email_type not in EMAIL_WORKFLOW:
            return jsonify({"ok": False, "error": "Tipo inválido"}), 400
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        if not base_file:
            return jsonify({"ok": False, "error": "Planilha de apuração não carregada"}), 400
        workflow = EMAIL_WORKFLOW[email_type]
        cache_key = _build_email_cache_key(base_file, email_type)
        data = EMAIL_PREVIEW_CACHE.get(cache_key)
        if not data:
            data = build_structured_data(base_file, email_type, workflow)
            EMAIL_PREVIEW_CACHE[cache_key] = data
        body = request.args.get("body", "")
        html_content = _render_dctf_email(data, body) if email_type == "dctf" else _render_email(email_type, data, body)
        return jsonify({"ok": True, "data": data, "html": html_content})

    @app.post("/api/sessions/<session_id>/email/<email_type>")
    def send_email(session_id: str, email_type: str):
        session_data = session_manager.read_session(session_id)
        if not session_data:
            return jsonify({"ok": False, "error": "Sessão não encontrada"}), 404
        if email_type not in EMAIL_WORKFLOW:
            return jsonify({"ok": False, "error": "Tipo inválido"}), 400
        payload = request.get_json(silent=True) or {}
        if not _validate_password(payload.get("password")):
            return jsonify({"ok": False, "error": "Senha inválida"}), 401
        base_file = (session_data.get("base_workbook") or {}).get("file_path")
        if not base_file:
            return jsonify({"ok": False, "error": "Planilha de apuração não carregada"}), 400
        to = _normalize_recipients(payload.get("to"))
        cc = _normalize_recipients(payload.get("cc"))
        if not to:
            return jsonify({"ok": False, "error": "Destinatário obrigatório"}), 400
        workflow = EMAIL_WORKFLOW[email_type]
        cache_key = _build_email_cache_key(base_file, email_type)
        data = EMAIL_PREVIEW_CACHE.get(cache_key)
        if not data:
            data = build_structured_data(base_file, email_type, workflow)
            EMAIL_PREVIEW_CACHE[cache_key] = data
        body = payload.get("body", "")
        subject = payload.get("subject", f"Relatório {email_type.upper()}")
        html_body = _render_dctf_email(data, body) if email_type == "dctf" else _render_email(email_type, data, body)
        try:
            _send_email(subject, to, cc, html_body)
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500
        return jsonify({"ok": True, "message": f"E-mail {email_type.upper()} enviado com sucesso"})
