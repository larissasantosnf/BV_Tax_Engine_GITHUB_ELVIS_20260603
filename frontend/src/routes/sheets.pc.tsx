import { createFileRoute } from "@tanstack/react-router";
import { Fragment, useMemo, useState } from "react";
import {
  CalendarDays,
  Calculator,
  ChevronDown,
  ChevronRight,
  History,
  Maximize2,
  Minimize2,
  MoreVertical,
  Search,
  Scale,
  X,
} from "lucide-react";
import { RealSheetGate } from "@/components/bv/RealSheetView";
import { AppShell, PageBody, SectionCard } from "@/components/bv/AppShell";
import { CorporateHeader } from "@/components/bv/CorporateHeader";
import { AltCalcBadge } from "@/components/bv/Badges";
import { usePeriod } from "@/lib/period-context";
import type { SheetPayload } from "@/lib/flask-api";
import { cellDisplay, normalizeSheet, plainText } from "@/lib/sheet-shape";
import { cn } from "@/lib/utils";

type PcRow = {
  line: string;
  desc: string;
  mtm?: string;
  cosif?: string;
  atual: string;
  anterior: string;
  diff: string;
  formula?: boolean;
  total?: boolean;
  kind?: "row" | "header" | "subheader" | "note";
  indent?: number;
};

type PcGroup = {
  key: string;
  title: string;
  total: string;
  previous: string;
  diff: string;
  rows: PcRow[];
};

