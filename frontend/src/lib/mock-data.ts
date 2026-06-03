/**
 * MOCK DATA — apenas para demonstração visual.
 * NÃO contém regras fiscais reais. NÃO deve ser usado como fonte de verdade.
 * No projeto real, estes objetos serão substituídos pelo retorno do backend Flask.
 */

export type AltCalcFlags = { alt?: boolean; calc?: boolean };
export type CheckStatus = "ok" | "nok" | "neutral";

/* ================ DASHBOARD =================== */
export const dashboardStatus = {
  periodo: "2026",
  fechamento: "30/04/2026",
  simulada: true,
  baseCarregada: true,
  balanceteCarregado: true,
  simulacaoPronta: true,
  exportBloqueado: true,
  contasNovas: 12,
  pendencias: 3,
  progressoValidacao: 78,
};

export const sheetIndex: Array<{
  key: string;
  title: string;
  subtitle: string;
  status: "ok" | "alert" | "pending";
  linhas: number;
  nok?: number;
  to: string;
}> = [
  { key: "lair", title: "LAIR", subtitle: "Apuração do Resultado antes do IRPJ e CSLL", status: "ok", linhas: 14, to: "/sheets/lair" },
  { key: "lead", title: "LEAD", subtitle: "Validação das contas de impostos x Apurações", status: "alert", linhas: 78, nok: 3, to: "/sheets/lead" },
  { key: "lalur", title: "LALUR", subtitle: "Apuração e ajustes IRPJ / CSLL", status: "alert", linhas: 1812, nok: 30, to: "/sheets/lalur" },
  { key: "iss", title: "ISS", subtitle: "Apuração do imposto sobre serviços", status: "ok", linhas: 98, to: "/sheets/iss" },
  { key: "pc", title: "P&C", subtitle: "Base de cálculo PIS / COFINS", status: "ok", linhas: 64, to: "/sheets/pc" },
  { key: "check-pdd", title: "Check PDD", subtitle: "Conciliação de PDD por legado", status: "pending", linhas: 0, to: "/sheets/check-pdd" },
  { key: "irpj", title: "IRPJ", subtitle: "Memória de cálculo do IRPJ", status: "pending", linhas: 0, to: "/sheets/irpj" },
  { key: "csll", title: "CSLL", subtitle: "Memória de cálculo da CSLL", status: "pending", linhas: 0, to: "/sheets/csll" },
];

