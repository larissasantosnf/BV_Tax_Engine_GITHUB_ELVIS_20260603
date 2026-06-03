// Blueprints visuais por sheet — extraídos da planilha da Dani.
// Servem apenas como "skin": ordem, label curto e tipo de coluna para o
// SheetTable. NÃO contêm valores, fórmulas ou regras fiscais.
//
// Regras:
//  - cada slot tem `match`: regex(s) usadas para reconhecer a coluna real
//    do backend (qualquer um casa). Se nenhum slot encontrar a coluna,
//    ela ainda é mostrada (no fim). Colunas reais nunca somem.
//  - `kind` controla render: label (texto), num (pt-BR à direita),
//    check (✓/✗/—), cosif (mono cinza compacto), text (texto comum).
//  - `width` é dica em px (usada quando table-layout fixed). Opcional.

export type SlotKind = "label" | "num" | "check" | "cosif" | "text" | "code";

export interface SlotDef {
  /** Cabeçalho mostrado na UI (curto). */
  label: string;
  /** Padrões para casar a coluna real vinda do Flask. */
  match: RegExp[];
  kind: SlotKind;
  width?: number; // px, sugestão
  /** Cabeçalho longo para tooltip (opcional). */
  long?: string;
}

export interface SheetBlueprint {
  /** Aliases aceitos no nome da sheet vindo do backend. */
  aliases: string[];
  /** Título institucional do card. */
  title: string;
  subtitle?: string;
  /** Slots na ordem visual desejada. */
  slots: SlotDef[];
  /** Densidade — "compact" (default) ou "dense" (mais apertado). */
  density?: "compact" | "dense";
}

// Larguras padrão por tipo, usadas quando o slot não informar `width`.
export const DEFAULT_WIDTH: Record<SlotKind, number | undefined> = {
  label: undefined, // flex
  text: undefined,
  num: 118,
  check: 44,
  cosif: 96,
  code: 96,
};