const PC_GROUPS: PcGroup[] = [
  {
    key: "receitas",
    title: "Receitas",
    total: "8.945.738.360,44",
    previous: "4.033.357.652,48",
    diff: "4.912.380.707,96",
    rows: [
      header("RECEITAS OPERACIONAIS", "7100000000000000000000000"),
      row("1", "Rendas de operações crédito", "7110000000000000000000000", "1.348.582.619,37", "1.206.428.566,17", "142.154.053,20"),
      row("2", "Rendas de arrendamento mercantil", "7120000000000000000000000", "0,00", "0,00", "0,00"),
      row("3", "Rendas de câmbio", "7160000000000000000000000", "487.962.999,33", "166.226.995,66", "321.736.003,67"),
      row("4", "Rendas aplicações interfinanceiras de liquidez", "7140000000000000000000000", "164.210.771,23", "120.333.675,47", "43.877.095,76"),
      row("5", "Rendas de títulos e valores mobiliários", "7150000000000000000000000", "6.396.092.314,92", "2.257.641.173,62", "4.138.451.141,30"),
      row("6", "Rendas de prestação de serviços", "7170000000000000000000000", "123.899.425,68", "91.220.201,57", "32.679.224,11"),
      row("7", "Rendas de participações", "7180000000000000000000000", "204.711.570,87", "69.293.739,11", "135.417.831,76"),
      row("8", "Outras rendas operacionais", "7190000000000000000000000", "215.927.522,65", "120.589.034,23", "95.338.488,42"),
      header("RECEITAS NÃO OPERACIONAIS", "7300000000000000000000000"),
      row("9", "Lucros em transações com valores e bens", "7310000000000000000000000", "1.062.799,75", "929.236,48", "133.563,27", false, { indent: 1 }),
      row("10", "Outras receitas não operacionais", "7390000000000000000000000", "3.288.336,64", "695.030,17", "2.593.306,47", false, { indent: 1 }),
      row("01", "( 01 ) TOTAL DAS RECEITAS", "7000000000000000000000000", "8.945.738.360,44", "4.033.357.652,48", "4.912.380.707,96", true),
    ],
  },
  {
    key: "exclusoes",
    title: "Exclusões",
    total: "(345.377.908,34)",
    previous: "(103.685.748,38)",
    diff: "(241.692.159,96)",
    rows: [
      row("9", "Rendas de participações", "7180000000000000000000000", "204.711.570,87", "69.293.739,11", "135.417.831,76"),
      row("10", "Recuperação de créditos baixados como prejuízo", "7192000000000000000000000", "34.194.423,31", "9.721.629,71", "24.472.793,60"),
      row("11", "Reversão de provisão para risco de crédito", "7199200000000000000000000", "95.851.893,05", "421.793,08", "95.430.099,97"),
      row("12", "Reversão de provisões operacionais", "7199500000000000000000000", "10.548.428,65", "23.968.813,09", "(13.420.384,44)"),
      row("13", "Reversão de provisões não operacionais", "7399000000000000000000000", "71.592,46", "279.773,39", "(208.180,93)"),
      row("02", "( 02 ) TOTAL DAS EXCLUSÕES", undefined, "345.377.908,34", "103.685.748,38", "241.692.159,96", true),
    ],
  },
  {
    key: "deducoes",
    title: "Deduções Permitidas",
    total: "(8.256.388.374,24)",
    previous: "(3.199.250.547,71)",
    diff: "(5.057.137.826,53)",
    rows: [
      row("13", "Despesas de captação", "8110000000000000000000000", "1.237.642.542,34", "1.078.523.521,56", "159.119.020,78"),
      subheader("(-) Despesas de ajuste a valor justo (MTM)", undefined, 1),
      sub("13.1", "(+/-) Ajuste ao Valor Justo", "L", "8115010000007010102000000"),
      sub("13.2", "(+/-) Ajuste ao Valor Justo", "L", "8115010000007020102000000", "1.524.654,43"),
      sub("13.3", "(+/-) Ajuste ao Valor Justo", "L", "8115010000007030102000000"),
      sub("13.4", "(+/-) Ajuste ao Valor Justo", "L", "8115010000007030104000000", "130.858,61"),
      sub("13.5", "(+/-) Ajuste ao Valor Justo", "L", "8118200000001000001000000"),
      row("14", "Despesas de obrigações p/ empréstimos e repasses", "8120000000000000000000000", "130.808.210,46", "(24.081.583,35)", "154.889.793,81"),
      subheader("(-) Despesas de ajuste a valor de justo - MTM", undefined, 1),
      sub("14.1", "(+/-) Ajuste ao Valor Justo", "A", "8124000000002000003000000"),
      row("15", "Prejuízos com títulos de renda fixa", "8152000000000000000000000", "75.759.385,78", "288.220,39", "75.471.165,39"),
      row("16", "Prejuízos com títulos de renda variável", "8153000000000000000000000", "0,00", "12.234,73", "(12.234,73)"),
      subheader("(-) Perdas com operações em ações", undefined, 1),
      sub("16.1", "Ações de companhias abertas - day trade", undefined, "8153000000001000002000000"),
      sub("16.2", "Ações de companhias abertas indedutível", undefined, "8153000000000000001000000"),
      sub("16.3", "Ações de companhias abertas", undefined, "8153000000001000001000000"),
      sub("16.4", "Prejuízo na venda de ações", undefined, "8153000000002000001000000"),
      sub("16.5", "(-) Realização - FIP BV Multi", undefined, "8153000000003000002000000"),
      subheader("Prejuízos em operações com ações", undefined, 1),
      row("16", "Despesas em operações com derivativos", "8155000000000000000000000", "5.993.944.195,37", "2.010.549.867,81", "3.983.394.327,56"),
      subheader("(-) Despesas de ajuste a valor justo - MTM", undefined, 1),
      subheader("SWAP RDAS. DE SWAP LIG-VLR MERC.", undefined, 2),
      sub("16.1", "Ajuste ao Valor Justo - No País", "B", "8155011000001010002000000", "0,00"),
      sub("16.2", "Ajuste ao Valor Justo - No País", "B", "8155011000001020002000000", "48.397.796,16"),
      sub("16.3", "Ajuste ao Valor Justo - No País", "B", "8155011000001030001000000", "70.934,53"),
      sub("16.4", "Ajuste ao Valor Justo - No País", "B", "8155011000002010002000000", "(51.282,89)"),
      sub("16.5", "Ajuste ao Valor Justo - TERMO", "E", "8155021000002020000000000", "547.556,00"),
      sub("16.6", "DDI - Ajuste Negativo Valor Mercado", "D", "8155031000003010002000000", "0,00"),
      sub("16.7", "FUTURO DI - MERCADO", "D", "8155031000003010003000000", "0,00"),
      sub("16.8", "FUTURO IPCA - MERCADO", "D", "8155031000004020001000000", "3.253.279,13"),
      sub("16.9", "(-) Futuro de US Treasury Note", undefined, "8155031000005010002000000"),
      sub("16.10", "OPÇÕES DE AÇÕES VLR.MERCADO", "H", "8155039000000000002000000"),
      sub("16.11", "Ajuste ao Valor Justo da Opção", "I", "8155042000003010001000000", "108.763,33"),
      sub("16.12", "OPÇÕES DE BM&F DOL VLR.MERCADO", "I", "8155042000000000001000000", "(261.122,06)"),
      sub("16.13", "OPÇÕES DE BM&F DI VLR.MERCADO", "I", "8155042000000000002000000", "11.148,16"),
      sub("16.14", "(+/-) Aj. VJ da Opção", "I", "8155042000002070001000000"),
      sub("16.15", "(+/-) Aj. VJ da Opção", "I", "8155042000002080001000000", "(1.737.551,34)"),
      sub("16.16", "(+/-) Aj. VJ da Opção", "I", "8155042000002090001000000", "34.345,85"),
      sub("16.17", "NDF Ajuste ao Valor Justo", "J", "8155090000001000001000000"),
      sub("16.18", "NDF Ajuste ao Valor Justo", "J", "8155090000001000002000000", "(61.523.450,68)"),
      sub("16.19", "NDF Ajuste ao Valor Justo", "J", "8155090000001000005000000", "(50.069,91)"),
      sub("16.20", "Contratos de Câmbio - Pronto", "J", "8155002000000000007000000"),
      sub("16.21", "Contratos de Câmbio - Pronto", "J", "8155001000000000008000000", "2.016.303,60"),
      sub("16.22", "Contratos de Câmbio - Futuro", "J", "8155002000000000008000000", "(587.825,30)"),
      sub("16.23", "Contratos de Câmbio - Futuro", "J", "8155001000000000009000000", "1.024.363,68"),
      sub("16.24", "Despesas de Variações Cambiais", undefined, "8199900000003000000000000", "15.382.158,26"),
      sub("16.25", "Resultado Negativo - Cotas Fundos", undefined, "8199900000006020069000000"),
      sub("16.26", "Resultado Negativo Cotas", undefined, "8199900000006020016000000"),
      sub("16.27", "Resultado Negativo - Cotas Fundos", undefined, "8199900000006020055000000"),
      sub("16.28", "De Operações de Crédito (Vinculadas Cessão)", undefined, "8191210000000000001000000", "25.418,72"),
      sub("16.29", "De Operações de Crédito (Vinculadas Cessão)", undefined, "8191210000000000002000000", "88.481.980,65"),
      header("PERDA COM CESSÃO"),
      sub("17.1", "Perda com Cessão - Varejo", undefined, "8191510000000000001000000"),
      sub("17.2", "Perda com Cessão - Atacado", undefined, "8191510000000000003000000"),
      row("17", "Perda com cessão - WO", "Inserção manual carteira prejuízo", "574.943.219,36", "1.834.539,00", "573.108.680,36"),
      sub("17.3", "Perda Ativos Fin e Merc. Deriv VNP", undefined, "8199900000006020008000000"),
      row("18", "Outras operações com características de...", "8199318000000000000000000", "(2.276.053,75)", "(1.997,03)", "(2.274.056,72)"),
      sub("18.1", "Ajuste Negativo Debêntures - Pós-Fixado", "L", "8199318000001000001000000", "2.276.053,75"),
      row("19", "(-) Instrumentos elegíveis a capital complementar", "8199443200000000000000000", "(202.418.378,09)", "(1.321.126,13)", "(201.097.251,96)"),
      sub("19.1", "(+/-) AVJ Hedge Insts Capital Complement", "L", "8199443200000000001000000", "(10.172.043,00)"),
      sub("19.2", "(+/-) AVJ Hedge Op de Crédito Varejo", "A", "8199416000000000001000000", "212.590.421,09"),
      header("(-) DESPESAS DE ARRENDAMENTO MERCANTIL"),
      sub("20.1", "(-) Máquinas e Equipamentos Corporate", undefined, "8137020000000000003000000"),
      row("21", "(-) Desp. descontos concedidos renegociações", "8195200000000000000000000", "132.309.964,60", "99.190.663,41", "33.119.301,19"),
      sub("21.1", "(-) Empréstimos e Títulos Descontados", undefined, "8195210000000000002000000", "47.908,32"),
      sub("21.2", "Desc. Concedido Financiamentos Varejo", undefined, "8195210000000000005000000", "121.336.820,68"),
      sub("21.3", "Empréstimos e Títulos Descontados Varejo", undefined, "8195210000000000006000000", "10.925.235,60"),
      row("03", "( 03 ) TOTAL DAS DEDUÇÕES", undefined, "8.256.388.374,24", "3.199.250.547,71", "5.057.137.826,53", true),
    ],
  },
  {
    key: "legislacao",
    title: "Exclusões Permitidas pela Legislação",
    total: "360.747.210,38",
    previous: "103.716.425,39",
    diff: "257.030.784,99",
    rows: [
      row("18", "Receita de ajuste a valor de mercado", undefined, "330.936.245,33", "97.338.321,91", "233.597.923,42"),
      row("19", "Outras receitas - Lei 9718", undefined, "13.592.213,06", "1.534.642,66", "12.057.570,40"),
      row("20", "Lucro na alienação de ativo permanente", "7315080000000000000000000", "958.117,43", "929.236,48", "28.880,95"),
      row("04", "( 04 ) TOTAL DE OUTRAS ADIÇÕES / EXCLUSÕES", undefined, "360.747.210,38", "103.716.425,39", "257.030.784,99", true),
    ],
  },
  {
    key: "outras",
    title: "Outras Adições / (Exclusões)",
    total: "958.117,43",
    previous: "929.236,48",
    diff: "28.880,95",
    rows: [
      row("21", "Lucro na alienação ativo permanente - investimento", "7315090000001000001000000", "0,00", "0,00", "0,00"),
      row("22", "Lucro na alienação de ativo não financ. mantido para venda", "7315080000000000000000000", "958.117,43", "929.236,48", "28.880,95"),
      row("05", "( 05 ) TOTAL DE OUTRAS ADIÇÕES / (EXCLUSÕES)", undefined, "958.117,43", "929.236,48", "28.880,95", true),
    ],
  },
  {
    key: "base",
    title: "Base de Cálculo e Apuração PIS/COFINS",
    total: "809.928.613,97",
    previous: "622.913.559,55",
    diff: "187.015.054,42",
    rows: [
      row("23", "Base de cálculo total (sem dedução do ISS)", undefined, "0,00", "627.634.167,48", "(627.634.167,48)"),
      row("24", "PIS = base de cálculo total x 0,65%", undefined, "0,00", "4.079.622,09", "(4.079.622,09)"),
      row("25", "COFINS = base de cálculo total x 4%", undefined, "0,00", "25.105.366,70", "(25.105.366,70)"),
    ],
  },
];

