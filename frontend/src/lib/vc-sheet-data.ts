/* Extracted from workbook sheets VC1 and VC2. Preserve formulas for the VC motor handoff. */
export type VcSheetKey = "VC1" | "VC2";
export type VcCellKey = "D" | "E" | "F" | "G" | "H" | "I" | "J" | "K" | "L" | "M" | "N" | "O" | "P" | "Q" | "R";
export type VcLineKind = "input" | "calc" | "total" | "check" | "section";
export type VcEngineStatus = "preserved_formula_pending_engine" | "source_value_from_workbook";

export type VcColumn = {
  key: VcCellKey;
  label: string;
  compact?: boolean;
  current?: boolean;
  historical?: boolean;
};

export type VcLine = {
  sourceRow: number;
  kind: VcLineKind;
  desc: string;
  cosif: string;
  values: Partial<Record<VcCellKey, string>>;
  formulas: Partial<Record<VcCellKey, string>>;
  engineStatus: VcEngineStatus;
};

export type VcSection = {
  id: string;
  title: string;
  sourceRange: string;
  lines: VcLine[];
};

export type VcPtaxRow = {
  sourceRow: number;
  data: string;
  compra: string;
  venda: string;
};

export type VcSheet = {
  key: VcSheetKey;
  title: string;
  branch: string;
  subtitle: string;
  sourceSheet: string;
  period: string;
  currentColumn: VcCellKey;
  priorColumns: VcCellKey[];
  columns: VcColumn[];
  indicators: {
    ptaxAtual: string;
    plUsd: string;
    resultadoVc: string;
    tributavelDedutivel: string;
    checkApuracao: string;
    aReclassificar: string;
  };
  sections: VcSection[];
  ptaxRows: VcPtaxRow[];
};

const VC_COLUMNS: VcColumn[] = [
  { key: "D", label: "Base 2025", compact: true },
  { key: "E", label: "2º semestre", compact: true },
  { key: "F", label: "Mar/2026", compact: true, current: true },
  { key: "G", label: "Dez/2026", historical: true },
  { key: "H", label: "Nov/2026", historical: true },
  { key: "I", label: "Out/2026", historical: true },
  { key: "J", label: "Set/2026", historical: true },
  { key: "K", label: "Ago/2026", historical: true },
  { key: "L", label: "Jul/2026", historical: true },
  { key: "M", label: "Jun/2026", historical: true },
  { key: "N", label: "Mai/2026", historical: true },
  { key: "O", label: "Abr/2026", historical: true },
  { key: "P", label: "Mar/2026 ref.", historical: true },
  { key: "Q", label: "Fev/2026", compact: true, historical: true },
  { key: "R", label: "Jan/2026", compact: true, historical: true },
];

