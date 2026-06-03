from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SESSIONS_DIR = DATA_DIR / "sessions"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"
LOGS_DIR = DATA_DIR / "logs"

HOST = "127.0.0.1"
PORT = 5001

ALLOWED_EXTENSIONS = {".xlsx", ".xlsm", ".xls"}

WORKBOOK_SHEET_CATALOG = {
    "SHEET_01": {
        "display_name": "01",
        "aliases": ["01", "01  Jan-25 Cisão", "01 Jan-25 Cisão"],
        "scope": "current",
        "description": "Balancete do semestre jan-jun.",
    },
    "SHEET_02": {
        "display_name": "02",
        "aliases": ["02"],
        "scope": "current",
        "description": "Balancete do semestre jul-dez.",
    },
    "LAIR": {"display_name": "LAIR", "aliases": ["LAIR"], "scope": "current", "description": "Resultado antes de IRPJ/CSLL."},
    "LEAD": {"display_name": "Lead", "aliases": ["LEAD", "Lead", "Leads"], "scope": "current", "description": "Validação de contas de impostos."},
    "LALUR": {"display_name": "LALUR", "aliases": ["LALUR"], "scope": "current", "description": "Adições, exclusões e controles fiscais."},
    "CHECK_PDD": {"display_name": "Check PDD", "aliases": ["CHECK PDD", "Check PDD"], "scope": "current", "description": "Validação PDD."},
    "ISS": {"display_name": "ISS", "aliases": ["ISS"], "scope": "current", "description": "Apuração ISS."},
    "PC": {"display_name": "P&C", "aliases": ["P&C", "PC", "P & C", "P C"], "scope": "current", "description": "PIS/COFINS."},
    "CESSAO": {"display_name": "Cessão", "aliases": ["CESSÃO", "Cessão", "Cessao", "CESSAO"], "scope": "current", "description": "Cessão de crédito."},
    "CT": {"display_name": "CT", "aliases": ["CT"], "scope": "current", "description": "Crédito tributário."},
    "OFD": {"display_name": "OFD", "aliases": ["OFD"], "scope": "current", "description": "Obrigação fiscal diferida."},
    "IRPJ": {"display_name": "IRPJ", "aliases": ["IRPJ"], "scope": "current", "description": "Apuração IRPJ."},
    "CSLL": {"display_name": "CSLL", "aliases": ["CSLL"], "scope": "current", "description": "Apuração CSLL."},
    "GOODWILL": {"display_name": "Goodwill", "aliases": ["GOODWILL", "Goodwill"], "scope": "current", "description": "Ágio / mais-valia."},
    "EST_IRCS": {"display_name": "EST-IRCS", "aliases": ["EST-IRCS", "EST IRCS", "EST_IRCS"], "scope": "current", "description": "Estimativa IRPJ/CSLL."},
    "CONT": {"display_name": "CONT", "aliases": ["CONT"], "scope": "current", "description": "Contabilização fiscal."},
    "VC1": {"display_name": "VC1", "aliases": ["VC1"], "scope": "current", "description": "Variação cambial 1."},
    "VC2": {"display_name": "VC2", "aliases": ["VC2"], "scope": "current", "description": "Variação cambial 2."},
    "PREV": {"display_name": "PREV", "aliases": ["PREV"], "scope": "current", "description": "Previdência privada."},
    "ANT_IRCS": {"display_name": "ANT-IRCS", "aliases": ["ANT-IRCS", "ANT IRCS", "ANT_IRCS"], "scope": "current", "description": "Antecipação IRPJ/CSLL."},
    "PC_PGTO": {"display_name": "P&C PGTO", "aliases": ["P&C PGTO", "PC PGTO", "P C PGTO"], "scope": "current", "description": "Pagamento PIS/COFINS."},
    "AA": {"display_name": "AA", "aliases": ["AA"], "scope": "current", "description": "Espelho técnico do balancete."},
    "PLANO_CONTAS": {"display_name": "Plano de Contas", "aliases": ["Plano de Contas", "Plano de contas"], "scope": "auxiliary", "description": "Base de contas conhecidas."},
    "CONTAS_IGNORADAS": {"display_name": "Contas Ignorar", "aliases": ["Contas Ignorar", "Contas Ignoradas", "Contas a Ignorar"], "scope": "auxiliary", "description": "Contas excluídas do tratamento."},
    "GERA_LOTE": {"display_name": "GeraLote", "aliases": ["GeraLote", "Gera Lote"], "scope": "future", "description": "Base provável para geração TXT/lote contábil."},
    "LISTA_LOTES": {"display_name": "ListaLotes", "aliases": ["ListaLotes", "Lista Lotes"], "scope": "future", "description": "Catálogo provável de lotes TXT/CONT."},
}

SHEET_NAMES = [
    payload["display_name"]
    for payload in WORKBOOK_SHEET_CATALOG.values()
    if payload["scope"] == "current"
]
OPERATIONAL_TREATMENT_DESTINATIONS = ["Lead", "ISS", "LALUR"]
TREATMENT_DESTINATIONS = [*OPERATIONAL_TREATMENT_DESTINATIONS, "Ignorar"]

