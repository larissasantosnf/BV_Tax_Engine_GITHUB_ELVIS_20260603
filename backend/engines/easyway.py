from __future__ import annotations

import io
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import pdfplumber
from flask import jsonify, request, send_from_directory
from werkzeug.utils import secure_filename


# ========== DETECÇÃO DO TIPO DE ARQUIVO ==========
def detectar_tipo_arquivo(pdf_path: str) -> str:
    nome_arquivo = os.path.basename(pdf_path).lower()
    if "irpj" in nome_arquivo:
        return "irpj"
    elif "csll" in nome_arquivo:
        return "csll"
    elif "pis" in nome_arquivo:
        return "pis"
    elif "cofins" in nome_arquivo:
        return "cofins"
    else:
        return "desconhecido"


# ========== EXTRAÇÃO DE METADATA DO PDF ==========
def extrair_metadata(pdf_path: str) -> dict:
    metadata = {
        "titulo": None,
        "data_apuracao": None,
        "empresa": None,
        "cnpj": None,
        "codigo": None,
        "versao": None,
    }
    try:
        with pdfplumber.open(pdf_path) as pdf:
            primeira_pagina = pdf.pages[0]
            texto_pagina = primeira_pagina.extract_text()
            if texto_pagina:
                if "Demonstração do Cálculo de PIS" in texto_pagina:
                    metadata["titulo"] = "Demonstração do Cálculo de PIS"
                elif "Demonstração do Lucro Real" in texto_pagina:
                    metadata["titulo"] = "Demonstração do Lucro Real"
                elif "Demonstração" in texto_pagina:
                    match = re.search(r"Demonstração[^\n]*", texto_pagina)
                    if match:
                        metadata["titulo"] = match.group(0).strip()
                match_data = re.search(r"\((\w+/\d{4})\)", texto_pagina)
                if match_data:
                    metadata["data_apuracao"] = match_data.group(1)
                match_emp = re.search(r"Emp\.\s*:\s*(\d+)", texto_pagina)
                if match_emp:
                    metadata["empresa"] = match_emp.group(1)
                match_cnpj = re.search(r"CNPJ\s*:\s*([\d\.\-/]+)", texto_pagina)
                if match_cnpj:
                    metadata["cnpj"] = match_cnpj.group(1)
                match_versao = re.search(r"Versão\s+([0-9\.a-z]+)", texto_pagina)
                if match_versao:
                    metadata["versao"] = match_versao.group(1)
                match_codigo = re.search(r"\(([A-Z0-9]+)\)", texto_pagina.split("\n")[0])
                if match_codigo:
                    metadata["codigo"] = match_codigo.group(1)
    except Exception as e:
        print(f"Erro ao extrair metadata: {e}")
    return metadata


# ========== FUNÇÃO DE CLASSIFICAÇÃO DE VALORES ==========
def classificar_valor(valor, tipo_arquivo: str, num_cods: int):
    valor_conta = None
    valor_grupo = None
    valor_total = None
    if not valor:
        return valor_conta, valor_grupo, valor_total
    if tipo_arquivo in ["irpj", "csll"]:
        if num_cods == 1:
            valor_total = valor
        elif num_cods == 2:
            valor_grupo = valor
        elif num_cods >= 3:
            valor_conta = valor
    elif tipo_arquivo in ["pis", "cofins"]:
        if num_cods in [1, 2, 3]:
            valor_total = valor
        elif num_cods == 4:
            valor_grupo = valor
        elif num_cods == 5:
            valor_conta = valor
    return valor_conta, valor_grupo, valor_total


# ========== EXTRAÇÃO DO PDF ==========
def extrair_linhas(pdf_path: str) -> list[dict]:
    linhas: list[dict] = []
    with pdfplumber.open(pdf_path) as pdf:
        for pagina in pdf.pages:
            palavras = pagina.extract_words(x_tolerance=2, y_tolerance=2, keep_blank_chars=False)
            linhas_pag: dict = {}
            for p in palavras:
                y = round(p["top"])
                if y not in linhas_pag:
                    linhas_pag[y] = []
                linhas_pag[y].append(p)
            linhas_ordenadas = sorted(linhas_pag.items())
            for idx, (y_pos, itens) in enumerate(linhas_ordenadas):
                itens = sorted(itens, key=lambda x: x["x0"])
                indentacao = itens[0]["x0"] if itens else 0
                texto = " ".join(x["text"] for x in itens)
                tokens = texto.split()
                novo: list[str] = []
                buffer = ""
                for t in tokens:
                    if re.match(r"^[\d\.,\(\)]+$", t):
                        buffer += t
                        if re.search(r"\d,\d{2}\)?$", buffer):
                            novo.append(buffer)
                            buffer = ""
                    else:
                        if buffer:
                            novo.append(buffer)
                            buffer = ""
                        novo.append(t)
                if buffer:
                    novo.append(buffer)
                texto = " ".join(novo)
                if any(
                    x in texto
                    for x in [
                        "Demonstração",
                        "Easy-Way",
                        "Emp.:",
                        "Página:",
                        "Natureza dos Ajustes",
                        "Valor Conta",
                        "Valor do Grupo",
                        "Valor Total",
                        "Detalhamento do Cálculo",
                    ]
                ):
                    continue
                codigo_match = re.match(r"^(\d+(?:\.\d+)*\.?)\s+(.+)", texto)
                if not codigo_match:
                    continue
                codigo = codigo_match.group(1)
                resto = codigo_match.group(2).strip()
                if re.match(r"^\d+$", codigo):
                    codigo += "."
                valores = re.findall(
                    r"(\(\d{1,3}(?:\.\d{3})*,\d{2}\)|\d{1,3}(?:\.\d{3})*,\d{2})", texto
                )
                valor = valores[0] if valores else None
                if valor is None:
                    try:
                        prox_itens = linhas_ordenadas[idx + 1][1]
                        prox_texto = " ".join(x["text"] for x in prox_itens).strip()
                        somente_numero = re.match(r"^\(?\d{1,3}(?:\.\d{3})*,\d{2}\)?$", prox_texto)
                        if somente_numero:
                            valor = prox_texto
                    except Exception:
                        pass
                if valor:
                    if valor.startswith("(") and valor.endswith(")"):
                        valor = "-" + valor[1:-1]
                descricao = resto
                for v in valores:
                    descricao = descricao.replace(v, "")
                descricao = descricao.replace("-", "").strip()
                descricao = re.sub(r"^\(\)", "", descricao).strip()
                linhas.append({
                    "Código": codigo,
                    "Indentação": indentacao,
                    "Descrição": descricao,
                    "Valor": valor,
                })
    return linhas