export const VC_SHEETS: Record<VcSheetKey, VcSheet> = {
  VC1: {
    key: "VC1",
    title: "VC1 — Nassau Branch",
    branch: "NASSAU BRANCH",
    subtitle: "Apuração do resultado de variação cambial de investimento no exterior",
    sourceSheet: "VC1",
    period: "Março/2026",
    currentColumn: "F",
    priorColumns: ["Q", "R"],
    columns: VC_COLUMNS,
    indicators: {
      ptaxAtual: "5,2353",
      plUsd: "304.670.133,46",
      resultadoVc: "(81.377.392,65)",
      tributavelDedutivel: "(81.377.392,65)",
      checkApuracao: "0,00",
      aReclassificar: "(4.844.255,12)",
    },
    sections: [
      {
        id: "branch",
        title: "Memória da branch",
        sourceRange: "VC1!B7:R14",
        lines: [
          { sourceRow: 7, kind: "input", desc: "PTAX USD VENDA", cosif: "", values: { D: "5,5024", F: "5,2353", Q: "5,1495" }, formulas: {}, engineStatus: "source_value_from_workbook" },
          { sourceRow: 8, kind: "input", desc: "PL ANTERIOR EM USD (BRANCH)", cosif: "6000000000000000000000000", values: { D: "304.670.133,46", F: "304.670.133,46", Q: "304.670.133,46", R: "304.670.133,46" }, formulas: { F: "=D8+D9" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 9, kind: "input", desc: "(-) REDUÇÃO DE CAPITAL", cosif: "", values: {}, formulas: {}, engineStatus: "source_value_from_workbook" },
          { sourceRow: 10, kind: "input", desc: "(-) ALIENAÇÃO", cosif: "", values: {}, formulas: {}, engineStatus: "source_value_from_workbook" },
          { sourceRow: 11, kind: "total", desc: "CUSTO INVESTIMENTO EXTERIOR", cosif: "", values: { D: "304.670.133,46", F: "304.670.133,46", Q: "304.670.133,46", R: "304.670.133,46" }, formulas: { D: "=D8", F: "=SUM(F8:F10)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 12, kind: "calc", desc: "VARIAÇÃO CAMBIAL", cosif: "", values: { F: "(0,2671)", Q: "(0,3529)", R: "(0,2723)" }, formulas: { F: "=F7-D7" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 13, kind: "calc", desc: "RESULTADO DE VARIAÇÃO CAMBIAL R$", cosif: "", values: { F: "(81.377.392,65)", Q: "(107.518.090,10)", R: "(82.961.677,34)" }, formulas: { F: "=ROUND(F11*F12+D13,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 14, kind: "total", desc: "PERCENTUAL DO RESULTADO DE VC TRIBUTÁVEL/(DEDUTÍVEL)", cosif: "1", values: { D: "(193.348.290,82)", F: "(81.377.392,65)", Q: "(107.518.090,10)", R: "(82.961.677,34)" }, formulas: { F: "=ROUND(F13*C14,2)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
      {
        id: "apuracao",
        title: "Apuração variação cambial tributável/dedutível",
        sourceRange: "VC1!B16:R19",
        lines: [
          { sourceRow: 17, kind: "calc", desc: "(+/-)Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000001000003000000", values: { D: "0,00", E: undefined, F: "0,00", Q: "0,00", R: "0,00" } as Partial<Record<VcCellKey, string>>, formulas: { D: "=ROUND(IF(VALUE(LALUR!$G$11)=1,IF('VC1'!$F$14>0,-'VC1'!$F$14,0),IFERROR(VLOOKUP('VC1'!$C17,SEMESTRE01,20,FALSE),0)),2)", F: "=SUM(D17,E17)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 18, kind: "calc", desc: "(+/-)Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000001000003000000", values: { D: "81.377.392,65", F: "81.377.392,65", Q: "107.518.090,10", R: "82.961.677,34" }, formulas: { D: "=ROUND(IF(VALUE(LALUR!$G$11)=1,IF('VC1'!$F$14<0,-'VC1'!$F$14,0),IFERROR(VLOOKUP('VC1'!$C18,SEMESTRE01,20,FALSE),0)),2)", F: "=SUM(D18,E18)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 19, kind: "check", desc: "CHECK - RECLASSIFICAÇÃO VC BRANCH", cosif: "", values: { F: "0,00", Q: "0,00", R: "0,00" }, formulas: { F: "=SUM(F17:F18,F14)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
      {
        id: "reclassificacao",
        title: "Reclassificação variação cambial tributável/dedutível",
        sourceRange: "VC1!B21:R24",
        lines: [
          { sourceRow: 22, kind: "calc", desc: "(+/-)Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000001000003000000", values: { D: "0,00", E: "0,00", F: "0,00", Q: "0,00", R: "0,00" } as Partial<Record<VcCellKey, string>>, formulas: { D: "=F17", F: "=ROUND(D22-E22,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 23, kind: "calc", desc: "(+/-)Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000001000003000000", values: { D: "81.377.392,65", F: "(4.844.255,12)", Q: "0,00", R: "0,00" }, formulas: { D: "=F18", E: "=ROUND(IFERROR(VLOOKUP($C23,INDIRECT(\"SEMESTRE\"&LALUR!$G$11),20,FALSE),0)+IFERROR(VLOOKUP($C23,INDIRECT(\"SEMESTRE\"&TEXT(VALUE(LALUR!$G$11)-1,\"00\")),20,FALSE),0),2)", F: "=ROUND(D23-E23,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 24, kind: "check", desc: "CHECK - RECLASSIFICAÇÃO VC BRANCH", cosif: "", values: { F: "(4.844.255,12)", Q: "0,00", R: "0,00" }, formulas: { F: "=SUM(F22:F23)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
    ],
    ptaxRows: [{ sourceRow: 29, data: "30/03/2026", compra: "5,2347", venda: "5,2353" }],
  },
  VC2: {
    key: "VC2",
    title: "VC2 — Luxembourg Branch",
    branch: "LUXEMBOURG BRANCH",
    subtitle: "Apuração do resultado de variação cambial de investimento no exterior",
    sourceSheet: "VC2",
    period: "Março/2026",
    currentColumn: "F",
    priorColumns: ["Q", "R"],
    columns: VC_COLUMNS,
    indicators: {
      ptaxAtual: "5,2353",
      plUsd: "108.044.210,71",
      resultadoVc: "(28.858.608,68)",
      tributavelDedutivel: "(28.858.608,68)",
      checkApuracao: "0,00",
      aReclassificar: "(1.717.902,95)",
    },
    sections: [
      {
        id: "branch",
        title: "Memória da branch",
        sourceRange: "VC2!B7:R14",
        lines: [
          { sourceRow: 7, kind: "input", desc: "PTAX USD VENDA", cosif: "", values: { D: "5,5024", F: "5,2353", Q: "5,1495", R: "5,2301" }, formulas: { F: "='VC1'!F7" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 8, kind: "input", desc: "PL ANTERIOR EM USD (BRANCH)", cosif: "6000000000000000000000000", values: { D: "108.044.210,71", F: "108.044.210,71", Q: "108.044.210,71", R: "108.044.210,71" }, formulas: { F: "=D8" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 9, kind: "input", desc: "(-) REDUÇÃO DE CAPITAL", cosif: "", values: {}, formulas: {}, engineStatus: "source_value_from_workbook" },
          { sourceRow: 10, kind: "input", desc: "(-) ALIENAÇÃO", cosif: "", values: {}, formulas: {}, engineStatus: "source_value_from_workbook" },
          { sourceRow: 11, kind: "total", desc: "CUSTO INVESTIMENTO EXTERIOR", cosif: "", values: { D: "108.044.210,71", F: "108.044.210,71", Q: "108.044.210,71", R: "108.044.210,71" }, formulas: { D: "=D8", F: "=SUM(F8:F10)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 12, kind: "calc", desc: "VARIAÇÃO CAMBIAL", cosif: "", values: { F: "(0,2671)", Q: "(0,3529)", R: "(0,2723)" }, formulas: { F: "=F7-D7" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 13, kind: "calc", desc: "RESULTADO DE VARIAÇÃO CAMBIAL R$", cosif: "", values: { F: "(28.858.608,68)", Q: "(38.128.801,96)", R: "(29.420.438,58)" }, formulas: { F: "=ROUND(F11*F12+D13,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 14, kind: "total", desc: "PERCENTUAL DO RESULTADO DE VC TRIBUTÁVEL/(DEDUTÍVEL)", cosif: "1", values: { D: "(52.536.265,23)", F: "(28.858.608,68)", Q: "(38.128.801,96)", R: "(29.420.438,58)" }, formulas: { F: "=ROUND(F13*C14,2)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
      {
        id: "apuracao",
        title: "Apuração variação cambial tributável/dedutível",
        sourceRange: "VC2!B16:R19",
        lines: [
          { sourceRow: 17, kind: "calc", desc: "(+/-)Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000002000003000000", values: { D: "0,00", F: "0,00", Q: "0,00", R: "0,00" }, formulas: { D: "=ROUND(IF(VALUE(LALUR!$G$11)=1,IF('VC2'!$F$14>0,-'VC2'!$F$14,0),IFERROR(VLOOKUP('VC2'!$C17,SEMESTRE01,20,FALSE),0)),2)", F: "=SUM(D17,E17)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 18, kind: "calc", desc: "(+/-)Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000002000003000000", values: { D: "28.858.608,68", F: "28.858.608,68", Q: "38.128.801,96", R: "29.420.438,58" }, formulas: { D: "=ROUND(IF(VALUE(LALUR!$G$11)=1,IF('VC2'!$F$14<0,-'VC2'!$F$14,0),IFERROR(VLOOKUP('VC2'!$C18,SEMESTRE01,20,FALSE),0)),2)", F: "=SUM(D18,E18)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 19, kind: "check", desc: "CHECK - RECLASSIFICAÇÃO VC BRANCH", cosif: "", values: { F: "0,00", Q: "0,00", R: "0,00" }, formulas: { F: "=SUM(F17:F18,F14)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
      {
        id: "reclassificacao",
        title: "Reclassificação variação cambial tributável/dedutível",
        sourceRange: "VC2!B21:R24",
        lines: [
          { sourceRow: 22, kind: "calc", desc: "(+/-)Rdas Var. Camb. Hedge Ext Lei 14031", cosif: "7181000000002000003000000", values: { D: "0,00", E: "0,00", F: "0,00", Q: "0,00", R: "0,00" } as Partial<Record<VcCellKey, string>>, formulas: { D: "=F17", F: "=ROUND(D22-E22,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 23, kind: "calc", desc: "(+/-)Desp Var. Camb. Hedge Ext Lei 14031", cosif: "8161000000002000003000000", values: { D: "28.858.608,68", F: "(1.717.902,95)", Q: "0,00", R: "0,00" }, formulas: { D: "=F18", E: "=ROUND(IFERROR(VLOOKUP($C23,INDIRECT(\"SEMESTRE\"&LALUR!$G$11),20,FALSE),0)+IFERROR(VLOOKUP($C23,INDIRECT(\"SEMESTRE\"&TEXT(VALUE(LALUR!$G$11)-1,\"00\")),20,FALSE),0),2)", F: "=ROUND(D23-E23,2)" }, engineStatus: "preserved_formula_pending_engine" },
          { sourceRow: 24, kind: "check", desc: "CHECK - RECLASSIFICAÇÃO VC BRANCH", cosif: "", values: { F: "(1.717.902,95)", Q: "0,00", R: "0,00" }, formulas: { F: "=SUM(F22:F23)" }, engineStatus: "preserved_formula_pending_engine" },
        ],
      },
    ],
    ptaxRows: [],
  },
};