const MTM_ROWS = [
  ["A", "Carteira de Crédito", "200.370.780,42", "212.590.421,09", "12.219.640,67", "-"],
  ["B", "SWAP", "25.584.456,23", "48.417.447,80", "22.832.991,57", "-"],
  ["D", "Futuro DI / DDI / IPCA", "(405.207.787,08)", "3.253.279,13", "408.461.066,21", "-"],
  ["E", "Termo", "(195.017,60)", "547.556,00", "742.573,60", "-"],
  ["I", "Opções", "(2.706.718,98)", "(1.844.416,06)", "862.302,92", "-"],
  ["J", "NDF", "37.714.656,93", "(59.120.678,61)", "(96.835.335,54)", "-"],
  ["K", "Títulos Públicos - TVM", "17.346.994,10", "0,00", "(17.346.994,10)", "-"],
] as const;

const MTM_SECTIONS = [
  {
    title: "Produto - MTM - Carteira",
    rows: [
      ["A", "Carteira de Crédito", "200.370.780,42", "212.590.421,09", "12.219.640,67", "-"],
    ],
    subtotal: "200.370.780,42",
    calculation: "200.370.780,42",
    difference: "-",
  },
  {
    title: "Produto - MTM - Derivativos",
    rows: [
      ["B", "SWAP", "25.584.456,23", "48.417.447,80", "22.832.991,57", "-"],
      ["C", "Hedge Investimento Exterior", "-", "0,00", "0,00", "-"],
      ["D", "Futuro DI / DDI / IPCA", "(405.207.787,08)", "3.253.279,13", "408.461.066,21", "-"],
      ["E", "Termo", "(195.017,60)", "547.556,00", "742.573,60", "-"],
      ["F", "Box Opções", "-", "0,00", "0,00", "-"],
      ["G", "Opções CCB", "-", "0,00", "0,00", "-"],
      ["H", "Opções de Ações", "-", "0,00", "0,00", "-"],
      ["I", "Opções", "(2.706.718,98)", "(1.844.416,06)", "862.302,92", "-"],
      ["J", "NDF", "37.714.656,93", "(59.120.678,61)", "(96.835.335,54)", "-"],
    ],
    subtotal: "(344.810.410,50)",
    calculation: "(344.810.410,50)",
    difference: "-",
  },
  {
    title: "Produto - MTM - TVM",
    rows: [
      ["K", "Títulos Públicos - TVM - 7.1.5 / 8.1.5", "17.346.994,10", "0,00", "(17.346.994,10)", "-"],
      ["L", "Títulos Públicos - TVM - 8.1.1 / 8.1.2", "(6.240.476,21)", "(6.240.476,21)", "0,00", "-"],
      ["M", "Títulos Públicos - TVM - 7.1.4", "-", "0,00", "0,00", "-"],
      ["N", "8199313000000000000000000", "16.394.916,05", "16.394.916,05", "0,00", "-"],
    ],
    subtotal: "27.501.433,94",
    calculation: "27.501.433,94",
    difference: "(0,00)",
  },
] as const;

const HISTORY_MONTHS = ["01/2026", "02/2026", "03/2026"] as const;
const CURRENT_MONTH = "03/2026";

function pcVisibleColumns(monthsOpen: boolean, compareOpen: boolean) {
  return 4 + (monthsOpen ? HISTORY_MONTHS.length : 0) + 1 + (compareOpen ? 3 : 1) + 1;
}

function pcTableMinWidth(monthsOpen: boolean, compareOpen: boolean) {
  return 668 + (monthsOpen ? HISTORY_MONTHS.length * 120 : 0) + (compareOpen ? 334 : 150);
}

const BASE_AUX_SECTIONS: PcGroup[] = [
  {
    key: "base-iss-demais",
    title: "BASE DE CÁLCULO - PIS E COFINS - OBRIGAÇÃO LEGAL - ISS - Demais Serviços",
    total: "271.655,89",
    previous: "192.566,57",
    diff: "79.089,32",
    rows: [
      row("25.1", "PIS = base de cálculo x 0,65%", undefined, "37.973,40", "30.633,95", "7.339,45"),
      sub("25.2", "PIS suspensão ano anterior", undefined, undefined, "0,00"),
      sub("25.3", "PIS suspensão apurado", undefined, "4.9.9.35.20.040000-0 / 8.1.8.40.10.020500-5", "37.973,40"),
      row("25.4", "COFINS = base de cálculo x 4%", undefined, "233.682,49", "188.224,32", "45.458,17"),
      sub("25.5", "COFINS suspensão ano anterior", undefined, undefined, "0,00"),
      sub("25.6", "COFINS suspensão apurado", undefined, "4.9.9.35.20.050000-4 / 8.1.8.40.10.021000-9", "233.682,49"),
      note("Auxiliar: PIS - OL a contabilizar; PIS - OL apurado; PIS - OL conciliação; COFINS - OL a contabilizar; COFINS - OL apurado; COFINS - OL conciliação."),
    ],
  },
  {
    key: "base-iss-fianca",
    title: "BASE DE CÁLCULO - PIS E COFINS - OBRIGAÇÃO LEGAL - ISS - Fiança Bancária",
    total: "0,00",
    previous: "0,00",
    diff: "0,00",
    rows: [
      row("25.7", "PIS = base de cálculo x 0,65%", "4.9.9.35.20.040000-0 / 8.1.8.40.10.020500-5", "0,00", "0,00", "0,00"),
      row("25.8", "COFINS = base de cálculo x 4%", "4.9.9.35.20.050000-4 / 8.1.8.40.10.021000-9", "0,00", "0,00", "0,00"),
    ],
  },
  {
    key: "base-pis-deducao",
    title: "BASE DE CÁLCULO DO PIS (Com dedução do ISS)",
    total: "5.247.802,10",
    previous: "4.043.272,68",
    diff: "1.204.529,42",
    rows: [
      row("26", "Base de cálculo do PIS (com dedução do ISS)", undefined, "809.928.613,97", "622.913.559,55", "187.015.054,42", false, { total: true }),
      row("27", "PIS = BC x 0,65%", "4.9.4.20.90.70.01.006 / 8.1.9.33.00.04.00.004", "5.264.535,99", "4.048.938,14", "1.215.597,85"),
      sub("27.1", "(-) PIS - retenção na fonte reclassificada para o passivo", undefined, undefined, "(16.733,89)"),
      sub("27.2", "(+/-) PIS - lançamentos de meses anteriores", undefined, undefined, "0,00"),
      row("27.3", "PIS a recolher - DARF 4574", undefined, "5.247.802,10", "4.043.272,68", "1.204.529,42", false, { total: true }),
      note("Auxiliar: PIS a contabilizar; PIS a recolher líquido; PIS a recolher conciliação."),
    ],
  },
  {
    key: "base-cofins-deducao",
    title: "BASE DE CÁLCULO DA COFINS (Com dedução do ISS)",
    total: "32.319.911,23",
    previous: "24.890.394,07",
    diff: "7.429.517,16",
    rows: [
      row("28", "Base de cálculo da COFINS (com dedução do ISS)", undefined, "809.928.613,97", "622.913.559,55", "187.015.054,42", false, { total: true }),
      row("29", "COFINS = BC x 4%", "4.9.4.20.90.70.03.009 / 8.1.9.30.00.02.00.000", "32.397.144,56", "24.916.542,38", "7.480.602,18"),
      sub("29.1", "(-) COFINS - retenção na fonte reclassificada para o passivo", undefined, undefined, "(77.233,33)"),
      sub("29.2", "(+/-) COFINS - lançamentos de meses anteriores", undefined, undefined, "0,00"),
      row("29.3", "COFINS a recolher - DARF 7987", undefined, "32.319.911,23", "24.890.394,07", "7.429.517,16", false, { total: true }),
      note("Auxiliar: COFINS a contabilizar; COFINS a recolher líquido; COFINS a recolher conciliação."),
    ],
  },
];

