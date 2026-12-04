import type { SolicitacaoFila } from './solicitacao';

export type PrioridadeDemonstrativa = 0 | 20 | 40 | 60 | 80 | 100;

export interface SolicitacaoEspera extends Omit<SolicitacaoFila, 'responsavel'> {
  sid: string;
  localizacao: string;
  diasCorridos: number;
  especialidade: string;
  correspondeAoExame: boolean;
  prioridade: PrioridadeDemonstrativa;
  situacao: 'Aguardando vaga';
  observacoes: string;
}