/* ================ LAIR =================== */
export const lairRows = [
  { kind: "section", label: "APURAÇÕES (PIS / COFINS)" },
  { kind: "row", label: "Apuração - PIS", cosif: "", divergente: true, sem1: { v: "0", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: "-", ant: "-", diff: "-" },
  { kind: "row", label: "Apuração - COFINS", cosif: "", divergente: true, sem1: { v: "0", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: "-", ant: "-", diff: "-" },
  { kind: "row", label: "Apuração - PIS - OL", cosif: "", divergente: true, sem1: { v: "-0", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: "-", ant: "-", diff: "-" },
  { kind: "row", label: "Apuração - COFINS - OL", cosif: "", divergente: true, sem1: { v: "-0", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: "-", ant: "-", diff: "-" },
  { kind: "section", label: "APURAÇÃO DO RESULTADO" },
  { kind: "row", icon: "trend", label: "Receitas Operacionais", cosif: "70000000000000000000", sem1: { v: "24.274.844.281,85", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: { v: "24.274.844.281,85", alt: true, calc: true }, ant: { v: "18.263.144.089,2" }, diff: { v: "6.011.700.192,65", alt: true, calc: true } },
  { kind: "row", icon: "trend-down", label: "Despesas Operacionais", cosif: "80000000000000000000", sem1: { v: "-23.765.844.798,48", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: { v: "-23.765.844.798,48", alt: true, calc: true }, ant: { v: "-17.787.238.299,45" }, diff: { v: "-5.978.606.499,03", alt: true, calc: true } },
  { kind: "row", icon: "equal", label: "Lucro Líquido do exercício", cosif: "", sem1: { v: "508.999.483,37", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: { v: "508.999.483,37", alt: true, calc: true }, ant: { v: "475.905.789,75" }, diff: { v: "33.093.693,62", alt: true, calc: true } },
  { kind: "row", icon: "doc", label: "Despesa de IRPJ / CSLL", cosif: "79400000000000000000", sem1: { v: "523.568.755,56" }, sem2: { v: "-0", alt: true, calc: true }, ac: { v: "523.568.755,56" }, ant: { v: "510.783.671,24" }, diff: { v: "12.785.084,32", alt: true, calc: true } },
  { kind: "row", icon: "doc", label: "Despesa de IRPJ / CSLL", cosif: "89400000000000000000", sem1: { v: "-464.645.471,09", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: { v: "-464.645.471,09", alt: true, calc: true }, ant: { v: "-461.128.035,42" }, diff: { v: "-3.517.435,67", alt: true, calc: true } },
  { kind: "total", icon: "diamond", label: "Lucro líquido antes do IRPJ / CSLL", cosif: "", sem1: { v: "450.076.198,9", alt: true, calc: true }, sem2: { v: "0", alt: true, calc: true }, ac: { v: "450.076.198,9", alt: true, calc: true }, ant: { v: "426.250.153,93" }, diff: { v: "23.826.044,97", alt: true, calc: true } },
] as const;

/* ================ LEAD =================== */
export const leadRows = [
  { kind: "section", label: "ATIVO" },
  { kind: "subtotal", conta: "188255000000000000000000", desc: "CRÉDITOS TRIBUTÁRIOS", balancete: "7.217.676.338,29", apurado: "7.214.723.367,16", diff: "(2.952.971,13)", check: "nok" },
  { conta: "188255000000100000100000", desc: "IR - Prejuízo Fiscal", balancete: "395.986.982,43", apurado: "394.346.442,91", diff: "(1.640.539,52)", check: "nok" },
  { conta: "188255000000200000100000", desc: "CS - Base Negativa", balancete: "343.725.372,49", apurado: "342.412.940,88", diff: "(1.312.431,61)", check: "nok" },
  { conta: "188255000000100000200000", desc: "IR - Ajuste a Mercado de TVM", balancete: "-", apurado: "-", diff: "-", check: "ok" },
  { conta: "188255000000200000200000", desc: "CS - Ajuste a Mercado de TVM", balancete: "-", apurado: "-", diff: "-", check: "ok" },
  { conta: "188255000000100000300000", desc: "IR - Ajuste a Mercado de Derivativos", balancete: "-", apurado: "-", diff: "-", check: "ok" },
  { conta: "188255000000200000300000", desc: "CS - Ajuste a Mercado de Derivativos", balancete: "-", apurado: "-", diff: "-", check: "ok" },
  { conta: "188255000000100000400000", desc: "IR - Provisão de PLR", balancete: "15.278.169,61", apurado: "15.278.169,61", diff: "-", check: "ok" },
  { conta: "188255000000200000400000", desc: "CS - Provisão de PLR", balancete: "12.222.535,69", apurado: "12.222.535,69", diff: "-", check: "ok" },
  { conta: "188255000000100000500000", desc: "IR - Ajuste a Mercado de Oper. Crédito", balancete: "58.491.766,86", apurado: "58.491.766,86", diff: "-", check: "ok" },
  { conta: "188255000000200000500000", desc: "CS - Ajuste a Mercado de Oper. Crédito", balancete: "46.793.413,49", apurado: "46.793.413,49", diff: "-", check: "ok" },
  { conta: "188255000000100000600000", desc: "IR - Provisão para Créd. Liq. Duvidosa", balancete: "3.240.314.931,05", apurado: "3.240.314.931,05", diff: "-", check: "ok" },
  { conta: "188255000000200000600000", desc: "CS - Provisão para Créd. Liq. Duvidosa", balancete: "2.592.251.944,84", apurado: "2.592.251.944,84", diff: "-", check: "ok" },
  { conta: "188255000000100000700000", desc: "IR - Provisão de Contingências Fiscais", balancete: "34.545.182,73", apurado: "34.545.182,73", diff: "-", check: "ok" },
  { conta: "188255000000200000700000", desc: "CS - Provisão de Contingências Fiscais", balancete: "27.636.146,18", apurado: "27.636.146,18", diff: "-", check: "ok" },
  { conta: "188255000000100000800000", desc: "IR - Provisão de Contingências Cíveis", balancete: "49.188.298,35", apurado: "49.188.298,35", diff: "-", check: "ok" },
  { conta: "188255000000200000800000", desc: "CS - Provisão de Contingência Cíveis", balancete: "39.350.638,68", apurado: "39.350.638,68", diff: "-", check: "ok" },
  { conta: "188255000000100000900000", desc: "IR - Provisão de Conting. Trabalhistas", balancete: "36.705.455,99", apurado: "36.705.455,99", diff: "-", check: "ok" },
] as const;

/* ================ LALUR — grupos =================== */
export type LalurGroup = {
  id: string;
  dotColor: "blue" | "green" | "amber" | "purple" | "red";
  title: string;
  description: string;
  pills: Array<{ label: string; value: string; tone?: "danger" | "default" }>;
  stats: { linhas: number; calc: number; checks?: number; nok?: number };
};

export const lalurGroups: LalurGroup[] = [
  {
    id: "ad-perm",
    dotColor: "blue",
    title: "ADIÇÕES PERMANENTES",
    description: "Ajustes permanentes a adicionar",
    pills: [
      { label: "IRPJ - AD. Permanente", value: "-48.186.339,51", tone: "danger" },
      { label: "CSLL - AD. Permanente", value: "-48.186.339,51", tone: "danger" },
    ],
    stats: { linhas: 98, calc: 191 },
  },
  {
    id: "ex-perm",
    dotColor: "green",
    title: "EXCLUSÕES PERMANENTES",
    description: "Ajustes permanentes a excluir",
    pills: [
      { label: "IRPJ - EX. Permanente", value: "0", tone: "danger" },
      { label: "CSLL - EX. Permanente", value: "0", tone: "danger" },
    ],
    stats: { linhas: 57, calc: 100 },
  },
  {
    id: "temp-prov",
    dotColor: "amber",
    title: "ADIÇÕES / EXCLUSÕES TEMPORÁRIAS - PROVISÕES",
    description: "Provisões, checks e reversões temporárias",
    pills: [
      { label: "IRPJ - AD/EX Temporária", value: "-37.888.993,36", tone: "danger" },
      { label: "CSLL - AD/EX Temporária", value: "0", tone: "danger" },
    ],
    stats: { linhas: 1228, calc: 3393, checks: 108, nok: 30 },
  },
  {
    id: "temp-mtm",
    dotColor: "purple",
    title: "ADIÇÕES / EXCLUSÕES TEMPORÁRIAS - VALOR JUSTO PRODUTOS FINANCEIROS",
    description: "Valor justo e produtos financeiros",
    pills: [
      { label: "IRPJ - AD/EX MTM", value: "0", tone: "danger" },
      { label: "CSLL - AD/EX MTM", value: "0", tone: "danger" },
    ],
    stats: { linhas: 429, calc: 1203, checks: 17 },
  },
];

/* ================ ISS =================== */
export const issRows = [
  { cosif: "717100000000000000000000", desc: "RENDAS ADM.FUNDOS INVESTIMENTO", desif: "-", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717700000000000000000000", desc: "RENDAS SERVICOS DE CUSTODIA", desif: "-", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717017000010000010000000", desc: "Confecção de Cadastro", desif: "150801000.05875", atual: "62.791.062", anterior: "62.791.062", diff: "0" },
  { cosif: "717017000010000020000000", desc: "Confecção de Cadastro Credicasa", desif: "150801000.05875", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717017000030000020000000", desc: "Saque no Brasil", desif: "151504000.05891", atual: "37.453,33", anterior: "37.453,33", diff: "0" },
  { cosif: "717017500001000010000000", desc: "Aval e Reaval Bens Recebidos em Garantia", desif: "150807000.05875", atual: "28.768.448", anterior: "28.768.448", diff: "0" },
  { cosif: "717021000010000010000000", desc: "Confecção de Cadastro", desif: "150801000.05875", atual: "524.747,47", anterior: "524.747,47", diff: "0" },
  { cosif: "717021000020000010000000", desc: "Manutenção de Conta Ativa", desif: "150209000.05878", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717021000020000020000000", desc: "Manutenção de Conta CDE", desif: "150209000.05878", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717021000030000010000000", desc: "DOC/TED Pessoal", desif: "151601000.05893", atual: "13.516,2", anterior: "13.516,2", diff: "0" },
  { cosif: "717021500000001000000000", desc: "Concessão de Adiantamentos a Depositante", desif: "151001000.05876", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717029000010000100000000", desc: "Aval e Reaval de Bens Receb em Garantia", desif: "150807000.05875", atual: "370.885", anterior: "370.885", diff: "0" },
  { cosif: "717028000020001000000000", desc: "Importação Edição de Contrato de Câmbio", desif: "151201000.05881", atual: "2.539,05", anterior: "2.539,05", diff: "0" },
  { cosif: "717028000030001000000000", desc: "Transferências no Exterior", desif: "151202000.05882", atual: "0", anterior: "0", diff: "0" },
  { cosif: "717028500010001000000000", desc: "Manutenção de Conta de Câmbio", desif: "150210000.05879", atual: "0", anterior: "0", diff: "0" },
] as const;

/* ================ P&C =================== */
export const pcMain = [
  { kind: "section", label: "RECEITAS OPERACIONAIS" },
  { desc: "Rendas de Operações Crédito", cosif: "711000000000000000000000", v1: "1.348.582.619,37", v2: "1.348.582.619,37", v3: "-" },
  { desc: "Rendas de Arrendamento Mercantil", cosif: "712000000000000000000000", v1: "-", v2: "-", v3: "-" },
  { desc: "Rendas de Câmbio", cosif: "716000000000000000000000", v1: "487.962.999,33", v2: "487.962.999,33", v3: "-" },
  { desc: "Rendas Aplicações Interfinanceiras de Liquidez", cosif: "714000000000000000000000", v1: "164.210.771,23", v2: "164.210.771,23", v3: "-" },
  { desc: "Rendas de Títulos e Valores Mobiliários", cosif: "715000000000000000000000", v1: "6.396.092.314,92", v2: "6.396.092.314,92", v3: "-" },
  { desc: "Rendas de Prestação de Serviços", cosif: "717000000000000000000000", v1: "123.899.425,68", v2: "123.899.425,68", v3: "-" },
  { desc: "Rendas de Participações", cosif: "718000000000000000000000", v1: "204.711.570,87", v2: "204.711.570,87", v3: "-" },
  { desc: "Outras Receitas Operacionais", cosif: "719000000000000000000000", v1: "215.927.522,65", v2: "215.927.522,65", v3: "-" },
  { kind: "section", label: "RECEITAS NÃO OPERACIONAIS" },
  { desc: "Lucros em Transações com Valores e Bens", cosif: "731000000000000000000000", v1: "1.062.799,75", v2: "1.062.799,75", v3: "-" },
  { desc: "Outras Receitas Não Operacionais", cosif: "739000000000000000000000", v1: "3.288.336,64", v2: "3.288.336,64", v3: "-" },
  { kind: "total", desc: "( 01 )  TOTAL DAS RECEITAS", cosif: "70000000000000000000000", v1: "8.945.738.360,44", v2: "8.945.738.360,44", v3: "-" },
  { kind: "section", label: "EXCLUSÕES" },
  { desc: "Rendas de Participações", cosif: "718000000000000000000000", v1: "204.711.570,87", v2: "204.711.570,87", v3: "-" },
  { desc: "Recuperação de Créditos Baixados como Prejuízo", cosif: "719200000000000000000000", v1: "34.194.423,31", v2: "34.194.423,31", v3: "-" },
  { desc: "Reversão de Provisão para Risco de Crédito", cosif: "719920000000000000000000", v1: "95.851.893,05", v2: "95.851.893,05", v3: "-" },
] as const;

export const pcSidePanels = [
  {
    title: "PRODUTO - MTM - Carteira",
    rows: [
      { cod: "A", produto: "Carteira de Crédito", resultado: "200.370.780,42", adicao: "212.590.421,09", exclusao: "12.219.640,67", outros: "-" },
    ],
    calculo: { label: "Cálculo - IRPJ / CSLL", value: "200.370.780,42" },
    diferenca: "-",
    diffTone: "danger" as const,
  },
  {
    title: "PRODUTO - MTM - Derivativos",
    rows: [
      { cod: "B", produto: "SWAP", resultado: "25.584.456,23", adicao: "48.417.447,80", exclusao: "22.832.991,57", outros: "-" },
      { cod: "C", produto: "Hedge Investimento Exterior", resultado: "0,00", adicao: "0,00", exclusao: "0,00", outros: "-" },
      { cod: "D", produto: "Futuro DI / DDI / IPCA", resultado: "(405.207.787,08)", adicao: "3.253.279,13", exclusao: "408.461.066,21", outros: "-" },
      { cod: "E", produto: "Termo", resultado: "(195.017,60)", adicao: "547.556,00", exclusao: "742.573,60", outros: "-" },
      { cod: "F", produto: "Box Opções", resultado: "0,00", adicao: "0,00", exclusao: "0,00", outros: "-" },
      { cod: "G", produto: "Opções CCB", resultado: "0,00", adicao: "0,00", exclusao: "0,00", outros: "-" },
      { cod: "H", produto: "Opções de Ações", resultado: "-", adicao: "0,00", exclusao: "0,00", outros: "-" },
      { cod: "I", produto: "Opções", resultado: "(2.706.718,98)", adicao: "-1.844.416,06", exclusao: "862.302,92", outros: "-" },
      { cod: "J", produto: "NDF", resultado: "37.714.656,93", adicao: "-59.120.678,61", exclusao: "-96.835.335,54", outros: "-" },
    ],
    calculo: { label: "Cálculo - IRPJ / CSLL", value: "(344.810.410,50)" },
    diferenca: "-",
    diffTone: "danger" as const,
  },
  {
    title: "PRODUTO - MTM - TVM",
    rows: [
      { cod: "K", produto: "Títulos Públicos - TVM - 7.1.5 / 8.1.5", resultado: "17.346.994,10", adicao: "0,00", exclusao: "-17.346.994,10", outros: "-" },
      { cod: "L", produto: "Títulos Públicos - TVM - 8.1.1 / 8.1.2", resultado: "(6.240.476,21)", adicao: "-6.240.476,21", exclusao: "0,00", outros: "-" },
      { cod: "M", produto: "Títulos Públicos - TVM - 7.1.4", resultado: "0,00", adicao: "0,00", exclusao: "0,00", outros: "-" },
      { cod: "N", produto: "819931300000000000000000", resultado: "16.394.916,05", adicao: "16.394.916,05", exclusao: "0,00", outros: "-" },
    ],
    calculo: { label: "Cálculo - IRPJ / CSLL", value: "27.501.433,94" },
    diferenca: "(0,00)",
    diffTone: "danger" as const,
  },
];

/* ================ PLANO DE CONTAS / TRATAMENTO =================== */
export const tratamentoOptions = ["Ignorar", "Lead", "ISS", "P&C", "LALUR"] as const;

export const planoContasRows = [
  { conta: "188255000000100000100000", desc: "IR - Prejuízo Fiscal", tipo: "Ativo", saldo: "395.986.982,43", tratamento: "Lead", status: "tratado" as const, novo: false },
  { conta: "188255000000200000100000", desc: "CS - Base Negativa", tipo: "Ativo", saldo: "343.725.372,49", tratamento: "Lead", status: "tratado" as const, novo: false },
  { conta: "717017000010000010000000", desc: "Confecção de Cadastro", tipo: "Receita", saldo: "62.791.062", tratamento: "ISS", status: "tratado" as const, novo: false },
  { conta: "711000000000000000000000", desc: "Rendas de Operações Crédito", tipo: "Receita", saldo: "1.348.582.619,37", tratamento: "P&C", status: "tratado" as const, novo: false },
  { conta: "899999000000000000000099", desc: "Conta nova - sem classificação", tipo: "—", saldo: "12.500,00", tratamento: "", status: "pendente" as const, novo: true },
  { conta: "899999000000000000000098", desc: "Outra conta nova", tipo: "—", saldo: "8.300,00", tratamento: "", status: "pendente" as const, novo: true },
  { conta: "799999000000000000000077", desc: "Despesas a classificar", tipo: "—", saldo: "1.200,55", tratamento: "", status: "pendente" as const, novo: true },
  { conta: "180111000000000000000001", desc: "Outros Créditos", tipo: "Ativo", saldo: "—", tratamento: "Ignorar", status: "tratado" as const, novo: false },
];


/* ================ PREV — fiel ao Excel ================ */
export const prevHeader = {
  empresa: "Banco Votorantim S/A - Banco Múltiplo",
  titulo: "Apuração do Limite de dedução da despesa de Previdência Privada Complementar",
};
export const prevMeses = [
  { mes: "Janeiro",   remun: "37.754.633,72", limite: "7.550.926,74" },
  { mes: "Fevereiro", remun: "37.536.828,13", limite: "7.507.365,63" },
  { mes: "Março",     remun: "37.860.247,87", limite: "7.572.049,57" },
  { mes: "Abril",     remun: "—", limite: "—" },
  { mes: "Maio",      remun: "—", limite: "—" },
  { mes: "Junho",     remun: "—", limite: "—" },
  { mes: "Julho",     remun: "—", limite: "—" },
  { mes: "Agosto",    remun: "—", limite: "—" },
  { mes: "Setembro",  remun: "—", limite: "—" },
  { mes: "Outubro",   remun: "—", limite: "—" },
  { mes: "Novembro",  remun: "—", limite: "—" },
  { mes: "Dezembro",  remun: "—", limite: "—" },
] as const;
export const prevTotais = {
  remun: "113.151.709,72",
  limite: "22.630.341,94",
  despConta: "8173060000001010001000000",
  despDesc: "Desp. Plano de Previdência Colaboradores",
  despValor: "4.514.950,36",
  excesso: "0,00",
};

/* ================ DOA — fiel ao Excel ================ */
export const doaHeader = {
  empresa: "Banco Votorantim S/A - Banco Múltiplo",
  titulo: "Apuração do Limite de dedução da despesa de doações",
  base: "Lei 9.249, art. 13, § 2º, III",
};
export const doaRows = [
  { kind: "row",     desc: "RECEITAS OPERACIONAIS",                  cosif: "7100000000000000000000000", sem1: "17.743.987.324,75", sem2: "0,00", ac: "17.743.987.324,75" },
  { kind: "row",     desc: "(-) DESPESAS OPERACIONAIS",              cosif: "8100000000000000000000000", sem1: "(17.263.648.520,43)", sem2: "0,00", ac: "(17.263.648.520,43)" },
  { kind: "row",     desc: "(-) DESPESAS CONTRIBUIÇÕES FILANTRÓPICAS", cosif: "8171500000000000000000000", sem1: "300.000,00", sem2: "0,00", ac: "300.000,00" },
  { kind: "row",     desc: "(-) DESPESAS PIS/COFINS A CONTABILIZAR", cosif: "—",                          sem1: "0,00", sem2: "0,00", ac: "0,00" },
  { kind: "total",   desc: "LUCRO OPERACIONAL ANTES DAS DOAÇÕES",    cosif: "—",                          sem1: "480.638.804,32", sem2: "0,00", ac: "480.638.804,32" },
  { kind: "total",   desc: "LIMITE DEDUÇÃO 2% (Lei 9.249, art. 13, § 2º, III)", cosif: "—",               sem1: "—", sem2: "—", ac: "9.612.776,09" },
  { kind: "row",     desc: "(-) DESPESAS CONTRIBUIÇÕES FILANTRÓPICAS", cosif: "8171500000000000000000000", sem1: "300.000,00", sem2: "0,00", ac: "300.000,00" },
  { kind: "result",  desc: "EXCESSO A SER ADICIONADO",               cosif: "—",                          sem1: "—", sem2: "—", ac: "0,00" },
] as const;
export const doaCovid = [
  { desc: "(-) Desp. Doações Dedutíveis - Covid-19",   cosif: "81715001800005", sem1: "0,00", sem2: "0,00", ac: "0,00" },
  { desc: "LIMITE DEDUÇÃO 2% (Lei 9.249, art. 13, § 2º, III)", cosif: "—",      sem1: "—",    sem2: "—",    ac: "9.612.776,09" },
  { desc: "AJUSTE - DEDUTÍVEL x INDEDUTÍVEL",          cosif: "—",              sem1: "—",    sem2: "—",    ac: "0,00" },
  { desc: "(-) Desp. Doações Indedutíveis - Covid-19", cosif: "81715001900000", sem1: "0,00", sem2: "0,00", ac: "0,00" },
] as const;

/* ================ ANT-IRCS — fiel ao Excel ================ */
export type AntRow = {
  comp: string; bcEst: string; bcSusp: string; impEst: string; impSusp: string;
  opcaoSug: string; opcaoRec: string; incentivos: string; aPagar: string;
  retencao: string; perdcomp: string; darf: string; antecipado: string; diff: string;
};
export const antDataBase = "31/03/2026";
export const antIrpjRows: readonly AntRow[] = [
  { comp: "30/01/2026", bcEst: "151.133.265,50", bcSusp: "29.945.841,45", impEst: "37.781.316,37", impSusp: "7.484.460,36", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "68.256,37", aPagar: "7.416.203,99", retencao: "377.523,90", perdcomp: "—", darf: "7.038.680,09", antecipado: "7.416.203,99", diff: "0,00" },
  { comp: "27/02/2026", bcEst: "120.413.985,53", bcSusp: "0,00", impEst: "30.101.496,38", impSusp: "0,00", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "0,00", aPagar: "0,00", retencao: "—", perdcomp: "—", darf: "—", antecipado: "7.416.203,99", diff: "0,00" },
  { comp: "31/03/2026", bcEst: "134.425.038,05", bcSusp: "0,00", impEst: "33.604.259,51", impSusp: "0,00", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "0,00", aPagar: "0,00", retencao: "—", perdcomp: "—", darf: "—", antecipado: "7.416.203,99", diff: "0,00" },
  { comp: "30/04/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "29/05/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/06/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/07/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/08/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/09/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/10/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/11/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/12/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
];
export const antIrpjTotal: AntRow = { comp: "TOTAL", bcEst: "—", bcSusp: "—", impEst: "0,00", impSusp: "7.416.203,99", opcaoSug: "—", opcaoRec: "—", incentivos: "68.256,37", aPagar: "7.416.203,99", retencao: "377.523,90", perdcomp: "0,00", darf: "7.038.680,09", antecipado: "—", diff: "0,00" };

export const antCsllRows: readonly AntRow[] = [
  { comp: "30/01/2026", bcEst: "113.549.692,56", bcSusp: "29.949.936,71", impEst: "22.709.938,51", impSusp: "5.989.987,34", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "—", aPagar: "5.989.987,34", retencao: "25.744,45", perdcomp: "—", darf: "5.964.242,89", antecipado: "5.989.987,34", diff: "0,00" },
  { comp: "27/02/2026", bcEst: "90.730.478,56", bcSusp: "0,00", impEst: "18.146.095,71", impSusp: "0,00", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "—", aPagar: "0,00", retencao: "—", perdcomp: "—", darf: "—", antecipado: "5.989.987,34", diff: "0,00" },
  { comp: "31/03/2026", bcEst: "105.379.614,16", bcSusp: "0,00", impEst: "21.075.922,83", impSusp: "0,00", opcaoSug: "Suspensão/Redução", opcaoRec: "Suspensão/Redução", incentivos: "—", aPagar: "0,00", retencao: "—", perdcomp: "—", darf: "—", antecipado: "5.989.987,34", diff: "0,00" },
  { comp: "30/04/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "29/05/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/06/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/07/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/08/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/09/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/10/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "30/11/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
  { comp: "31/12/2026", bcEst: "—", bcSusp: "—", impEst: "—", impSusp: "—", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "—", retencao: "—", perdcomp: "—", darf: "—", antecipado: "—", diff: "—" },
];
export const antCsllTotal: AntRow = { comp: "TOTAL", bcEst: "—", bcSusp: "—", impEst: "0,00", impSusp: "5.989.987,34", opcaoSug: "—", opcaoRec: "—", incentivos: "—", aPagar: "5.989.987,34", retencao: "25.744,45", perdcomp: "0,00", darf: "5.964.242,89", antecipado: "—", diff: "0,00" };

export const antProvisao = {
  irpj: [
    { label: "Provisão IRPJ a pagar",                    contabil: "0,00",         recl: "0,00", saldo: "0,00",         conta: "—" },
    { label: "Antec IRPJ S/Lucro Real - Exerc Corrente", contabil: "7.416.203,94", recl: "0,00", saldo: "7.416.203,94", conta: "1884590000001000001000000" },
    { label: "(-) Antec IRPJ S/Lucro Real Exerc Corrente", contabil: "0,00",       recl: "0,00", saldo: "0,00",         conta: "4941500000001000003000000" },
  ],
  csll: [
    { label: "Provisão CSLL a pagar",                    contabil: "0,00",         recl: "0,00", saldo: "0,00",         conta: "—" },
    { label: "Antec CSLL S/Lucro Real - Exerc Corrente", contabil: "5.989.987,34", recl: "0,00", saldo: "5.989.987,34", conta: "1884590000001000002000000" },
    { label: "(-) Antec CSLL S/Lucro Real Exerc Corrente", contabil: "0,00",       recl: "0,00", saldo: "0,00",         conta: "4941500000002000003000000" },
  ],
  saldoIrpj: "7.416.203,94",
  saldoCsll: "5.989.987,34",
};

/* ================ P&C PGTO — fiel ao Excel ================ */
export type PgtoRow = { comp: string; base: string; imposto: string; susp: string; fonte: string; dcomp: string; darf: string; aPagar: string };
export const pcPgtoDataBase = "31/03/2026";
export const pcPgtoPis: readonly PgtoRow[] = [
  { comp: "31/01/2026", base: "809.928.613,97", imposto: "5.264.535,99", susp: "37.973,40", fonte: "16.733,90", dcomp: "—", darf: "5.247.802,10", aPagar: "(0,01)" },
  { comp: "28/02/2026", base: "622.913.559,55", imposto: "4.048.938,14", susp: "30.683,95", fonte: "5.665,46",  dcomp: "—", darf: "4.043.272,68", aPagar: "0,00" },
  { comp: "31/03/2026", base: "0,00",           imposto: "0,00",         susp: "0,00",      fonte: "—",         dcomp: "—", darf: "—",            aPagar: "0,00" },
  { comp: "30/04/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/05/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/06/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/07/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/08/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/09/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/10/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/11/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/12/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
];
export const pcPgtoPisTotal: PgtoRow = { comp: "TOTAL", base: "1.432.842.173,52", imposto: "9.313.474,13", susp: "68.657,35", fonte: "22.399,36", dcomp: "0,00", darf: "—", aPagar: "(0,01)" };
export const pcPgtoCofins: readonly PgtoRow[] = [
  { comp: "31/01/2026", base: "809.928.613,97", imposto: "32.397.144,56", susp: "233.682,49", fonte: "77.233,33", dcomp: "—", darf: "32.319.911,23", aPagar: "0,00" },
  { comp: "28/02/2026", base: "622.913.559,55", imposto: "24.916.542,38", susp: "188.824,32", fonte: "26.148,31", dcomp: "—", darf: "24.890.394,07", aPagar: "0,00" },
  { comp: "31/03/2026", base: "0,00",           imposto: "0,00",          susp: "0,00",       fonte: "—",         dcomp: "—", darf: "—",             aPagar: "0,00" },
  { comp: "30/04/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/05/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/06/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/07/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/08/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/09/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/10/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "30/11/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
  { comp: "31/12/2026", base: "—", imposto: "—", susp: "—", fonte: "—", dcomp: "—", darf: "—", aPagar: "—" },
];
export const pcPgtoCofinsTotal: PgtoRow = { comp: "TOTAL", base: "1.432.842.173,52", imposto: "57.313.686,94", susp: "422.506,81", fonte: "103.381,64", dcomp: "0,00", darf: "—", aPagar: "0,00" };
export const pcPgtoReclass = {
  pis:   { recuperar: "42.326,20",  recuperarConta: "1884590000004000002000000", transferir: "0,00", utilizado: "42.326,20", cursoNormal: "2.852.210,63", cursoNormalConta: "8193300000000000001000000", exercAnt: "(6.461.263,50)" },
  cofins:{ recuperar: "195.351,73", recuperarConta: "1884590000004000003000000", transferir: "195.351,73", utilizado: "0,00", cursoNormal: "17.552.065,28", cursoNormalConta: "8193000000000000001000000", exercAnt: "(39.761.621,66)" },
};

/* ================ VC1 / VC2 — fiel ao Excel ================ */
export type VcBranch = {
  key: string; nome: string;
  ptaxAnterior: string; ptaxAtual: string;
  plAnterior: string;        // PL Anterior em USD (BRANCH)
  reducaoCapital: string;
  alienacao: string;
  custoInvest: string;
  variacao: string;
  resultadoVC: string;       // Resultado VC R$
  percentual: string;        // 100% tributável/dedutível
  apuracao: { label: string; cosif: string; sem1: string; sem2: string; ano: string }[];
  checkApur: string;
  reclass: { label: string; cosif: string; apurado: string; contabil: string; aRecl: string }[];
  checkRecl: string;
};
export const vcBranches: readonly VcBranch[] = [
  {
    key: "vc1", nome: "NASSAU BRANCH",
    ptaxAnterior: "5,5024", ptaxAtual: "5,2353",
    plAnterior: "304.670.133,46", reducaoCapital: "—", alienacao: "—",
    custoInvest: "304.670.133,46", variacao: "(0,2671)",
    resultadoVC: "(81.377.392,65)", percentual: "100%",
    apuracao: [
      { label: "(+/-) Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000001000003000000", sem1: "0,00",            sem2: "0,00", ano: "0,00" },
      { label: "(+/-) Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000001000003000000", sem1: "81.377.392,65",  sem2: "0,00", ano: "81.377.392,65" },
    ],
    checkApur: "0,00",
    reclass: [
      { label: "(+/-) Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000001000003000000", apurado: "0,00",          contabil: "0,00",          aRecl: "0,00" },
      { label: "(+/-) Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000001000003000000", apurado: "81.377.392,65", contabil: "86.221.647,77", aRecl: "(4.844.255,12)" },
    ],
    checkRecl: "(4.844.255,12)",
  },
  {
    key: "vc2", nome: "LUXEMBOURG BRANCH",
    ptaxAnterior: "5,5024", ptaxAtual: "5,2353",
    plAnterior: "108.044.210,71", reducaoCapital: "—", alienacao: "—",
    custoInvest: "108.044.210,71", variacao: "(0,2671)",
    resultadoVC: "(28.858.608,68)", percentual: "100%",
    apuracao: [
      { label: "(+/-) Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000002000003000000", sem1: "0,00",            sem2: "0,00", ano: "0,00" },
      { label: "(+/-) Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000002000003000000", sem1: "28.858.608,68",   sem2: "0,00", ano: "28.858.608,68" },
    ],
    checkApur: "0,00",
    reclass: [
      { label: "(+/-) Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000002000003000000", apurado: "0,00",          contabil: "0,00",          aRecl: "0,00" },
      { label: "(+/-) Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000002000003000000", apurado: "28.858.608,68", contabil: "30.576.511,63", aRecl: "(1.717.902,95)" },
    ],
    checkRecl: "(1.717.902,95)",
  },
];

/* ================ CESSÃO — fiel ao Excel ================ */
export const cessaoHeader = {
  titulo: "Controle de dedução das Perdas com Cessão - WO",
  empresa: "Banco Votorantim S/A - Banco Múltiplo",
  dataBase: "31/03/2026",
  haircutTotal: "574.943.219,36",
  obs: "Haircut - Dedução na Base do PIS e da COFINS",
};
export type CessaoRow = {
  dtCessao: string; contrato: string; cliente: string; produto: string; area: string;
  dtInicio: string; dtVencimento: string; cnpj: string; dtTransf: string;
  valor: string; recuperacao: string; haircut: string;
};
export const cessaoRows: readonly CessaoRow[] = [
  { dtCessao: "31/03/2026", contrato: "—", cliente: "—", produto: "FINANC.", area: "VAREJO", dtInicio: "—", dtVencimento: "—", cnpj: "—", dtTransf: "11/03/2026", valor: "593.034.972,33", recuperacao: "18.091.752,97", haircut: "574.943.219,36" },
];
export const cessaoTotal = { valor: "593.034.972,33", recuperacao: "18.091.752,97", haircut: "574.943.219,36" };

/* ================ CT — fiel ao Excel ================ */
export type CtRow = {
  cosif: string; desc: string; check: string;
  si2025: string; saldo2025: string; ajCisao: string; ajMajCsll: string; ajEcf: string;
  entradas: string; saidas: string; saldo2026: string; aliq: string; aContab: string; obs: string;
};
export const ctSections: readonly { label: string; rows: readonly CtRow[] }[] = [
  {
    label: "Prejuízo Fiscal e Base Negativa",
    rows: [
      { cosif: "1882550000001000001000000", desc: "IR - Prejuízo Fiscal",       check: "OK", si2025: "1.199.727.906,52", saldo2025: "0,00", ajCisao: "0,00", ajMajCsll: "—", ajEcf: "1.391.038,86", entradas: "376.266.826,28", saidas: "0,00", saldo2026: "1.577.385.771,66", aliq: "25%", aContab: "395.986.982,43", obs: "Saldo Contábil (C.T.)" },
      { cosif: "8941030000000000001000000", desc: "Saldo Conta Contábil",        check: "OK", si2025: "299.931.976,62",   saldo2025: "0,00", ajCisao: "0,00", ajMajCsll: "—", ajEcf: "347.759,72",   entradas: "94.066.706,57",  saidas: "0,00", saldo2026: "394.346.442,91",   aliq: "25%", aContab: "(1.640.539,52)", obs: "Vlr a contabilizar" },
      { cosif: "1882550000002000001000000", desc: "CS - Base Negativa",          check: "OK", si2025: "1.278.405.661,35", saldo2025: "0,00", ajCisao: "0,00", ajMajCsll: "—", ajEcf: "1.391.038,86", entradas: "432.268.004,19", saidas: "0,00", saldo2026: "1.712.064.704,40", aliq: "20%", aContab: "343.725.372,49", obs: "Saldo Contábil (C.T.)" },
      { cosif: "8942030000000000001000000", desc: "Saldo Conta Contábil",        check: "OK", si2025: "255.681.132,27",   saldo2025: "0,00", ajCisao: "0,00", ajMajCsll: "—", ajEcf: "278.207,77",   entradas: "86.453.600,84",  saidas: "0,00", saldo2026: "342.412.940,88",   aliq: "20%", aContab: "(1.312.431,61)", obs: "Vlr a contabilizar" },
    ],
  },
  {
    label: "Ajuste a Valor Justo - TVM",
    rows: [
      { cosif: "1882550000001000002000000", desc: "IR - Ajuste a Valor Justo - T.V.M.",        check: "OK", si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "25%", aContab: "0,00", obs: "Saldo Contábil (C.T.)" },
      { cosif: "8941030000000000003000000", desc: "Saldo Conta Contábil - Resultado",          check: "—",  si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "25%", aContab: "0,00", obs: "Vlr a contabilizar (Resultado)" },
      { cosif: "6161520000000000002000000", desc: "Saldo Conta Contábil - PL - TVM",           check: "OK", si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "25%", aContab: "0,00", obs: "Vlr a contabilizar (PL)" },
      { cosif: "1882550000002000002000000", desc: "CS - Ajuste a Valor Justo - T.V.M.",        check: "OK", si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "20%", aContab: "0,00", obs: "Saldo Contábil (C.T.)" },
    ],
  },
  {
    label: "MTM - Derivativos / Hedge",
    rows: [
      { cosif: "1882550000001000003000000", desc: "IR - MTM Derivativos",       check: "OK", si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "25%", aContab: "0,00", obs: "Saldo Contábil (C.T.)" },
      { cosif: "1882550000002000003000000", desc: "CS - MTM Derivativos",       check: "OK", si2025: "0,00", saldo2025: "0,00", ajCisao: "—", ajMajCsll: "—", ajEcf: "—", entradas: "0,00", saidas: "0,00", saldo2026: "0,00", aliq: "20%", aContab: "0,00", obs: "Saldo Contábil (C.T.)" },
    ],
  },
];
export const ctParametros = {
  majoracaoFlag: "Sim",
  aliqMajorada: "21%",
  dataMajContab: "01/08/2022",
  dataMajIni: "01/08/2022",
  dataMajFim: "31/12/2022",
  semestre: "01",
};

/* ================ OFD — fiel ao Excel ================ */
export type OfdRow = {
  cosif: string; desc: string; check: string;
  si2025: string; saldo2025: string; ajConst: string; ajMajCsll: string;
  entradas: string; saidas: string; saldo2026: string; aliq: string; aContab: string; obs: string;
};
export const ofdSections: readonly { label: string; rows: readonly OfdRow[] }[] = [
  {
    label: "Resultado positivo - Agência Exterior",
    rows: [
      { cosif: "4943099000001000005000000", desc: "IR - Resultado positivo - Ag. Exterior", check: "OK", si2025: "0,00", saldo2025: "0,00", ajConst: "0,00", ajMajCsll: "—", entradas: "(12.046.584,88)", saidas: "12.046.584,88", saldo2026: "0,00", aliq: "25%", aContab: "0,00", obs: "Saldo Contábil (OFD)" },
      { cosif: "4943099000002000005000000", desc: "CS - Resultado positivo - Ag. Exterior", check: "OK", si2025: "0,00", saldo2025: "0,00", ajConst: "0,00", ajMajCsll: "0,00", entradas: "(9.637.267,90)", saidas: "9.637.267,90", saldo2026: "0,00", aliq: "20%", aContab: "0,00", obs: "Saldo Contábil (OFD)" },
    ],
  },
  {
    label: "Ajuste a Valor Justo de TVM",
    rows: [
      { cosif: "4943099000001000002000000", desc: "IR - Ajuste a Valor Justo - T.V.M.", check: "OK", si2025: "(34.101.802,08)", saldo2025: "0,00", ajConst: "—", ajMajCsll: "—", entradas: "9.104.325,41", saidas: "(8.050.082,21)", saldo2026: "(33.047.558,89)", aliq: "25%", aContab: "(33.047.558,89)", obs: "Saldo Contábil (OFD)" },
      { cosif: "8941020000000000002000000", desc: "Saldo Conta Contábil - Resultado",   check: "—",  si2025: "(2.086.866,08)",  saldo2025: "0,00", ajConst: "—", ajMajCsll: "—", entradas: "5.790.399,19", saidas: "(7.947.010,30)", saldo2026: "(4.243.477,19)",  aliq: "25%", aContab: "0,00",            obs: "Vlr a contabilizar (Resultado)" },
      { cosif: "6161520000000000002000000", desc: "Saldo Conta Contábil - PL - TVM",    check: "—",  si2025: "3.313.665,56",     saldo2025: "0,00", ajConst: "—", ajMajCsll: "—", entradas: "712.603,87",   saidas: "0,00",            saldo2026: "4.026.269,43",    aliq: "25%", aContab: "0,00",            obs: "Vlr a contabilizar (PL)" },
      { cosif: "6161520000000000016000000", desc: "Saldo Conta Contábil - PL - NASSAU", check: "—",  si2025: "(3.030.716,94)",  saldo2025: "0,00", ajConst: "—", ajMajCsll: "—", entradas: "2.491.280,74", saidas: "0,00",            saldo2026: "(539.436,20)",    aliq: "25%", aContab: "0,00",            obs: "Vlr a contabilizar (PL NASSAU)" },
      { cosif: "6161530000000000004000000", desc: "Saldo Conta Contábil - FIP MULTI",   check: "—",  si2025: "5.731.797,55",     saldo2025: "0,00", ajConst: "—", ajMajCsll: "—", entradas: "65.165,67",    saidas: "0,00",            saldo2026: "5.796.963,21",    aliq: "25%", aContab: "0,00",            obs: "Vlr a contabilizar (PL - MULTI ESTRATÉGIA)" },
      { cosif: "4943099000002000002000000", desc: "CS - Ajuste a Valor Justo - T.V.M.", check: "OK", si2025: "(27.281.441,65)", saldo2025: "0,00", ajConst: "0,00", ajMajCsll: "—", entradas: "7.283.460,32", saidas: "(6.440.065,77)", saldo2026: "(26.438.047,10)", aliq: "20%", aContab: "(26.438.047,10)", obs: "Saldo Contábil (OFD)" },
    ],
  },
];

/* ================ GOODWILL — fiel ao Excel ================ */
export type GwRow = {
  conta: string; desc: string; cnpj: string;
  dt1Aquis: string; dtLaudo: string; dtLiquid: string; totalPartB: string;
  ano2026: string; ano2025: string; ano2024: string; ano2023: string; ano2022: string;
  ano2021: string; ano2020: string; ano2019: string; ano2018: string;
};
export const goodwillSections: readonly {
  label: string;
  rows: readonly GwRow[];
  totalAno: GwRow;
  totalAcum: GwRow;
  baseCt: string;
  diferenca: string;
}[] = [
  {
    label: "GOODWILL",
    rows: [
      { conta: "2121022000000000005000000", desc: "(-) Atenas SP 02 Empre Imob Ltda",    cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "10.629.167,02", ano2026: "0,00", ano2025: "0,00", ano2024: "0,00", ano2023: "0,00", ano2022: "0,00", ano2021: "0,00", ano2020: "0,00", ano2019: "(14.621.242,98)", ano2018: "25.250.410,00" },
      { conta: "2121022000000000007000000", desc: "(-) Goodwill Athenas SP02 — Impair",  cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "1.379.344,60",  ano2026: "0,00", ano2025: "0,00", ano2024: "0,00", ano2023: "0,00", ano2022: "0,00", ano2021: "0,00", ano2020: "0,00", ano2019: "1.379.344,60",    ano2018: "0,00" },
      { conta: "2121022000000000004000000", desc: "(-) Goodwill Athenas SP 02",          cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "27.921.568,09", ano2026: "0,00", ano2025: "0,00", ano2024: "0,00", ano2023: "0,00", ano2022: "0,00", ano2021: "0,00", ano2020: "27.921.568,09", ano2019: "0,00",            ano2018: "0,00" },
      { conta: "1912000000001000010000000", desc: "(-) Trademaster — Amortização",       cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "23.662.627,59", ano2026: "0,00", ano2025: "23.662.627,59", ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
      { conta: "1912000000001000011000000", desc: "(-) Trademaster — Impairment",        cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "38.023.175,94", ano2026: "0,00", ano2025: "38.023.175,94", ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
    ],
    totalAno:  { conta: "", desc: "TOTAL ANO",       cnpj: "", dt1Aquis: "", dtLaudo: "", dtLiquid: "", totalPartB: "—",             ano2026: "0,00", ano2025: "50.115.445,18",  ano2024: "0,00", ano2023: "11.004.823,64", ano2022: "565.534,71", ano2021: "0,00", ano2020: "27.921.568,09", ano2019: "(13.241.898,38)", ano2018: "25.250.410,00" },
    totalAcum: { conta: "", desc: "TOTAL ACUMULADO", cnpj: "", dt1Aquis: "", dtLaudo: "", dtLiquid: "", totalPartB: "101.615.883,24", ano2026: "101.615.883,24", ano2025: "101.615.883,24", ano2024: "51.500.438,06", ano2023: "51.500.438,06", ano2022: "40.495.614,42", ano2021: "39.930.079,71", ano2020: "39.930.079,71", ano2019: "39.930.079,71", ano2018: "12.008.511,62" },
    baseCt: "101.615.883,24",
    diferenca: "0,00",
  },
  {
    label: "MAIS VALIA",
    rows: [
      { conta: "2121022000000000003000000", desc: "(-) Mais Valia Athenas SP 02",            cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "69.142.631,90", ano2026: "0,00", ano2025: "0,00", ano2024: "0,00", ano2023: "0,00", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "28.729.631,61", ano2018: "40.413.000,29" },
      { conta: "1912000000001000002000000", desc: "(-) Trademaster — Amort. MV — Marca",     cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "3.260.685,00",  ano2026: "0,00", ano2025: "3.260.685,00",  ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
      { conta: "1912000000001000004000000", desc: "(-) Trademaster — Amort. MV — Software",  cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "919.338,75",    ano2026: "0,00", ano2025: "919.338,75",    ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
      { conta: "1912000000001000006000000", desc: "(-) Trademaster — Amort. MV — Cart.Cli.", cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "7.953.471,25",  ano2026: "0,00", ano2025: "7.953.471,25",  ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
      { conta: "1912000000001000008000000", desc: "(-) Trademaster — Amort. MV — N.Compet.", cnpj: "—", dt1Aquis: "—", dtLaudo: "—", dtLiquid: "—", totalPartB: "1.659.008,75",  ano2026: "0,00", ano2025: "1.659.008,75",  ano2024: "—", ano2023: "—", ano2022: "—", ano2021: "—", ano2020: "—", ano2019: "—", ano2018: "—" },
    ],
    totalAno:  { conta: "", desc: "TOTAL ANO",       cnpj: "", dt1Aquis: "", dtLaudo: "", dtLiquid: "", totalPartB: "—",            ano2026: "0,00", ano2025: "5.859.497,57", ano2024: "73.109,97", ano2023: "1.970.584,91", ano2022: "2.517.217,56", ano2021: "3.372.093,74", ano2020: "0,00", ano2019: "28.729.631,61", ano2018: "40.413.000,29" },
    totalAcum: { conta: "", desc: "TOTAL ACUMULADO", cnpj: "", dt1Aquis: "", dtLaudo: "", dtLiquid: "", totalPartB: "82.935.135,65", ano2026: "82.935.135,65", ano2025: "82.935.135,65", ano2024: "77.075.638,08", ano2023: "77.002.528,11", ano2022: "75.031.943,20", ano2021: "72.514.725,64", ano2020: "69.142.631,90", ano2019: "69.142.631,90", ano2018: "40.413.000,29" },
    baseCt: "82.935.135,65",
    diferenca: "0,00",
  },
];

/* ================ EST-IRCS — fiel ao Excel ================ */
export type EstRow =
  | { kind: "section"; label: string }
  | { kind: "row" | "total"; desc: string; cosif: string; jan: string; fev: string; mar: string; abr?: string; ac: string; ant: string; var: string };
export const estIrcsRows: readonly EstRow[] = [
  { kind: "row",   desc: "RECEITAS OPERACIONAIS",                    cosif: "7100000000000000000000000", jan: "4.770.866.714,87", fev: "4.031.733.385,83", mar: "—", ac: "8.941.387.224,05", ant: "8.941.387.224,05", var: "0,00" },
  { kind: "row",   desc: "RENDAS DE OPERAÇÕES DE CRÉDITO",           cosif: "7110000000000000000000000", jan: "1.311.143.186,90", fev: "1.206.428.566,17", mar: "—", ac: "1.348.582.619,37", ant: "1.348.582.619,37", var: "0,00" },
  { kind: "row",   desc: "RENDAS DE ARRENDAMENTO MERCANTIL",         cosif: "7120000000000000000000000", jan: "0,00",             fev: "0,00",             mar: "—", ac: "0,00",             ant: "0,00",             var: "0,00" },
  { kind: "row",   desc: "RENDAS DE CÂMBIO",                          cosif: "7160000000000000000000000", jan: "31.224.278,01",   fev: "166.226.995,66",   mar: "—", ac: "487.962.999,33",   ant: "487.962.999,33",   var: "0,00" },
  { kind: "row",   desc: "RENDAS APLICAÇÕES INTERFINANCEIRAS",       cosif: "7140000000000000000000000", jan: "131.019.020,20",   fev: "120.333.675,47",   mar: "—", ac: "164.210.771,23",   ant: "164.210.771,23",   var: "0,00" },
  { kind: "row",   desc: "RENDAS DE TÍTULOS E VALORES MOBILIÁRIOS",  cosif: "7150000000000000000000000", jan: "2.327.771.152,81", fev: "2.257.641.173,62", mar: "—", ac: "6.396.092.314,92", ant: "6.396.092.314,92", var: "0,00" },
  { kind: "row",   desc: "RENDAS DE PRESTAÇÃO DE SERVIÇOS",          cosif: "7170000000000000000000000", jan: "106.107.630,08",   fev: "91.220.201,57",    mar: "—", ac: "123.899.425,68",   ant: "123.899.425,68",   var: "0,00" },
  { kind: "row",   desc: "RENDAS DE PARTICIPAÇÕES",                  cosif: "7180000000000000000000000", jan: "95.029.892,45",    fev: "69.293.739,11",    mar: "—", ac: "204.711.570,87",   ant: "204.711.570,87",   var: "0,00" },
  { kind: "row",   desc: "OUTRAS RENDAS OPERACIONAIS",                cosif: "7190000000000000000000000", jan: "768.571.554,42",   fev: "120.589.034,23",   mar: "—", ac: "215.927.522,65",   ant: "215.927.522,65",   var: "0,00" },
  { kind: "row",   desc: "RECEITAS NÃO OPERACIONAIS",                 cosif: "7300000000000000000000000", jan: "2.397.690,17",     fev: "1.624.266,65",     mar: "—", ac: "4.351.136,39",     ant: "4.351.136,39",     var: "0,00" },
  { kind: "row",   desc: "LUCROS EM TRANSAÇÕES COM VALORES E BENS",  cosif: "7310000000000000000000000", jan: "582.642,20",       fev: "929.236,48",       mar: "—", ac: "1.062.799,75",     ant: "1.062.799,75",     var: "0,00" },
  { kind: "row",   desc: "OUTRAS RECEITAS NÃO OPERACIONAIS",         cosif: "7390000000000000000000000", jan: "1.815.047,97",     fev: "695.030,17",       mar: "—", ac: "3.288.336,64",     ant: "3.288.336,64",     var: "0,00" },
  { kind: "total", desc: "( 01 )  TOTAL DAS RECEITAS",               cosif: "7000000000000000000000000", jan: "4.773.264.405,04", fev: "4.033.357.652,48", mar: "—", ac: "8.945.738.360,44", ant: "8.945.738.360,44", var: "0,00" },
  { kind: "section", label: "EXCLUSÕES DA BASE DE CÁLCULO" },
  { kind: "row",   desc: "RENDAS DE PARTICIPAÇÕES",                  cosif: "7180000000000000000000000", jan: "95.029.892,45",    fev: "69.293.739,11",    mar: "—", ac: "204.711.570,87",   ant: "204.711.570,87",   var: "0,00" },
  { kind: "row",   desc: "Recuperação de Créditos Baixados",          cosif: "7192000000000000000000000", jan: "0,00",             fev: "0,00",             mar: "—", ac: "34.194.423,31",    ant: "34.194.423,31",    var: "0,00" },
  { kind: "row",   desc: "Reversão de Provisão para Risco",          cosif: "7199200000000000000000000", jan: "0,00",             fev: "0,00",             mar: "—", ac: "95.851.893,05",    ant: "95.851.893,05",    var: "0,00" },
  { kind: "total", desc: "( 02 )  TOTAL DAS EXCLUSÕES",              cosif: "—",                          jan: "95.029.892,45",    fev: "69.293.739,11",    mar: "—", ac: "334.757.887,23",   ant: "334.757.887,23",   var: "0,00" },
  { kind: "section", label: "BASE DE CÁLCULO" },
  { kind: "total", desc: "( 03 )  BASE IRPJ / CSLL ESTIMATIVA",      cosif: "—",                          jan: "4.678.234.512,59", fev: "3.964.063.913,37", mar: "—", ac: "8.610.980.473,21", ant: "8.610.980.473,21", var: "0,00" },
];

/* ================ IRPJ / CSLL — fiel ao Excel ================ */
export type TaxRow =
  | { kind: "section"; label: string; ano: string }
  | { kind: "row"; cod: string; desc: string; mes1: string; mes2: string; ano: string; vAnt: string; varMensal: string; key?: string }
  | { kind: "total"; label: string; mes1: string; mes2: string; ano: string };

export const irpjLinhas: readonly TaxRow[] = [
  { kind: "total",   label: "RESULTADO ANTES DO IRPJ E CSLL",                                                       mes1: "118.646.105,17", mes2: "118.560.279,72", ano: "426.250.153,93" },
  { kind: "section", label: "ADIÇÕES",                                                                              ano: "70.238.162.109,60" },
  { kind: "row",     cod: "100001", desc: "Doações a Entidades Civis",                                              mes1: "0,00",         mes2: "0,00",         ano: "300.000,00",       vAnt: "300.000,00",     varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100006", desc: "Gratificação a Administradores",                                         mes1: "12.790,91",    mes2: "56.232.767,34", ano: "56.919.823,40",    vAnt: "56.919.823,40",  varMensal: "0,00",        key: "G" },
  { kind: "row",     cod: "100010", desc: "Despesas de Brindes",                                                    mes1: "0,00",         mes2: "7.558,11",     ano: "8.864,33",         vAnt: "8.864,33",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100011", desc: "Multas Banco Central",                                                   mes1: "0,00",         mes2: "0,00",         ano: "0,00",             vAnt: "0,00",           varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100012", desc: "Multas Indedutíveis",                                                    mes1: "0,00",         mes2: "7.656,79",     ano: "7.656,79",         vAnt: "7.656,79",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100014", desc: "Auto de Infração",                                                       mes1: "0,00",         mes2: "0,00",         ano: "2.080,92",         vAnt: "2.080,92",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100016", desc: "Despesas Indedutíveis",                                                  mes1: "128.224,41",   mes2: "128.224,41",   ano: "244.873,60",       vAnt: "244.873,60",     varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100018", desc: "Incentivo Fiscal - Licença Maternidade",                                 mes1: "68.256,37",    mes2: "161.000,42",   ano: "271.427,30",       vAnt: "271.427,30",     varMensal: "0,00",        key: "I" },
  { kind: "row",     cod: "100035", desc: "Benefícios Administradores (Indedutíveis)",                              mes1: "31.465,95",    mes2: "60.834,17",    ano: "90.202,39",        vAnt: "90.202,39",      varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "110002", desc: "Lucro do Exterior - Nassau Branch",                                      mes1: "0,00",         mes2: "0,00",         ano: "48.186.339,51",    vAnt: "48.186.339,51",  varMensal: "0,00",        key: "F" },
  { kind: "row",     cod: "200001", desc: "Despesas de Participações (Equivalência Patrimonial)",                   mes1: "41.401,34",    mes2: "16.199.795,86", ano: "62.809.586,64",    vAnt: "56.247.428,57",  varMensal: "6.562.158,07", key: "C" },
  { kind: "row",     cod: "120001", desc: "Provisão - Participação nos Lucros e Resultados",                        mes1: "15.045.396,01",mes2: "20.895.616,47",ano: "64.738.843,81",    vAnt: "64.738.843,81",  varMensal: "0,00" },
  { kind: "row",     cod: "120002", desc: "Provisão - Créditos de Liquidação Duvidosa",                             mes1: "292.988.727,92",mes2: "594.349.642,68",ano: "69.166.348.042,29", vAnt: "69.166.348.042,29", varMensal: "0,00" },
  { kind: "row",     cod: "120006", desc: "Provisão - Contingências Cíveis",                                        mes1: "0,00",         mes2: "6.232.700,19", ano: "6.399.265,92",     vAnt: "6.399.265,92",   varMensal: "0,00" },
  { kind: "row",     cod: "120007", desc: "Provisão - Contingências Trabalhistas",                                  mes1: "24.958.779,41",mes2: "7.850.402,12", ano: "6.519.733,41",     vAnt: "6.519.733,41",   varMensal: "0,00" },
  { kind: "row",     cod: "120008", desc: "Provisão - Contingências Tributárias",                                   mes1: "1.090.529,44", mes2: "2.124.922,67", ano: "3.155.556,85",     vAnt: "3.155.556,85",   varMensal: "0,00" },
  { kind: "total",   label: "( = ) Lucro Real (antes da compensação de Prejuízo Fiscal)",                          mes1: "—",            mes2: "—",            ano: "419.213.335,63" },
  { kind: "total",   label: "( - ) Compensação Prejuízo Fiscal (até 30%)",                                          mes1: "—",            mes2: "—",            ano: "(125.763.999,99)" },
  { kind: "total",   label: "( = ) Lucro Real após compensação",                                                    mes1: "—",            mes2: "—",            ano: "293.449.335,64" },
  { kind: "section", label: "APURAÇÃO IRPJ", ano: "—" },
  { kind: "total",   label: "IRPJ 15% sobre Lucro Real",                                                            mes1: "—",            mes2: "—",            ano: "44.017.400,35" },
  { kind: "total",   label: "Adicional IRPJ 10% (excedente R$ 240.000)",                                            mes1: "—",            mes2: "—",            ano: "29.320.933,56" },
  { kind: "total",   label: "( - ) Incentivos Fiscais (PAT / Cultura)",                                             mes1: "—",            mes2: "—",            ano: "(68.256,37)" },
  { kind: "total",   label: "IRPJ a recolher no exercício",                                                          mes1: "—",            mes2: "—",            ano: "73.270.077,54" },
];
export const irpjEncargos = [
  { sigla: "(A)", label: "Encargos s/ lucro antes dos impostos",                  ano: "(106.562.538,48)" },
  { sigla: "(B)", label: "Encargos s/ JCP",                                       ano: "66.000,00" },
  { sigla: "(C)", label: "Encargos s/ resultado de participações societárias",    ano: "62.871,16" },
  { sigla: "(D)", label: "Encargos s/ participação nos lucros e resultados",      ano: "0,00" },
  { sigla: "(E)", label: "Encargos s/ majoração de alíquota",                     ano: "0,00" },
  { sigla: "(F)", label: "Encargos s/ resultados do exterior",                    ano: "(12.046,58)" },
  { sigla: "(G)", label: "Gratificações de ADM",                                  ano: "455,88" },
  { sigla: "(H)", label: "Juros não tributáveis",                                 ano: "13.221,69" },
  { sigla: "(I)", label: "Incentivos fiscais (adição/exclusão)",                  ano: "(67,86)" },
  { sigla: "(J)", label: "Incentivos fiscais (dedução)",                          ano: "0,00" },
  { sigla: "(K)", label: "Diferencial de alíquota",                               ano: "0,00" },
  { sigla: "(L)", label: "Outras adições permanentes",                            ano: "(163,42)" },
  { sigla: "(M)", label: "Outras exclusões permanentes",                          ano: "229,66" },
  { sigla: "(N)", label: "CT não ativado",                                        ano: "0,00" },
  { sigla: "(O)", label: "Outros Valores",                                        ano: "2.296,37" },
  { sigla: "—",   label: "Imposto de Renda do período",                           ano: "26.234,35" },
];
export const irpjAliqNominal = "25%";

export const csllLinhas: readonly TaxRow[] = [
  { kind: "total",   label: "RESULTADO ANTES DO IRPJ E CSLL",                                                       mes1: "118.646.105,17", mes2: "118.560.279,72", ano: "426.250.153,93" },
  { kind: "section", label: "ADIÇÕES",                                                                              ano: "70.181.242.286,20" },
  { kind: "row",     cod: "100001", desc: "Doações a Entidades Civis",                                              mes1: "0,00",          mes2: "0,00",          ano: "300.000,00",       vAnt: "300.000,00",     varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100010", desc: "Despesas de Brindes",                                                    mes1: "0,00",          mes2: "7.558,11",      ano: "8.864,33",         vAnt: "8.864,33",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100012", desc: "Multas Indedutíveis",                                                    mes1: "0,00",          mes2: "7.656,79",      ano: "7.656,79",         vAnt: "7.656,79",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100014", desc: "Auto de Infração",                                                       mes1: "0,00",          mes2: "0,00",          ano: "2.080,92",         vAnt: "2.080,92",       varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100016", desc: "Despesas Indedutíveis",                                                  mes1: "128.224,41",    mes2: "128.224,41",    ano: "244.873,60",       vAnt: "244.873,60",     varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "100018", desc: "Incentivo Fiscal - Licença Maternidade",                                 mes1: "68.256,37",     mes2: "161.000,42",    ano: "271.427,30",       vAnt: "271.427,30",     varMensal: "0,00",        key: "I" },
  { kind: "row",     cod: "100035", desc: "Benefícios Administradores (Indedutíveis)",                              mes1: "31.465,95",     mes2: "60.834,17",     ano: "90.202,39",        vAnt: "90.202,39",      varMensal: "0,00",        key: "L" },
  { kind: "row",     cod: "110002", desc: "Lucro do Exterior - Nassau Branch",                                      mes1: "0,00",          mes2: "0,00",          ano: "48.186.339,51",    vAnt: "48.186.339,51",  varMensal: "0,00",        key: "F" },
  { kind: "row",     cod: "200001", desc: "Despesas de Participações (Equivalência Patrimonial)",                   mes1: "41.401,34",     mes2: "16.199.795,86", ano: "62.809.586,64",    vAnt: "56.247.428,57",  varMensal: "6.562.158,07", key: "C" },
  { kind: "row",     cod: "120001", desc: "Provisão - Participação nos Lucros e Resultados",                        mes1: "15.045.396,01", mes2: "20.895.616,47", ano: "64.738.843,81",    vAnt: "64.738.843,81",  varMensal: "0,00",        key: "K" },
  { kind: "row",     cod: "120002", desc: "Provisão - Créditos de Liquidação Duvidosa",                             mes1: "292.988.727,92",mes2: "594.349.642,68",ano: "69.166.348.042,29", vAnt: "69.166.348.042,29", varMensal: "0,00",     key: "K" },
  { kind: "total",   label: "( = ) Base de Cálculo CSLL",                                                          mes1: "—",             mes2: "—",             ano: "381.324.342,27" },
  { kind: "section", label: "APURAÇÃO CSLL", ano: "—" },
  { kind: "total",   label: "CSLL 20% (alíquota majorada - Inst. Financeira)",                                     mes1: "—",             mes2: "—",             ano: "76.264.868,45" },
  { kind: "total",   label: "CSLL a recolher no exercício",                                                          mes1: "—",             mes2: "—",             ano: "76.264.868,45" },
];
export const csllEncargos = [
  { sigla: "(A)", label: "Encargos s/ lucro antes dos impostos",                ano: "(85.250.030,79)" },
  { sigla: "(B)", label: "Encargos s/ JCP",                                     ano: "52.800,00" },
  { sigla: "(C)", label: "Encargos s/ resultado de participações societárias",  ano: "50.296,93" },
  { sigla: "(D)", label: "Encargos s/ participação nos lucros e resultados",    ano: "0,00" },
  { sigla: "(E)", label: "Encargos s/ majoração de alíquota",                   ano: "0,00" },
  { sigla: "(F)", label: "Encargos s/ resultados do exterior",                  ano: "(9.637,27)" },
  { sigla: "—",   label: "Encargos s/ outros Valores",                          ano: "12.258,68" },
  { sigla: "(G)", label: "Gratificações de ADM",                                ano: "0,00" },
  { sigla: "(H)", label: "Juros não tributáveis",                               ano: "10.577,35" },
  { sigla: "(I)", label: "Incentivos fiscais (adição/exclusão)",                ano: "(54,29)" },
  { sigla: "(J)", label: "Incentivos fiscais (dedução)",                        ano: "0,00" },
  { sigla: "(K)", label: "Diferencial de alíquota",                             ano: "0,00" },
  { sigla: "(L)", label: "Outras adições permanentes",                          ano: "(130,74)" },
  { sigla: "(M)", label: "Outras exclusões permanentes",                        ano: "0,00" },
  { sigla: "(N)", label: "CT não ativado",                                      ano: "0,00" },
  { sigla: "(O)", label: "Outros Valores",                                      ano: "1.866,35" },
  { sigla: "—",   label: "Contribuição Social do período",                      ano: "20.468,31" },
];
export const csllAliqNominal = "20%";

/* ================ CONT — fiel ao Excel ================ */
export const contCondicoes = {
  contabilizarPddIrCs: "Sim",
  contabilizarMtmDeriv: "Sim",
};
export type ContLanc = {
  seq: string; dtMov: string; codEvento: string; codLanc: string; emp: string; agencia: string;
  ctaDebito: string; ctaCredito: string; historico: string; complHist: string; valLanc: string;
  irpj: string; csll: string;
};
export const contLancamentos: readonly ContLanc[] = [
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "4942090000001000001000000", ctaCredito: "8193300000000000001000000", historico: "Prov. PIS — mar/26",                       complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "4942090000001000002000000", ctaCredito: "8193000000000000001000000", historico: "Prov. COFINS — mar/26",                    complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "1884590000001000001000000", ctaCredito: "4941500000001000003000000", historico: "Reclassif Antecipação x Provisão IRPJ",    complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "1884590000001000002000000", ctaCredito: "4941500000002000003000000", historico: "Reclassif Antecipação x Provisão CSLL",    complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "8941010000000000001000000", ctaCredito: "4941500000001000001000000", historico: "Prov. IRPJ mês",                            complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "0", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "8942010000000000001000000", ctaCredito: "4941500000002000001000000", historico: "Prov. CSLL mês",                            complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "1", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "8941030000000000001000000", ctaCredito: "1882550000001000001000000", historico: "Ajuste IR Diferido Prej.Fiscal",            complHist: "mar/26", valLanc: "1.640.539,52",  irpj: "1.640.539,52",  csll: "0,00" },
  { seq: "2", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "8942030000000000001000000", ctaCredito: "1882550000002000001000000", historico: "Ajuste CS Diferido Base Neg.",              complHist: "mar/26", valLanc: "1.312.431,61",  irpj: "0,00",          csll: "1.312.431,61" },
  { seq: "3", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "9098400000001000013000000", ctaCredito: "3098460000000000001000000", historico: "Ajuste IR Diferido Prej.Fiscal (Compensação)", complHist: "mar/26", valLanc: "1.640.539,52", irpj: "0,00",          csll: "0,00" },
  { seq: "4", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "9098400000002000011000000", ctaCredito: "3098470000000000001000000", historico: "Ajuste CS Diferido Base Neg. (Compensação)",   complHist: "mar/26", valLanc: "1.312.431,61", irpj: "0,00",          csll: "0,00" },
  { seq: "4", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "1882550000001000002000000", ctaCredito: "8941030000000000003000000", historico: "Ajuste IR Diferido MTM TVM Resultado",      complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
  { seq: "4", dtMov: "31/03/2026", codEvento: "1", codLanc: "99999", emp: "6556", agencia: "19", ctaDebito: "1882550000002000002000000", ctaCredito: "8942030000000000002000000", historico: "Ajuste CS Diferido MTM TVM Resultado",      complHist: "mar/26", valLanc: "0,00",          irpj: "0,00",          csll: "0,00" },
];
export const contTotal = {
  valLanc: "5.905.942,26",
  irpj: "1.640.539,52",
  csll: "1.312.431,61",
};

/* ================ AA — Balancete (fiel ao Excel) ================ */
export type AaRow = {
  agencia: string; desc: string; conta: string; ap: "A" | "P" | "—"; grau: string;
  saldoAnt: string; sinalAnt: string; debito: string; credito: string;
  saldoAtual: string; sinalAtual: string; tipo: string;
};
export const aaRows: readonly AaRow[] = [
  { agencia: "99999", desc: "A T I V O",                                       conta: "—",                          ap: "A", grau: "0",  saldoAnt: "1.382.399.081.208,32", sinalAnt: "D", debito: "15.002.955.649.629,72", credito: "15.152.565.304.585,33", saldoAtual: "1.232.789.426.252,71", sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "CIRCULANTE E REALIZÁVEL A LONGO PRAZO",          conta: "1000000000000000000000000", ap: "A", grau: "1",  saldoAnt: "140.840.789.059,63",   sinalAnt: "D", debito: "2.741.141.695.564,79",  credito: "2.755.208.538.057,76",  saldoAtual: "126.773.946.566,66",   sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "DISPONIBILIDADES",                                conta: "1100000000000000000000000", ap: "A", grau: "2",  saldoAnt: "364.188.353,80",       sinalAnt: "D", debito: "73.770.519.858,83",      credito: "73.956.548.374,23",      saldoAtual: "178.159.838,40",        sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "CAIXA",                                            conta: "1110000000000000000000000", ap: "A", grau: "3",  saldoAnt: "258,70",               sinalAnt: "D", debito: "265.954.506,60",         credito: "265.885.828,59",         saldoAtual: "68.936,71",             sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "Dinheiro/Cofre",                                   conta: "1111000000000000001000000", ap: "A", grau: "11", saldoAnt: "0,00",                 sinalAnt: "C", debito: "9.940.000,00",           credito: "9.940.000,00",           saldoAtual: "0,00",                  sinalAtual: "C", tipo: "A" },
  { agencia: "99999", desc: "Fundo Flutuante",                                  conta: "1111000000000000002000000", ap: "A", grau: "11", saldoAnt: "258,70",               sinalAnt: "D", debito: "256.014.506,60",         credito: "255.945.828,59",         saldoAtual: "68.936,71",             sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "RESERVAS LIVRES",                                  conta: "1130000000000000000000000", ap: "A", grau: "3",  saldoAnt: "37.507.075,32",        sinalAnt: "D", debito: "60.604.863,24",          credito: "37.507.075,32",          saldoAtual: "60.604.863,24",         sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "Reservas Livres em Espécie",                       conta: "1131000000000000001000000", ap: "A", grau: "11", saldoAnt: "37.507.075,32",        sinalAnt: "D", debito: "60.604.863,24",          credito: "37.507.075,32",          saldoAtual: "60.604.863,24",         sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "DISPONIBILIDADES EM MOEDA ESTRANGEIRA",            conta: "1150000000000000000000000", ap: "A", grau: "3",  saldoAnt: "326.681.019,78",       sinalAnt: "D", debito: "73.443.960.488,99",      credito: "73.653.155.470,32",      saldoAtual: "117.486.038,45",        sinalAtual: "D", tipo: "S" },
  { agencia: "99999", desc: "Bank Of New York 8901003050",                      conta: "1152000000000000001000000", ap: "A", grau: "11", saldoAnt: "263.105,43",           sinalAnt: "D", debito: "5.669.762.685,54",       credito: "5.669.758.864,87",       saldoAtual: "266.926,10",            sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "JP Morgan 885465336",                              conta: "1152000000000000002000000", ap: "A", grau: "11", saldoAnt: "0,00",                 sinalAnt: "C", debito: "7.064.836.696,79",       credito: "7.064.836.696,78",       saldoAtual: "0,01",                  sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "Sumitomo Mitsui Banking Corp 4773",                conta: "1152000000000000005000000", ap: "A", grau: "11", saldoAnt: "91.283.216,80",        sinalAnt: "D", debito: "2.123.028.375,98",       credito: "2.124.408.589,27",       saldoAtual: "89.903.003,51",         sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "Standard NY 3544034965001",                        conta: "1152000000001000001000000", ap: "A", grau: "11", saldoAnt: "11.789.404,92",        sinalAnt: "D", debito: "14.255.558.351,68",      credito: "14.251.873.403,22",      saldoAtual: "15.474.353,38",         sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "Citibank NY 36017453",                             conta: "1152000000001000002000000", ap: "A", grau: "11", saldoAnt: "145.749,26",           sinalAnt: "D", debito: "221.932.651,31",         credito: "221.908.785,67",         saldoAtual: "169.614,90",            sinalAtual: "D", tipo: "A" },
  { agencia: "99999", desc: "Bank of America 6550124401",                       conta: "1152000000001000007000000", ap: "A", grau: "11", saldoAnt: "1.507.833,24",         sinalAnt: "D", debito: "40.052.851.268,60",      credito: "40.054.359.101,84",      saldoAtual: "0,00",                  sinalAtual: "C", tipo: "A" },
];
export const aaTotalAtivo = {
  saldoAnt:   "1.382.399.081.208,32",
  debito:     "15.002.955.649.629,72",
  credito:    "15.152.565.304.585,33",
  saldoAtual: "1.232.789.426.252,71",
  movMes:     "(149.609.654.955,60)",
};