export const BLUEPRINTS: SheetBlueprint[] = [
  {
    aliases: ["LAIR"],
    title: "LAIR · Apuração do Resultado",
    subtitle: "Apuração do Resultado antes do IRPJ e CSLL",
    density: "compact",
    slots: [
      { label: "Apuração do Resultado", match: [/apura.*resultado/i, /natureza/i, /descri/i, /conta/i], kind: "label" },
      { label: "1º Sem.", match: [/1[ºo°]?\s*sem/i], kind: "num", width: 110 },
      { label: "2º Sem.", match: [/2[ºo°]?\s*sem/i], kind: "num", width: 110 },
      { label: "Acum. Atual", match: [/v\.?\s*atual\b(?!.*anter)/i, /acumulado.*atual/i, /^atual$/i], kind: "num", width: 130 },
      { label: "Acum. Anterior", match: [/v\.?\s*anterior/i, /acumulado.*anterior/i, /^anterior$/i], kind: "num", width: 130 },
      { label: "Δ Atual × Anterior", match: [/atual\s*x\s*anterior/i, /v\.?\s*atual\s*x/i, /diferen/i, /varia/i], kind: "num", width: 140 },
    ],
  },
  {
    aliases: ["LEAD", "Lead"],
    title: "LEAD · Validação das contas",
    subtitle: "Saldo do balancete × Apurado",
    density: "compact",
    slots: [
      { label: "Conta", match: [/^conta$/i, /c[óo]digo/i, /n[ºo]?\s*conta/i], kind: "code", width: 160 },
      { label: "Descrição", match: [/descri/i, /natureza/i, /nome/i], kind: "label" },
      { label: "Saldo Balancete", match: [/saldo.*balancete/i, /balancete/i, /^saldo$/i], kind: "num", width: 140 },
      { label: "Apurado", match: [/apurado/i, /apura/i], kind: "num", width: 140 },
      { label: "Diferença", match: [/diferen/i, /delta/i, /varia/i], kind: "num", width: 130 },
      { label: "Check", match: [/^check$/i, /status/i, /ok\?/i], kind: "check", width: 60 },
    ],
  },
  {
    aliases: ["LALUR"],
    title: "LALUR · Livro de Apuração do Lucro Real",
    subtitle: "Adições, exclusões e compensações",
    density: "compact",
    slots: [
      { label: "Bloco / Conta", match: [/bloco/i, /grupo/i, /natureza/i, /descri/i, /conta/i, /apura/i], kind: "label" },
      { label: "COSIF", match: [/cosif/i], kind: "cosif" },
      { label: "Base", match: [/^base$/i, /valor.*base/i], kind: "num", width: 130 },
      { label: "IRPJ", match: [/irpj/i], kind: "num", width: 130 },
      { label: "CSLL", match: [/csll/i], kind: "num", width: 130 },
      { label: "Total", match: [/^total$/i, /soma/i], kind: "num", width: 130 },
    ],
  },
  {
    aliases: ["Balancete", "01", "01  Jan-25 Cisão", "01 Jan-25 Cisão"],
    title: "Balancete",
    subtitle: "Balancete consolidado do período",
    density: "dense",
    slots: [
      { label: "Agência", match: [/ag[êe]ncia/i], kind: "code", width: 70 },
      { label: "Descrição", match: [/descri/i], kind: "label" },
      { label: "Conta", match: [/conta\s*cont/i, /^conta$/i], kind: "code", width: 150 },
      { label: "Ident.", match: [/identif/i], kind: "code", width: 50 },
      { label: "Grau", match: [/grau/i], kind: "code", width: 50 },
      { label: "Saldo Anterior", match: [/saldo\s*anter/i], kind: "num", width: 130 },
      { label: "S", match: [/sinal\s*saldo\s*anter/i], kind: "code", width: 32 },
      { label: "Débito", match: [/débito|debito/i], kind: "num", width: 130 },
      { label: "Crédito", match: [/crédito|credito/i], kind: "num", width: 130 },
      { label: "Saldo Atual", match: [/saldo\s*atual/i], kind: "num", width: 130 },
      { label: "S", match: [/sinal\s*saldo\s*atual/i], kind: "code", width: 32 },
      { label: "Tipo", match: [/tipo\s*de\s*conta/i, /^tipo$/i], kind: "code", width: 50 },
    ],
  },
  {
    aliases: ["AA", "A A"],
    title: "AA · Auxiliar",
    density: "dense",
    slots: [
      { label: "Conta", match: [/^conta$/i, /c[óo]digo/i], kind: "code", width: 150 },
      { label: "Descrição", match: [/descri/i], kind: "label" },
      { label: "Saldo", match: [/saldo/i], kind: "num" },
    ],
  },
  {
    aliases: ["ISS"],
    title: "ISS · Cálculo ISSQN",
    slots: [
      { label: "COSIF", match: [/cosif/i], kind: "cosif", width: 140 },
      { label: "Descrição", match: [/descri/i], kind: "label" },
      { label: "Código SP", match: [/c[óo]digo.*sp/i, /^c[óo]digo$/i], kind: "code", width: 90 },
      { label: "V. Atual", match: [/v\.?\s*atual\b(?!.*anter)/i, /consolidado.*atual/i], kind: "num" },
      { label: "V. Anterior", match: [/v\.?\s*anterior/i], kind: "num" },
      { label: "Δ", match: [/atual\s*x/i, /diferen/i, /varia/i], kind: "num", width: 120 },
    ],
  },
  {
    aliases: ["P&C", "PC"],
    title: "P&C · Base de cálculo PIS/COFINS",
    slots: [
      { label: "Razão / Descrição", match: [/raz[ãa]o|descri|natureza/i], kind: "label" },
      { label: "COSIF", match: [/cosif|conta\s*cosif/i], kind: "cosif", width: 110 },
      { label: "Mês", match: [/^\d{2}\/\d{4}$|^mês$/i], kind: "num" },
      { label: "V. Atual", match: [/v\.?\s*atual\b(?!.*anter)/i], kind: "num" },
      { label: "V. Anterior", match: [/v\.?\s*anterior/i], kind: "num" },
    ],
  },
  {
    aliases: ["P&C PGTO", "PC-PGTO", "P&C-PGTO", "PCPGTO"],
    title: "P&C · Pagamentos",
    slots: [
      { label: "Descrição", match: [/descri|raz[ãa]o/i], kind: "label" },
      { label: "COSIF", match: [/cosif/i], kind: "cosif" },
      { label: "Valor", match: [/valor|saldo/i], kind: "num" },
    ],
  },
  {
    aliases: ["IRPJ"],
    title: "IRPJ · Apuração do Imposto",
    slots: [
      { label: "Conta / Descrição", match: [/descri|conta|natureza/i], kind: "label" },
      { label: "Mês", match: [/\d{2}\/\d{4}/], kind: "num" },
      { label: "Total", match: [/total|acumulado/i], kind: "num" },
    ],
  },
  {
    aliases: ["CSLL"],
    title: "CSLL · Apuração da Contribuição",
    slots: [
      { label: "Conta / Descrição", match: [/descri|conta|natureza/i], kind: "label" },
      { label: "Mês", match: [/\d{2}\/\d{4}/], kind: "num" },
      { label: "Total", match: [/total|acumulado/i], kind: "num" },
    ],
  },
  {
    aliases: ["Cessão", "Cessao"],
    title: "Cessão · Controle de deduções",
    slots: [
      { label: "Dt. Cessão", match: [/dt\.?\s*cess/i], kind: "text", width: 100 },
      { label: "Contrato", match: [/contrato/i], kind: "code", width: 110 },
      { label: "Cliente", match: [/nome|cliente/i], kind: "label" },
      { label: "Produto", match: [/produto/i], kind: "text", width: 100 },
      { label: "Área", match: [/[áa]rea/i], kind: "text", width: 80 },
      { label: "Dt. Início", match: [/dt\.?\s*inicio|dt\.?\s*início/i], kind: "text", width: 100 },
      { label: "Dt. Venc.", match: [/dt\.?\s*venc/i], kind: "text", width: 100 },
      { label: "CNPJ", match: [/cnpj/i], kind: "code", width: 140 },
      { label: "Dt. Transf.", match: [/transf/i], kind: "text", width: 100 },
      { label: "Valor", match: [/^valor$/i], kind: "num" },
      { label: "Recuperação", match: [/recupera/i], kind: "num" },
      { label: "Haircut", match: [/haircut/i], kind: "num" },
    ],
  },
  {
    aliases: ["CT"],
    title: "CT · Crédito Tributário",
    slots: [
      { label: "Descrição", match: [/descri|natureza|conta/i], kind: "label" },
      { label: "S.I. 2025", match: [/s\.?i\.?\s*2025/i], kind: "num" },
      { label: "Saldo", match: [/saldo/i], kind: "num" },
      { label: "Cisão", match: [/cis[ãa]o/i], kind: "num" },
      { label: "Majoração", match: [/majora/i], kind: "num" },
      { label: "Ajustes ECF", match: [/ajustes?.*ecf|^ecf$/i], kind: "num" },
      { label: "Entradas", match: [/entradas/i], kind: "num" },
      { label: "Saídas", match: [/sa[íi]das/i], kind: "num" },
      { label: "IR/CS", match: [/^ir\/?cs$|^ir$|^cs$/i], kind: "num" },
    ],
  },
  {
    aliases: ["OFD"],
    title: "OFD · Outras Diferenças",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Valor", match: [/valor|saldo|base/i], kind: "num" },
    ],
  },
  {
    aliases: ["Goodwill"],
    title: "Goodwill",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Valor", match: [/valor|saldo|base/i], kind: "num" },
    ],
  },
  {
    aliases: ["EST-IRCS", "Est-IRCS"],
    title: "EST-IRCS · Estimativas IR/CS",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Base", match: [/^base$|valor/i], kind: "num" },
      { label: "IRPJ", match: [/irpj/i], kind: "num" },
      { label: "CSLL", match: [/csll/i], kind: "num" },
    ],
  },
  {
    aliases: ["CONT"],
    title: "CONT · Contingências",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Valor", match: [/valor|saldo|base/i], kind: "num" },
    ],
  },
  {
    aliases: ["VC1-VC2", "VC1/VC2", "VC1", "VC2"],
    title: "VC1 / VC2",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "VC1", match: [/vc1/i], kind: "num" },
      { label: "VC2", match: [/vc2/i], kind: "num" },
    ],
  },
  {
    aliases: ["PREV"],
    title: "PREV · Previdência",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Valor", match: [/valor|saldo|base/i], kind: "num" },
    ],
  },
  {
    aliases: ["ANT-IRCS", "Ant-IRCS"],
    title: "ANT-IRCS · Antecipações IR/CS",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Base", match: [/^base$|valor/i], kind: "num" },
      { label: "IRPJ", match: [/irpj/i], kind: "num" },
      { label: "CSLL", match: [/csll/i], kind: "num" },
    ],
  },
  {
    aliases: ["DOA", "Doa"],
    title: "DOA · Doações",
    slots: [
      { label: "Descrição", match: [/descri|natureza/i], kind: "label" },
      { label: "Valor", match: [/valor|saldo|base/i], kind: "num" },
    ],
  },
  {
    aliases: ["Check PDD", "Check-PDD", "CheckPDD"],
    title: "Check PDD · Conciliação",
    slots: [
      { label: "Patrimônio", match: [/patrim/i], kind: "num" },
      { label: "Resultado", match: [/resultado/i], kind: "num" },
      { label: "Diferença", match: [/diferen/i], kind: "num" },
      { label: "Legado", match: [/legado/i], kind: "text", width: 80 },
    ],
  },
];

/** Normaliza o nome para comparação (sem acento, lower, sem espaços/símbolos). */
function normName(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "");
}

export function findBlueprint(name?: string | null): SheetBlueprint | null {
  if (!name) return null;
  const n = normName(name);
  for (const b of BLUEPRINTS) {
    if (b.aliases.some((a) => normName(a) === n)) return b;
  }
  return null;
}
