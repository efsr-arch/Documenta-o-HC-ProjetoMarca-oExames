import { z } from 'zod';

export const criteriosPrioridade = ['sid', 'localizacao', 'especialidade'] as const;
export type CriterioPrioridade = typeof criteriosPrioridade[number];
export const rotulosPrioridade: Record<CriterioPrioridade, string> = {
  sid: 'SID', localizacao: 'Localização', especialidade: 'Especialidade',
};
export const regraSintetica = 'Valor normalizado sintético (0 a 100)';
export interface EvidenciaNormalizada {
  valor: number | null;
  origem: 'fixture_sintetico';
  regraDeNormalizacao: typeof regraSintetica;
}
export type EvidenciasPrioridade = Partial<Record<CriterioPrioridade, EvidenciaNormalizada>>;

const peso = z.number().finite().int().min(0).max(100);
const valor = z.number().finite().min(0).max(100).nullable().optional();
export const esquemaPesos = z.object({ sid: peso, localizacao: peso, especialidade: peso }).strict()
  .refine(pesos => pesos.sid + pesos.localizacao + pesos.especialidade === 100, 'Os pesos devem somar 100%.');
export const esquemaValores = z.object({ sid: valor, localizacao: valor, especialidade: valor }).strict();
export type PesosPrioridade = z.infer<typeof esquemaPesos>;
export type ValoresPrioridade = z.infer<typeof esquemaValores>;
export const pesosIniciais: Readonly<PesosPrioridade> = Object.freeze({ sid: 34, localizacao: 33, especialidade: 33 });

export interface PontuacaoPrioridade {
  pontuacao: number | null;
  faltantes: CriterioPrioridade[];
  contribuicoes: Record<CriterioPrioridade, number | null>;
}
export interface ResultadoItemPrioridade extends PontuacaoPrioridade {
  versao: number;
}
interface ItemAvaliavel {
  id: string;
  evidenciasPrioridade?: EvidenciasPrioridade;
  prioridadeCongelada?: ResultadoItemPrioridade;
}
export interface ProtocoloAvaliavel extends ItemAvaliavel {
  codigoExterno?: string;
  exame: string;
  situacao: string;
  informacoesPendentes?: readonly string[];
  origem?: 'AGHU';
  exames?: readonly (ItemAvaliavel & { codigo: string; nome: string | null })[];
}
export interface ResultadoProtocolo {
  pontuacao: number | null;
  elegivel: boolean;
  incompleta: boolean;
  itens: { id: string; nome: string; resultado: ResultadoItemPrioridade | null; congelada: boolean }[];
}

export function evidenciasSinteticas(sid: number | null = null, localizacao: number | null = null,
  especialidade: number | null = null): EvidenciasPrioridade {
  const evidencia = (valor: number | null): EvidenciaNormalizada =>
    ({ valor, origem: 'fixture_sintetico', regraDeNormalizacao: regraSintetica });
  return { sid: evidencia(sid), localizacao: evidencia(localizacao), especialidade: evidencia(especialidade) };
}

/** Calcula a parcela decimal antes da conversão final para Number. */
function parcelaPonderada(valor: number, peso: number) {
  const [mantissa, expoente = '0'] = valor.toString().split('e');
  const [inteira, fracao = ''] = mantissa.split('.');
  return { algarismos: BigInt(inteira + fracao) * BigInt(peso), casas: fracao.length - Number(expoente) + 2 };
}

export function calcularPrioridade(entradaPesos: PesosPrioridade, entradaValores: ValoresPrioridade): PontuacaoPrioridade {
  const pesos = esquemaPesos.parse(entradaPesos);
  const valores = esquemaValores.parse(entradaValores);
  const contribuicoes: PontuacaoPrioridade['contribuicoes'] = { sid: null, localizacao: null, especialidade: null };
  const faltantes: CriterioPrioridade[] = [];
  const parcelas: ReturnType<typeof parcelaPonderada>[] = [];
  for (const criterio of criteriosPrioridade) {
    const nota = valores[criterio];
    const peso = pesos[criterio];
    if (peso === 0) {
      contribuicoes[criterio] = 0;
    } else if (nota === undefined || nota === null) {
      faltantes.push(criterio);
    } else {
      const parcela = parcelaPonderada(nota, peso);
      parcelas.push(parcela);
      contribuicoes[criterio] = Number(`${parcela.algarismos}e-${parcela.casas}`);
    }
  }
  if (faltantes.length) return { pontuacao: null, faltantes, contribuicoes };
  const casas = Math.max(...parcelas.map(parcela => parcela.casas));
  const soma = parcelas.reduce((total, parcela) =>
    total + parcela.algarismos * 10n ** BigInt(casas - parcela.casas), 0n);
  return { pontuacao: Number(`${soma}e-${casas}`), faltantes, contribuicoes };
}

function valoresDoItem(item: ItemAvaliavel): ValoresPrioridade {
  return Object.fromEntries(criteriosPrioridade.map(criterio => {
    const evidencia = item.evidenciasPrioridade?.[criterio];
    return [criterio, evidencia?.origem === 'fixture_sintetico' && evidencia.regraDeNormalizacao === regraSintetica
      ? evidencia.valor : null];
  }));
}

export function avaliarProtocolo(protocolo: ProtocoloAvaliavel, pesos: PesosPrioridade, versao: number): ResultadoProtocolo {
  const aberto = ['Pendente', 'Em análise', 'Aguardando vaga'].includes(protocolo.situacao)
    && !protocolo.informacoesPendentes?.length && !protocolo.prioridadeCongelada;
  const exames = protocolo.exames?.length ? protocolo.exames : [{ ...protocolo, codigo: '', nome: protocolo.exame }];
  const itens = exames.map(item => {
    const congelada = item.prioridadeCongelada ?? (exames.length === 1 ? protocolo.prioridadeCongelada : undefined);
    const resultado = congelada
      ? { ...congelada, faltantes: [...congelada.faltantes], contribuicoes: { ...congelada.contribuicoes } }
      : aberto ? { ...calcularPrioridade(pesos, protocolo.origem === 'AGHU' ? {} : valoresDoItem(item)), versao } : null;
    return { id: item.id, nome: item.nome || item.codigo, resultado, congelada: Boolean(congelada) };
  });
  const notas = itens.flatMap(item => item.resultado?.pontuacao == null ? [] : [item.resultado.pontuacao]);
  return {
    pontuacao: protocolo.prioridadeCongelada ? protocolo.prioridadeCongelada.pontuacao
      : notas.reduce<number | null>((maior, nota) => maior === null ? nota : Math.max(maior, nota), null),
    elegivel: aberto && itens.some(item => !item.congelada),
    incompleta: protocolo.prioridadeCongelada?.pontuacao === null || itens.some(item => item.resultado?.pontuacao === null),
    itens,
  };
}

export function ordenarPorPrioridade<T extends ProtocoloAvaliavel>(fila: readonly T[], pesos: PesosPrioridade, versao: number) {
  const avaliadas = fila.map((solicitacao, entrada) => ({ solicitacao, entrada, resultado: avaliarProtocolo(solicitacao, pesos, versao) }));
  const ordenadas = avaliadas.filter(item => item.resultado.elegivel).sort((a, b) =>
    (b.resultado.pontuacao ?? -1) - (a.resultado.pontuacao ?? -1)
    || a.entrada - b.entrada || a.solicitacao.id.localeCompare(b.solicitacao.id));
  let indice = 0;
  return avaliadas.map(item => item.resultado.elegivel ? ordenadas[indice++] : item);
}
