from __future__ import annotations


EXPECTED_LALUR_MAX_ROW = 2303
EXPECTED_LALUR_FORMULA_TOTAL = 1929

EXPECTED_SOURCE_FAMILY_TOTALS = {
    "Outra formula": 797,
    "Controle de periodo": 7,
    "Amarracao com IRPJ/CSLL": 9,
    "Busca balancete/semestre": 585,
    "Subtotal/soma interna": 322,
    "Integracao CT/OFD": 36,
    "Agrupamento por indice/SUMIF": 133,
    "Conciliacao Check PDD": 36,
    "Entrada LAIR": 4,
}

EXPECTED_KEY_FORMULAS = {
    "G9": "=G10-1",
    "G10": "=YEAR(G8)",
    "G11": '=TEXT(ROUNDUP(MONTH(G8)/6,0),"00")',
    "E17": "=IFERROR(VLOOKUP($B17,SEMESTRE01,20,FALSE),0)",
    "F17": '=IF($G$11="02",IFERROR(VLOOKUP($B17,SEMESTRE02,20,FALSE),0),0)',
    "G17": "=F17+E17",
}

EXPECTED_MAJOR_BLOCKS = [
    {"name": "Adicoes Permanentes", "start": 13, "end": 147},
    {"name": "Exclusoes Permanentes", "start": 151, "end": 225},
    {"name": "Adicoes/Exclusoes Temporarias - Provisoes", "start": 234, "end": 1774},
    {"name": "Adicoes/Exclusoes Temporarias - Valor Justo / MTM", "start": 1775, "end": 2303},
]