const AUX_SECTIONS: PcGroup[] = [
  {
    key: "quadro-i",
    title: "QUADRO I — Apuração do Resultado em Moedas Estrangeiras em Espécie",
    total: "0,00",
    previous: "0,00",
    diff: "0,00",
    rows: [
      row("Q1", "Rendas disponibilidades em moedas estrangeiras em espécie", "7199100000001000004000000", "0,00", "0,00", "0,00"),
      row("Q2", "Despesas disponibilidades em moedas estrangeiras em espécie", "8191920000004000001000000", "0,00", "0,00", "0,00"),
      row("Q3", "Resultado das operações com moedas estrangeiras em espécie", undefined, "0,00", "0,00", "0,00", false, { total: true }),
      note("(Se negativo, o resultado desse anexo não pode ser deduzido na apuração do PIS/PASEP e da COFINS)"),
    ],
  },
];

const DI_DDI_DAP_SECTION: PcGroup = {
  key: "di-ddi-dap",
  title: "Tabela de Conciliação DI/DDI/DAP",
  total: "809.928.613,97",
  previous: "624.748.098,55",
  diff: "185.180.515,42",
  rows: [
    row("D0", "Base PIS/COFINS", undefined, "809.928.613,97", "624.748.098,55", "185.180.515,42", false, { total: true }),
    sub("D1", "Futuro de Cupom de IPCA (receita)", undefined, "7158031000004010001000000", "(36.183.573,23)"),
    sub("D2", "Futuro de Cupom de IPCA (despesa)", undefined, "8155031000004010002000000", "29.662.118,74"),
    sub("D3", "Futuro de Cupom de IPCA (receita)", undefined, "7158031000004030003000000", "(3.253.279,13)"),
    sub("D4", "Futuro de Cupom de IPCA (despesa)", undefined, "8155031000004030003000000", "3.017.774,97"),
    sub("D5", "FUTURO DE DDI - CONTA 2 (rec)", undefined, "7158031000001000001000000"),
    sub("D6", "Futuro de DDI - Conta 1 (rec)", undefined, "7158031000001000002000000", "(617.388.064,91)"),
    sub("D7", "FUTURO DE DDI - CONTA 2 (desp)", undefined, "8155031000001000001000000"),
    sub("D8", "Futuro DDI - Conta 1 (desp)", undefined, "8155031000001000002000000", "713.640.579,36"),
    sub("D9", "DDI Accrual - Hedge Inv. Exterior (rec)", undefined, "7158031000003010001000000", "(158.082.806,70)"),
    sub("D10", "DDI Accrual - Hedge Inv. Exterior (desp)", undefined, "8155031000003010001000000", "162.058.002,47"),
    sub("D11", "Futuro de Cupom Cambial - DDI (rec)", undefined, "7158031000004030002000000", "(93.056.029,05)"),
    sub("D12", "Futuro de Cupom Cambial - DDI (desp)", undefined, "8155031000004030002000000", "49.335.429,51"),
    sub("D13", "Futuro de DI - Conta 3 (rec)", undefined, "7158031000002000001000000"),
    sub("D14", "Futuro de DI - Conta 1 (rec)", undefined, "7158031000002000002000000", "(1.589.105.176,02)"),
    sub("D15", "Futuro de Taxa Média DI LP (rec)", undefined, "7158031000004030001000000", "(439.700.218,85)"),
    sub("D16", "Futuro de DI - Conta 3 (desp)", undefined, "8155031000002000001000000"),
    sub("D17", "Futuro de DI - Conta 1 (desp)", undefined, "8155031000002000002000000", "1.577.559.966,64"),
    sub("D18", "Futuro de Taxa Média DI LP (desp)", undefined, "8155031000004030001000000", "359.183.776,32"),
    row("D19", "Base sem DI/DDI/DAP", undefined, "(42.311.499,88)", "559.243.014,87", "(601.554.514,75)", false, { total: true }),
    row("D20", "Resultado esperado DAP", undefined, "6.756.958,65", "(942.381,32)", "7.699.339,97", false, { total: true }),
    row("D21", "Resultado esperado DDI", undefined, "(56.507.110,68)", "56.315.135,78", "(112.822.246,46)", false, { total: true }),
    row("D22", "Resultado esperado DI", undefined, "92.061.651,92", "10.132.329,22", "81.929.322,70", false, { total: true }),
    row("D23", "Base Estimada sem JCP", undefined, "0,01", "624.748.098,55", "(624.748.098,54)", false, { total: true }),
  ],
};

export const Route = createFileRoute("/sheets/pc")({
  head: () => ({ meta: [{ title: "P&C — BV Tax Engine" }] }),
  component: PCRoute,
});

function PCRoute() {
  return (
    <RealSheetGate
      name="P&C"
      render={(payload) => <PC payload={payload} />}
    />
  );
}

function row(
  line: string,
  desc: string,
  cosif: string | undefined,
  atual: string,
  anterior: string,
  diff: string,
  total = false,
  options: Partial<PcRow> = {},
): PcRow {
  return { line, desc, cosif, atual, anterior, diff, formula: true, total, kind: "row", ...options };
}

function header(desc: string, cosif?: string): PcRow {
  return {
    line: "",
    desc,
    cosif,
    atual: "",
    anterior: "",
    diff: "",
    formula: false,
    kind: "header",
  };
}

function subheader(desc: string, cosif?: string, indent = 1): PcRow {
  return {
    line: "",
    desc,
    cosif,
    atual: "",
    anterior: "",
    diff: "",
    formula: false,
    kind: "subheader",
    indent,
  };
}

function sub(line: string, desc: string, mtm?: string, cosif?: string, atual = "0,00"): PcRow {
  return row(line, desc, cosif, atual, "0,00", atual === "0,00" ? "0,00" : atual, false, {
    mtm,
    indent: 2,
  });
}

function note(desc: string): PcRow {
  return {
    line: "",
    desc,
    atual: "",
    anterior: "",
    diff: "",
    formula: false,
    kind: "note",
    indent: 1,
  };
}

function hydratePcGroups(payload?: SheetPayload): PcGroup[] {
  if (!payload) return PC_GROUPS;
  const { columns, rows } = normalizeSheet(payload);
  if (!columns.length || !rows.length) return PC_GROUPS;

  const keyByLabel = (pattern: RegExp) =>
    columns.find((c) => pattern.test(String(c.label ?? c.key)))?.key;
  const descKey = keyByLabel(/raz[ãa]o|descri|natureza/i) ?? columns[0]?.key;
  const cosifKey = keyByLabel(/cosif|conta\s*cosif/i);
  const lineKey = keyByLabel(/^linha$|^lin$/i);
  const atualKey =
    keyByLabel(/v\.?\s*atual\b(?!.*anter)|acumulado.*atual|^atual$|^valor$/i) ??
    columns.find((c) => c.align === "right")?.key;
  const anteriorKey = keyByLabel(/v\.?\s*anterior|acumulado.*anterior|anterior/i);
  const diffKey = keyByLabel(/atual\s*x\s*anterior|diferen|varia/i);

  const normalized = rows.map((r) => ({
    raw: r,
    line: lineKey ? normalizeText(plainText(r[lineKey])) : "",
    desc: descKey ? normalizeText(plainText(r[descKey])) : "",
    cosif: cosifKey ? onlyDigits(plainText(r[cosifKey])) : "",
  }));

  const findMatch = (row: PcRow) => {
    const rowCosif = onlyDigits(row.cosif ?? "");
    if (rowCosif.length >= 6) {
      const byCosif = normalized.find((r) => r.cosif === rowCosif);
      if (byCosif) return byCosif.raw;
    }
    const rowDesc = normalizeText(row.desc);
    if (!rowDesc || row.kind === "note") return null;
    return normalized.find((r) =>
      r.desc === rowDesc ||
      (rowDesc.length > 12 && r.desc.includes(rowDesc)) ||
      (r.desc.length > 12 && rowDesc.includes(r.desc)),
    )?.raw ?? null;
  };

  return PC_GROUPS.map((group) => {
    const nextRows = group.rows.map((row) => {
      const match = findMatch(row);
      if (!match) return row;
      return {
        ...row,
        atual: atualKey ? displayCell(match[atualKey]) : row.atual,
        anterior: anteriorKey ? displayCell(match[anteriorKey]) : row.anterior,
        diff: diffKey ? displayCell(match[diffKey]) : row.diff,
      };
    });
    const totalRow = nextRows.find((r) => r.total);
    return {
      ...group,
      rows: nextRows,
      total: totalRow?.atual || group.total,
      previous: totalRow?.anterior || group.previous,
      diff: totalRow?.diff || group.diff,
    };
  });
}

