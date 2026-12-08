import type { EvidenciasPrioridade, ResultadoItemPrioridade } from '../domain/prioridade';

export interface AtribuicaoFila {
  vinculoId: string;
  revisao: number;
}

export interface ItemExame {
  id: string;
  linha: number;
  codigo: string;
  nome: string | null;
  contextoPreparo?: string;
  evidenciasPrioridade?: EvidenciasPrioridade;
  prioridadeCongelada?: ResultadoItemPrioridade;
}

/** Contrato das filas, incluindo os registros demonstrativos anteriores à importação. */
export interface SolicitacaoFila {
  id: string;
  codigoExterno?: string;
  paciente: string;
  prontuario?: string | null;
  codigoPaciente?: string | null;
  exame: string;
  codigoPreparoLocal?: string;
  contextoPreparo?: string;
  exames?: ItemExame[];
  clinica: string;
  unidadeSolicitante?: string | null;
  data: string;
  dataOriginal?: string;
  origem?: 'AGHU';
  solicitante?: { codigo: string | null; nome: string | null };
  situacao: string;
  responsavel: string;
  atribuicao?: AtribuicaoFila;
  loteId?: number;
  informacoesPendentes?: string[];
  evidenciasPrioridade?: EvidenciasPrioridade;
  prioridadeCongelada?: ResultadoItemPrioridade;
}

export function nomesExames(item: Pick<SolicitacaoFila, 'exame' | 'exames'>): string[] {
  return item.exames?.map(exame => exame.nome || exame.codigo) ?? [item.exame];
}