LEAD_GROUPS = [
    {"code": "1882550000000000000000000", "name": "CRÉDITOS TRIBUTÁRIOS"},
    {"code": "3098415000000000000000000", "name": "ATIVOS FISCAIS DIFERIDOS DE DIFERENÇA TE"},
    {"code": "3881000000000000000000000", "name": "ATIVO FISCAL DIFERIDO - TRANSIÇÃO LEI 14"},
    {"code": "3881010000000000000000000", "name": "SALDO ACUMULADO NA TRANSIÇÃO - DATA-BASE"},
    {"code": "3881020000000000000000000", "name": "VALOR ACUMULADO DURANTE O EXERCÍCIO DE 2"},
    {"code": "3098410000000000000000000", "name": "CRÉD. TRIBUTÁRIOS DE DIF TEMPORÁRIA-PCLD"},
    {"code": "3098421000000000000000000", "name": "CRÉD TRIB-PROV PASSIVAS-CONT FISC E PREV"},
    {"code": "3098429000000000000000000", "name": "CRÉD TRIB-PROV PASSIVAS-OUTRAS"},
    {"code": "3098430000000000000000000", "name": "CRÉD TRIBUT DIF TEMP-MARCAÇÃO A MERCADO"},
    {"code": "3098440000000000000000000", "name": "CRÉD TRIBUT DE DIF TEMP-OUTROS"},
    {"code": "3098460000000000000000000", "name": "CRÉD TRIBUT DE PREJ FISC ACUM-IMP RENDA"},
    {"code": "3098470000000000000000000", "name": "CRÉD TRIBUT DE BASE NEGATIVA - CSLL"},
    {"code": "6161520000000000001000000", "name": "(+/-) TVM  Inst. Financeira"},
    {"code": "6161530000000000001000000", "name": "(+/-) FIP Capital Ventures"},
    {"code": "6161530000000000002000000", "name": "(+/-) Cotas FIP - Adoção Inicial"},
    {"code": "6161520000000000004000000", "name": "(+/-) Ajuste ao Vlr Justo Res 4.277"},
    {"code": "6161530000000000012000000", "name": "(+/-) Cotas de Fundo em Participações"},
    {"code": "6161530000000000003000000", "name": "(+/-) FIP BV - Multiestratégia"},
    {"code": "6161520000000000007000000", "name": "(+/-) TVM Disp para Venda Transf Categor"},
    {"code": "6161530000000000032000000", "name": "(+/-) MTM Ajuste Temporário FIP"},
    {"code": "6161530000000000006000000", "name": "(+/-) MTM FIP BV Tech"},
    {"code": "6161800000000000009000000", "name": "Reversão - Cotas FIP - Adoção Inicial"},
    {"code": "6161520000000000010000000", "name": "(+/-) Cotas de Fundos Imobiliários"},
    {"code": "6161800000000000017000000", "name": "(+/-) Cotas FII VOTORANTIM BII BTSFII"},
    {"code": "6161530000000000023000000", "name": "(+/-) Cotas FII Securities Master"},
    {"code": "6161530000000000026000000", "name": "(+/-) Cotas FII PATRIMONIAL XII"},
    {"code": "6161520000000000013000000", "name": "(+/-) TVM  Inst. Financeira no País"},
    {"code": "6161530000000000029000000", "name": "(+/-) MTM FIP - Cotados em bolsa"},
    {"code": "6161520000000000014000000", "name": "(+/-) TVM  Inst. Financeira no Exterior"},
    {"code": "6161520000000000015000000", "name": "(+/-) TVM  Inst. não Financeira"},
    {"code": "6161520000000000097000000", "name": "MTM x PE SBS"},
    {"code": "6162005000000000001000000", "name": "(+/-) Swap"},
    {"code": "6162005000000000004000000", "name": "(+/-) Futuros"},
    {"code": "6166000000000000001000000", "name": "(+/-) Derivativos N2 e N3"},
    {"code": "8192500000000000000000000", "name": "(-) DESP. IMP. SERVIÇOS QQ NATUREZA  ISS"},
    {"code": "8193000000000000000000000", "name": "(-) DESPESAS DE CONTRIBUIÇÃO AO COFINS"},
    {"code": "8193300000000000000000000", "name": "(-) DESPESAS DE CONTRIBUIÇÃO AO PISPASEP"},
    {"code": "8942030000000000000000000", "name": "(-) ATIVO FISCAL DIFERIDO"},
]
HIDDEN_REFERENCE_SHEETS = [
    "Plano de Contas",
    "Plano de contas",
    "Contas Ignoradas",
    "Contas Ignoradas ",
    "Contas Ignorar",
    "Contas Ignoradas/Exceções",
    "Contas Ignorar",
    "Contas a Ignorar",
]