# ========== CONSTRUIR HIERARQUIA ==========
def construir_hierarquia(linhas: list[dict], tipo_arquivo: str) -> pd.DataFrame:
    df = pd.DataFrame(linhas)
    for col in ["Cod1", "Cod2", "Cod3", "Cod4", "Cod5"]:
        df[col] = None
    df["Valor Conta"] = None
    df["Valor Grupo"] = None
    df["Valor Total"] = None
    hierarchy_stack: list[tuple] = []
    for idx, row in df.iterrows():
        indentacao = row["Indentação"]
        codigo_limpo = row["Código"].rstrip(".")
        valor = row["Valor"]
        while hierarchy_stack and hierarchy_stack[-1][0] >= indentacao:
            hierarchy_stack.pop()
        hierarchy_stack.append((indentacao, codigo_limpo))
        num_cods = len(hierarchy_stack)
        for i in range(num_cods):
            if i < len(hierarchy_stack):
                df.at[idx, f"Cod{i + 1}"] = hierarchy_stack[i][1]
        valor_conta, valor_grupo, valor_total = classificar_valor(valor, tipo_arquivo, num_cods)
        df.at[idx, "Valor Conta"] = valor_conta
        df.at[idx, "Valor Grupo"] = valor_grupo
        df.at[idx, "Valor Total"] = valor_total
    colunas_finais = ["Cod1", "Cod2", "Cod3", "Cod4", "Cod5", "Descrição", "Valor Conta", "Valor Grupo", "Valor Total"]
    return df[colunas_finais]


# ========== PROCESSAMENTO COMPLETO ==========
def process_pdf(pdf_path: str, exports_dir: Path) -> dict:
    tipo_arquivo = detectar_tipo_arquivo(pdf_path)
    metadata = extrair_metadata(pdf_path)
    linhas = extrair_linhas(pdf_path)
    df_final = construir_hierarquia(linhas, tipo_arquivo)

    stem = Path(pdf_path).stem
    excel_filename = f"{stem}_hierarchical.xlsx"
    meta_filename = f"{stem}_metadata.json"
    excel_path = exports_dir / excel_filename
    meta_path = exports_dir / meta_filename

    df_final.to_excel(str(excel_path), index=False)
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    records = df_final.where(df_final.notna(), None).to_dict(orient="records")
    return {
        "tipo_arquivo": tipo_arquivo,
        "row_count": len(records),
        "records": records,
        "metadata": metadata,
        "original_file_name": Path(pdf_path).name,
        "excel_file_name": excel_filename,
        "metadata_file_name": meta_filename,
        "download_url": f"/downloads/easyway/{excel_filename}",
        "metadata_download_url": f"/downloads/easyway/{meta_filename}",
    }


# ========== REGISTRAR ROTAS ==========
def register_easyway_routes(app, uploads_dir: Path, exports_dir: Path) -> None:
    easyway_dir = exports_dir / "easyway"
    easyway_dir.mkdir(parents=True, exist_ok=True)

    @app.post("/api/easyway/process")
    def easyway_process():
        uploaded = request.files.get("file")
        if not uploaded or not uploaded.filename:
            return jsonify({"ok": False, "error": "Arquivo PDF não enviado."}), 400
        if not uploaded.filename.lower().endswith(".pdf"):
            return jsonify({"ok": False, "error": "Apenas arquivos PDF são aceitos."}), 400
        safe_name = secure_filename(uploaded.filename)
        pdf_path = uploads_dir / safe_name
        uploaded.stream.seek(0)
        with pdf_path.open("wb") as out:
            shutil.copyfileobj(uploaded.stream, out, length=1024 * 1024)
        try:
            result = process_pdf(str(pdf_path), easyway_dir)
            return jsonify({"ok": True, "easyway": result})
        except Exception as exc:
            return jsonify({"ok": False, "error": f"Falha ao processar PDF: {exc}"}), 500

    @app.get("/downloads/easyway/<path:filename>")
    def download_easyway(filename: str):
        return send_from_directory(easyway_dir, filename, as_attachment=True)