function displayCell(value: unknown): string {
  return cellDisplay(value).text || "—";
}

function onlyDigits(value: string): string {
  return value.replace(/\D/g, "");
}

function normalizeText(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

function PC({ payload }: { payload?: SheetPayload }) {
  const period = usePeriod();
  const groups = useMemo(() => hydratePcGroups(payload), [payload]);
  const [q, setQ] = useState("");
  const [view, setView] = useState<"resumo" | "planilha">("planilha");
  const [monthsOpen, setMonthsOpen] = useState(false);
  const [expanded, setExpanded] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(PC_GROUPS.map((g) => [g.key, g.key === "receitas"])),
  );
  const [diDdiOpen, setDiDdiOpen] = useState(false);
  const [mtmOpen, setMtmOpen] = useState(false);
  const [baseAuxOpen, setBaseAuxOpen] = useState(false);
  const [compareOpen, setCompareOpen] = useState(true);

  const filteredGroups = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return groups;
    return groups.map((group) => ({
      ...group,
      rows: group.rows.filter((r) => `${r.line} ${r.desc} ${r.cosif ?? ""}`.toLowerCase().includes(needle)),
    })).filter((group) => group.rows.length || group.title.toLowerCase().includes(needle));
  }, [groups, q]);

  const allOpen = Object.values(expanded).every(Boolean);
  const toggleAll = () => {
    const next = !allOpen;
    setExpanded(Object.fromEntries(groups.map((g) => [g.key, next])));
  };

  return (
    <AppShell>
      <CorporateHeader
        subtitle="Base de cálculo do PIS / COFINS com histórico mensal, blocos recolhíveis e quadros de conciliação."
        fechamento={period.fechamento}
        back={{ to: "/dashboard", label: "Fechar sheet" }}
      />
      <PageBody>
        <SectionCard
          icon={<Calculator className="h-4 w-4" />}
          title="P&C - BASE DE CÁLCULO DO PIS / COFINS"
          description={
            payload
              ? "Layout operacional preservado; valores preenchidos com a sheet calculada pelo motor."
              : "Layout operacional espelhado na aba P&C."
          }
          noPadding
        >
          <div className="p-4">
            <div className="min-w-0 overflow-hidden rounded-lg border border-slate-200 bg-white">
              <SheetToolbar
                q={q}
                setQ={setQ}
                view={view}
                setView={setView}
                allOpen={allOpen}
                toggleAll={toggleAll}
                diDdiOpen={diDdiOpen}
                setDiDdiOpen={setDiDdiOpen}
                mtmOpen={mtmOpen}
                setMtmOpen={setMtmOpen}
                baseAuxOpen={baseAuxOpen}
                setBaseAuxOpen={setBaseAuxOpen}
                setCompact={() => {
                  setMonthsOpen(false);
                  setCompareOpen(false);
                }}
              />
              {view === "resumo" ? (
                <SummaryGrid groups={filteredGroups} />
              ) : (
                <div className="max-h-[calc(100vh-260px)] overflow-auto">
                  <table
                    className="w-full border-separate border-spacing-0 text-[12px]"
                    style={{ minWidth: pcTableMinWidth(monthsOpen, compareOpen), tableLayout: "fixed" }}
                  >
                    <colgroup>
                      <col style={{ width: 64 }} />
                      <col style={{ width: 310 }} />
                      <col style={{ width: 72 }} />
                      <col style={{ width: 180 }} />
                      {monthsOpen && HISTORY_MONTHS.map((month) => <col key={month} style={{ width: 120 }} />)}
                      <col style={{ width: 150 }} />
                      {compareOpen && <col style={{ width: 34 }} />}
                      {compareOpen && <col style={{ width: 150 }} />}
                      <col style={{ width: 150 }} />
                      <col style={{ width: 42 }} />
                    </colgroup>
                    <thead className="sticky top-0 z-40 bg-white shadow-md [&_th]:bg-inherit">
                      <tr className="border-b border-slate-200 bg-white font-mono text-[10px] text-slate-500">
                        <th className="px-2 py-2" colSpan={4} />
                        {monthsOpen ? (
                          <th className="px-2 py-2 text-center" colSpan={HISTORY_MONTHS.length}>
                            <OutlineButton
                              open
                              onClick={() => setMonthsOpen(false)}
                              title="Recolher meses"
                            />
                            <span className="ml-2 align-middle uppercase tracking-[0.18em]">Meses</span>
                          </th>
                        ) : (
                          null
                        )}
                        <th className="px-2 py-2 text-center">
                          <OutlineButton
                            open={monthsOpen}
                            onClick={() => setMonthsOpen(!monthsOpen)}
                            title={monthsOpen ? "Recolher meses" : "Expandir meses"}
                          />
                        </th>
                        <th className="px-2 py-2 text-center" colSpan={compareOpen ? 3 : 1}>
                          <OutlineButton
                            open={compareOpen}
                            onClick={() => setCompareOpen(!compareOpen)}
                            title={compareOpen ? "Recolher V. Atual x V. Anterior" : "Expandir V. Atual x V. Anterior"}
                          />
                        </th>
                        <th className="px-2 py-2" />
                      </tr>
                      <tr className="border-b border-slate-300 bg-slate-50 font-mono text-[10.5px] uppercase tracking-[0.16em] text-slate-600">
                        <th className="px-3 py-3 text-center">Linha</th>
                        <th className="px-3 py-3 text-left">Descrição</th>
                        <th className="px-3 py-3 text-center">MTM</th>
                        <th className="px-3 py-3 text-center">COSIF</th>
                        {monthsOpen && HISTORY_MONTHS.map((month) => (
                          <th key={month} className="px-3 py-3 text-center">{month}</th>
                        ))}
                        <th className="px-3 py-3 text-center">{CURRENT_MONTH}</th>
                        {compareOpen && <th className="px-1 py-3" />}
                        {compareOpen && <th className="px-3 py-3 text-center">V. Anterior</th>}
                        <th className="px-3 py-3 text-center">V. Atual x V. Anterior</th>
                        <th className="px-2 py-3" />
                      </tr>
                    </thead>
                    <tbody>
                      {filteredGroups.map((group) => (
                        <Fragment key={group.key}>
                          <GroupRows
                            group={group}
                            open={!!expanded[group.key]}
                            monthsOpen={monthsOpen}
                            compareOpen={compareOpen}
                            onToggle={() => setExpanded((s) => ({ ...s, [group.key]: !s[group.key] }))}
                          />
                        </Fragment>
                      ))}
                      <AuxiliaryBlocks sections={AUX_SECTIONS} monthsOpen={monthsOpen} compareOpen={compareOpen} />
                    </tbody>
                  </table>
                </div>
              )}
              <div className="border-t border-slate-200 bg-white px-4 py-2 text-center text-[11px] text-slate-500">
                Exibindo {filteredGroups.length} grupos · período atual {period.label}
              </div>
            </div>

          </div>
          <SheetModal
            open={baseAuxOpen}
            title="Bases auxiliares - ISS / PIS / COFINS"
            onClose={() => setBaseAuxOpen(false)}
          >
            <BaseAuxPanel />
          </SheetModal>
          <SheetModal
            open={diDdiOpen}
            title="Tabela de Conciliação DI/DDI/DAP"
            onClose={() => setDiDdiOpen(false)}
          >
            <AuxiliaryModalTable section={DI_DDI_DAP_SECTION} />
          </SheetModal>
          <SheetModal
            open={mtmOpen}
            title="Produto - MTM - Carteira / Derivativos / TVM"
            onClose={() => setMtmOpen(false)}
          >
            <MtmModalTable />
          </SheetModal>
        </SectionCard>
      </PageBody>
    </AppShell>
  );
}

