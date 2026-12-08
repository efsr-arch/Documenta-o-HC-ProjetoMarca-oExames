import type { SolicitacaoFila } from './solicitacao';

export interface SolicitacaoEspera extends Omit<SolicitacaoFila, 'responsavel'> {
  sid: string;
  localizacao: string;
  diasCorridos: number;
  especialidade: string;
  correspondeAoExame: boolean;
  situacao: 'Aguardando vaga';
  observacoes: string;
}