function SheetToolbar({
  q,
  setQ,
  view,
  setView,
  allOpen,
  toggleAll,
  diDdiOpen,
  setDiDdiOpen,
  mtmOpen,
  setMtmOpen,
  baseAuxOpen,
  setBaseAuxOpen,
  setCompact,
}: {
  q: string;
  setQ: (value: string) => void;
  view: "resumo" | "planilha";
  setView: (value: "resumo" | "planilha") => void;
  allOpen: boolean;
  toggleAll: () => void;
  diDdiOpen: boolean;
  setDiDdiOpen: (value: boolean) => void;
  mtmOpen: boolean;
  setMtmOpen: (value: boolean) => void;
  baseAuxOpen: boolean;
  setBaseAuxOpen: (value: boolean) => void;
  setCompact: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 bg-white px-3 py-3">
      <div className="relative min-w-[210px] flex-1">
        <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Pesquisar descrição ou COSIF"
          className="h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-[12px] text-slate-900 outline-none transition-colors placeholder:text-slate-400 focus:border-primary"
        />
      </div>
      <div className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-[12px] font-semibold text-slate-800">
        <CalendarDays className="h-3.5 w-3.5 text-primary" />
        Abril/2026
      </div>
      <div className="inline-flex h-9 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
        {(["resumo", "planilha"] as const).map((mode) => (
          <button
            key={mode}
            type="button"
            onClick={() => setView(mode)}
            className={cn(
              "rounded-md px-3 text-[11px] font-semibold capitalize transition-colors",
              view === mode ? "bg-primary text-white shadow-sm" : "text-slate-600 hover:text-slate-950",
            )}
          >
            {mode}
          </button>
        ))}
      </div>
      <button
        type="button"
        onClick={toggleAll}
        className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-[11px] font-semibold text-slate-700 hover:border-primary/40"
      >
        {allOpen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
        {allOpen ? "Recolher grupos" : "Expandir grupos"}
      </button>
      <button
        type="button"
        onClick={setCompact}
        className="inline-flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-[11px] font-semibold text-slate-700 hover:border-primary/40"
      >
        <Minimize2 className="h-3.5 w-3.5" />
        Compactar colunas
      </button>
      <button
        type="button"
        onClick={() => setBaseAuxOpen(!baseAuxOpen)}
        className={cn(
          "inline-flex h-9 items-center gap-2 rounded-lg border px-3 text-[11px] font-semibold transition-colors",
          baseAuxOpen ? "border-primary bg-primary text-white" : "border-slate-200 bg-white text-slate-700 hover:border-primary/40",
        )}
        title="Abrir bases auxiliares de ISS, PIS e COFINS"
      >
        <Calculator className="h-3.5 w-3.5" />
        Bases auxiliares
      </button>
      <button
        type="button"
        onClick={() => setDiDdiOpen(!diDdiOpen)}
        className={cn(
          "inline-flex h-9 items-center gap-2 rounded-lg border px-3 text-[11px] font-semibold transition-colors",
          diDdiOpen ? "border-primary bg-primary text-white" : "border-slate-200 bg-white text-slate-700 hover:border-primary/40",
        )}
        title={diDdiOpen ? "Ocultar Tabela de Conciliação DI/DDI/DAP" : "Mostrar Tabela de Conciliação DI/DDI/DAP"}
      >
        <Scale className="h-3.5 w-3.5" />
        DI/DDI/DAP
      </button>
      <button
        type="button"
        onClick={() => setMtmOpen(!mtmOpen)}
        className={cn(
          "inline-flex h-9 items-center gap-2 rounded-lg border px-3 text-[11px] font-semibold transition-colors",
          mtmOpen ? "border-primary bg-primary text-white" : "border-slate-200 bg-white text-slate-700 hover:border-primary/40",
        )}
        title={mtmOpen ? "Ocultar quadros Produto - MTM" : "Mostrar quadros Produto - MTM"}
      >
        <Calculator className="h-3.5 w-3.5" />
        MTM
      </button>
    </div>
  );
}

function OutlineButton({
  open,
  onClick,
  title,
}: {
  open: boolean;
  onClick: () => void;
  title: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="inline-flex h-4 w-4 items-center justify-center border border-slate-400 bg-slate-100 text-slate-700 hover:bg-slate-200"
      title={title}
    >
      {open ? <Minimize2 className="h-2.5 w-2.5" /> : <Maximize2 className="h-2.5 w-2.5" />}
    </button>
  );
}

function GroupRows({
  group,
  open,
  monthsOpen,
  compareOpen,
  onToggle,
}: {
  group: PcGroup;
  open: boolean;
  monthsOpen: boolean;
  compareOpen: boolean;
  onToggle: () => void;
}) {
  return (
    <>
      <tr className="border-b border-slate-200 bg-white">
        <td className="px-3 py-3 text-center">
          <button
            type="button"
            onClick={onToggle}
            className="inline-flex h-6 w-6 items-center justify-center rounded-md text-primary hover:bg-primary-soft"
            title={open ? "Recolher grupo" : "Expandir grupo"}
          >
            {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
        </td>
        <td className="px-3 py-3 font-semibold text-primary" colSpan={3}>{group.title}</td>
        {monthsOpen && HISTORY_MONTHS.map((month, index) => (
          <PcValue key={`${group.key}-${month}`} value={groupHistoryValue(group, index)} calc />
        ))}
        <PcValue value={group.total} />
        <CompareCells previous={group.previous} diff={group.diff} compareOpen={compareOpen} />
        <td className="px-2 py-3 text-center text-slate-400">
          <MoreVertical className="h-4 w-4" />
        </td>
      </tr>
      {open && group.rows.map((r) => <PcDataRow key={`${group.key}-${r.line}-${r.desc}`} row={r} monthsOpen={monthsOpen} compareOpen={compareOpen} />)}
    </>
  );
}

function PcDataRow({ row, monthsOpen, compareOpen }: { row: PcRow; monthsOpen: boolean; compareOpen: boolean }) {
  if (row.kind === "note") {
    return (
      <tr className="border-b border-slate-100 bg-white">
        <td />
        <td colSpan={pcVisibleColumns(monthsOpen, compareOpen) - 1} className="px-3 py-3 text-[11px] italic text-slate-500">
          {row.desc}
        </td>
      </tr>
    );
  }
  if (row.kind === "header" || row.kind === "subheader") {
    return (
      <tr className={cn("border-b border-slate-100", row.kind === "header" ? "bg-blue-50/90" : "bg-slate-50")}>
        <td className="px-3 py-3" />
        <td
          className={cn(
            "px-3 py-3 font-mono text-[11px] font-bold uppercase tracking-[0.16em] text-primary-deep",
            row.kind === "subheader" && "italic text-slate-700",
          )}
          colSpan={3}
          style={{ paddingLeft: `${12 + (row.indent ?? 0) * 16}px` }}
        >
          {row.desc}
        </td>
        {monthsOpen && HISTORY_MONTHS.map((month) => <PcValue key={`${row.desc}-${month}`} value="—" />)}
        <PcValue value={row.atual || "—"} />
        <CompareCells previous={row.anterior || "—"} diff={row.diff || "—"} compareOpen={compareOpen} />
        <td />
      </tr>
    );
  }
  return (
    <tr className={cn("border-b border-slate-100 bg-white", row.total && "bg-blue-50/90 font-bold text-primary-deep")}>
      <td className="px-3 py-3 text-center font-mono text-[11px] font-semibold text-primary">{row.line}</td>
      <td className={cn("px-3 py-3 text-slate-900", row.indent && "text-[11.5px] text-slate-700")} style={{ paddingLeft: `${12 + (row.indent ?? 0) * 16}px` }}>
        {row.desc}
      </td>
      <td className="px-3 py-3 text-center font-mono text-[11px] font-bold text-primary">{row.mtm ?? "—"}</td>
      <td className="px-3 py-3 text-center font-mono text-[11px] tabular-nums text-slate-600">{row.cosif ?? "—"}</td>
      {monthsOpen && HISTORY_MONTHS.map((month, index) => (
        <PcValue key={`${row.line}-${month}`} value={rowHistoryValue(row, index)} calc={row.formula} />
      ))}
      <PcValue value={row.atual} calc={row.formula} />
      <CompareCells previous={row.anterior} diff={row.diff} calc={row.formula} compareOpen={compareOpen} />
      <td className="px-2 py-3 text-center text-slate-300">
        {!row.total && <MoreVertical className="h-4 w-4" />}
      </td>
    </tr>
  );
}

function CompareCells({
  previous,
  diff,
  calc,
  compareOpen,
}: {
  previous: string;
  diff: string;
  calc?: boolean;
  compareOpen: boolean;
}) {
  return (
    <>
      {compareOpen && <td className="border-x border-white bg-white px-1 py-3" />}
      {compareOpen && <PcValue value={previous} calc={calc} />}
      <PcValue value={diff} calc={calc} />
    </>
  );
}

function MtmBlock({ monthsOpen }: { monthsOpen: boolean }) {
  const span = monthsOpen ? 11 : 8;
  return (
    <>
      <tr>
        <td colSpan={span} className="border-y border-slate-200 bg-info-soft/70 px-4 py-3 font-mono text-[12px] font-semibold uppercase tracking-[0.22em] text-primary-deep">
          Produto - MTM - Carteira / Derivativos / TVM
        </td>
      </tr>
      {MTM_ROWS.map(([cod, produto, resultado, adicao, exclusao, outros]) => (
        <tr key={`${cod}-${produto}`} className="border-b border-slate-100 bg-white">
          <td className="px-3 py-3 text-center font-mono text-[11px] font-bold text-primary">{cod}</td>
          <td className="px-3 py-3 text-slate-900">{produto}</td>
          <td className="px-3 py-3 text-center text-primary font-mono font-bold">{cod}</td>
          <td className="px-3 py-3 text-center text-slate-400">MTM</td>
          {monthsOpen && HISTORY_MONTHS.map((month, index) => (
            <PcValue key={`${cod}-${month}`} value={mtmHistoryValue(resultado, index)} calc />
          ))}
          <PcValue value={resultado} calc />
          <PcValue value={adicao} calc />
          <PcValue value={exclusao} calc />
          <td className="px-2 py-3 text-center font-mono text-[12px] text-slate-500">{outros}</td>
        </tr>
      ))}
    </>
  );
}

function BaseAuxPanel() {
  return (
    <div className="grid gap-4">
      {BASE_AUX_SECTIONS.map((section) => (
        <BaseAuxCard key={section.key} section={section} />
      ))}
    </div>
  );
}

function BaseAuxCard({ section }: { section: PcGroup }) {
  const rows = section.rows.filter((r) => r.kind !== "note");
  const notes = section.rows
    .filter((r) => r.kind === "note")
    .flatMap((r) => r.desc.replace("Auxiliar:", "").split(";").map((part) => part.trim()).filter(Boolean));
  const isLegal = section.key.includes("iss");
  return (
    <div className="overflow-hidden rounded-md border border-slate-300 bg-white">
      <div className={cn("px-3 py-2 font-mono text-[11px] font-bold uppercase tracking-[0.12em]", isLegal ? "bg-slate-500 text-white" : "bg-blue-100 text-primary-deep")}>
        {section.title}
      </div>
      <div className={cn("grid gap-4 p-3", notes.length ? "xl:grid-cols-[minmax(0,1fr)_260px]" : "grid-cols-1")}>
        <div className="overflow-hidden border border-slate-200">
          <table className="w-full border-collapse text-[11px]">
            <tbody>
              {rows.map((row) => (
                <tr key={`${section.key}-${row.line}-${row.desc}`} className={cn("border-b border-slate-200 last:border-b-0", isLegal ? "odd:bg-slate-200/80 even:bg-white" : "odd:bg-blue-100/80 even:bg-white")}>
                  <td className="w-12 px-2 py-2 text-center font-mono font-bold text-primary">{row.line}</td>
                  <td className="px-2 py-2 font-semibold text-slate-900">{row.desc}</td>
                  <BaseAccountCells cosif={row.cosif} />
                  <td className="w-36 px-2 py-2 text-right font-mono tabular-nums text-slate-950">{row.atual}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {notes.length > 0 && (
          <div className="space-y-1.5">
            {notes.map((note) => (
              <div key={note} className={cn("flex items-center justify-between gap-2 border border-slate-200 px-2 py-1.5 font-mono text-[10px] font-bold", isLegal ? "bg-slate-200 text-slate-900" : "bg-blue-100 text-primary-deep")}>
                <span className="truncate">{note}</span>
                <span className="shrink-0 text-right tabular-nums">{note.includes("contabilizar") ? "(0,00)" : "-"}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function BaseAccountCells({ cosif }: { cosif?: string }) {
  const [left = "", right = ""] = (cosif ?? "").split(" / ").map((part) => part.trim());
  return (
    <>
      <td className="w-44 px-2 py-2 text-center font-mono text-[10px] tabular-nums text-slate-700">{left || "-"}</td>
      <td className="w-44 px-2 py-2 text-center font-mono text-[10px] tabular-nums text-slate-700">{right || "-"}</td>
    </>
  );
}

function AuxiliaryBlocks({
  sections,
  monthsOpen,
  compareOpen,
  tone = "default",
}: {
  sections: PcGroup[];
  monthsOpen: boolean;
  compareOpen: boolean;
  tone?: "default" | "base" | "di";
}) {
  const span = pcVisibleColumns(monthsOpen, compareOpen);
  const headerClass = cn(
    "border-y-[12px] border-y-white px-4 py-3 font-mono text-[12px] font-semibold uppercase tracking-[0.18em]",
    tone === "base" && "bg-slate-200 text-primary-deep",
    tone === "di" && "bg-blue-100 text-primary-deep",
    tone === "default" && "bg-info-soft/80 text-primary-deep",
  );
  return (
    <>
      {sections.map((section) => (
        <Fragment key={section.key}>
          <tr key={`${section.key}-title`}>
            <td colSpan={span} className={headerClass}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>{section.title}</span>
                {tone !== "default" && (
                  <span className="font-mono text-[10px] tracking-[0.14em] text-slate-600">
                    Atual {section.total} · Anterior {section.previous}
                  </span>
                )}
              </div>
            </td>
          </tr>
          {section.rows.map((r) => (
            <PcDataRow key={`${section.key}-${r.line}-${r.desc}`} row={r} monthsOpen={monthsOpen} compareOpen={compareOpen} />
          ))}
        </Fragment>
      ))}
    </>
  );
}

function SheetModal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/45 p-5">
      <div className="flex max-h-[86vh] w-[min(1180px,96vw)] flex-col overflow-hidden rounded-lg border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-3">
          <div className="font-mono text-[12px] font-bold uppercase tracking-[0.16em] text-primary-deep">{title}</div>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-slate-500 hover:bg-slate-200 hover:text-slate-900"
            title="Fechar"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="overflow-auto p-4">{children}</div>
      </div>
    </div>
  );
}

function AuxiliaryModalTable({ section }: { section: PcGroup }) {
  return (
    <div className="overflow-hidden rounded-md border border-slate-200">
      <table className="w-full min-w-[920px] border-collapse text-[12px]">
        <thead>
          <tr className="border-b border-slate-300 bg-blue-100 font-mono text-[10.5px] uppercase tracking-[0.14em] text-primary-deep">
            <th className="px-3 py-3 text-center">Linha</th>
            <th className="px-3 py-3 text-left">Descrição</th>
            <th className="px-3 py-3 text-center">COSIF</th>
            <th className="px-3 py-3 text-center">Resultado</th>
            <th className="px-3 py-3 text-center">Anterior</th>
            <th className="px-3 py-3 text-center">Diferença</th>
          </tr>
        </thead>
        <tbody>
          {section.rows.map((row) => row.kind === "note" ? (
            <tr key={`${section.key}-${row.desc}`} className="border-t border-slate-200 bg-slate-50">
              <td colSpan={6} className="px-3 py-3 text-[11px] italic text-slate-500">{row.desc}</td>
            </tr>
          ) : (
            <tr key={`${section.key}-${row.line}-${row.desc}`} className={cn("border-b border-slate-100 bg-white", row.total && "bg-blue-50 font-bold text-primary-deep")}>
              <td className="px-3 py-3 text-center font-mono font-bold text-primary">{row.line}</td>
              <td className="px-3 py-3 text-slate-900">{row.desc}</td>
              <td className="px-3 py-3 text-center font-mono text-[11px] text-slate-600">{row.cosif ?? "-"}</td>
              <ModalValue value={row.atual} />
              <ModalValue value={row.anterior} />
              <ModalValue value={row.diff} />
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MtmModalTable() {
  return (
    <div className="space-y-5">
      {MTM_SECTIONS.map((section) => (
        <div key={section.title} className="overflow-hidden rounded-md border border-slate-200">
          <table className="w-full min-w-[820px] border-collapse text-[12px]">
            <thead>
              <tr className="border-b border-slate-300 bg-white font-mono text-[10.5px] uppercase tracking-[0.12em] text-primary-deep">
                <th className="w-14 px-3 py-2 text-center">Cód.</th>
                <th className="px-3 py-2 text-left">{section.title}</th>
                <th className="w-40 px-3 py-2 text-center">Resultado</th>
                <th className="w-40 px-3 py-2 text-center">Adição (Despesa)</th>
                <th className="w-40 px-3 py-2 text-center">Exclusão (Receita)</th>
                <th className="w-28 px-3 py-2 text-center">Outros</th>
              </tr>
            </thead>
            <tbody>
              {section.rows.map(([cod, produto, resultado, adicao, exclusao, outros]) => (
                <tr key={`${cod}-${produto}`} className="border-b border-slate-100 bg-white">
                  <td className="px-3 py-2 text-center font-mono font-bold text-primary">{cod}</td>
                  <td className="px-3 py-2 text-slate-900">{produto}</td>
                  <ModalValue value={resultado} />
                  <ModalValue value={adicao} />
                  <ModalValue value={exclusao} />
                  <td className="px-3 py-2 text-center font-mono text-slate-600">{outros}</td>
                </tr>
              ))}
              {section.subtotal !== section.rows[0]?.[2] && (
                <tr className="border-t border-dotted border-slate-300 bg-white font-bold">
                  <td />
                  <td />
                  <ModalValue value={section.subtotal} />
                  <td />
                  <td />
                  <td />
                </tr>
              )}
              <tr className="bg-blue-50 font-bold text-primary-deep">
                <td />
                <td className="px-3 py-2">Cálculo - IRPJ / CSLL</td>
                <ModalValue value={section.calculation} />
                <td />
                <td />
                <td />
              </tr>
              <tr className="bg-white font-bold">
                <td />
                <td className="px-3 py-2 text-rose-600">Diferença entre as bases</td>
                <td className="px-3 py-2 text-center font-mono text-rose-600">{section.difference}</td>
                <td />
                <td />
                <td />
              </tr>
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

function ModalValue({ value }: { value: string }) {
  const negative = value.includes("(") || value.startsWith("-");
  return (
    <td className={cn("px-3 py-3 text-center font-mono tabular-nums", negative ? "text-rose-700" : "text-slate-950")}>{value}</td>
  );
}

function rowHistoryValue(row: PcRow, index: number) {
  if (row.total) return groupHistorySeed(row.atual, row.anterior, index);
  return groupHistorySeed(row.atual, row.anterior, index);
}

function groupHistoryValue(group: PcGroup, index: number) {
  return groupHistorySeed(group.total, group.previous, index);
}

function mtmHistoryValue(value: string, index: number) {
  return groupHistorySeed(value, value, index);
}

function groupHistorySeed(current: string, previous: string, index: number) {
  if (index === 0) return previous;
  if (index === 1) return softenValue(previous, 0.92);
  return softenValue(current, 0.82);
}

function softenValue(value: string, factor: number) {
  if (value === "-" || value === "—") return value;
  const negative = value.includes("(") || value.startsWith("-");
  const numeric = Number(value.replace(/[().]/g, "").replace(",", ".").replace("-", ""));
  if (!Number.isFinite(numeric)) return value;
  const scaled = numeric * factor;
  const formatted = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(scaled);
  return negative ? `(${formatted})` : formatted;
}

function PcValue({ value, calc }: { value: string; calc?: boolean }) {
  const negative = value.includes("(") || value.startsWith("-");
  return (
    <td className={cn("px-3 py-3 text-center align-middle font-mono text-[12px] tabular-nums", negative ? "text-rose-700" : "text-slate-950")}>
      <span className="inline-flex items-baseline justify-center gap-1 whitespace-nowrap">
        <span>{value}</span>
        {calc && (
          <span className="shrink-0 scale-75 origin-left">
            <AltCalcBadge calc />
          </span>
        )}
      </span>
    </td>
  );
}

function SummaryGrid({ groups }: { groups: PcGroup[] }) {
  return (
    <div className="grid gap-3 p-4 md:grid-cols-2 xl:grid-cols-3">
      {groups.map((group) => (
        <div key={group.key} className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="text-[12px] font-semibold text-slate-900">{group.title}</div>
          <div className="mt-3 font-mono text-[18px] font-bold text-primary-deep">{group.total}</div>
          <div className="mt-2 flex justify-between text-[11px] text-slate-500">
            <span>Anterior {group.previous}</span>
            <span>{group.rows.length} linhas</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function SidePanel({ title, icon, items }: { title: string; icon: React.ReactNode; items: Array<[string, string]> }) {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-200 px-3 py-3 font-semibold text-slate-900">
        {icon}
        {title}
      </div>
      <div className="divide-y divide-slate-100">
        {items.map(([label, status]) => (
          <div key={label} className="flex items-center justify-between px-3 py-3 text-[11px]">
            <span className="text-slate-600">{label}</span>
            <span className="font-mono text-[10px] font-bold text-emerald-600">{status}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function InfoLine({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">{label}</div>
      <div className="mt-0.5 font-medium text-slate-800">{value}</div>
    </div>
  );
}
