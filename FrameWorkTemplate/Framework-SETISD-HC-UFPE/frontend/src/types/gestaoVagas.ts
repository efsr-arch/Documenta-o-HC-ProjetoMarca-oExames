export type TurnoGrade = 'Manhã' | 'Tarde' | 'Integral';

export type StatusGrade = 'Disponível' | 'Últimas vagas' | 'Esgotada' | 'Bloqueada';

export interface GradeCapacidadeExame {
  id: string;
  exame: string;
  equipamento: string;
  turno: TurnoGrade;
  capacidadeBase: number;
  vagasExtras: number;
  vagasBloqueadas: number;
  vagasOcupadas: number;
  bloqueada: boolean;
  motivoBloqueio: string;
  aceitaContraste: boolean;
  suporteSedacao: boolean;
  ultimaAtualizacao: string;
}

export interface GradeCalculada extends GradeCapacidadeExame {
  capacidadeOperacional: number;
  vagasDisponiveis: number;
  taxaOcupacao: number;
  status: StatusGrade;
}

export type TipoRegraIncompatibilidade = 'exame_exame' | 'condicao_clinica' | 'recurso_grade';

export type SeveridadeIncompatibilidade = 'bloqueante' | 'alerta';

export interface RegraIncompatibilidade {
  id: string;
  titulo: string;
  tipo: TipoRegraIncompatibilidade;
  exameOrigem: string;
  exameConflitante?: string;
  condicaoClinica?: string;
  recursoExigido?: 'contraste' | 'sedacao';
  intervaloMinimoDias?: number;
  severidade: SeveridadeIncompatibilidade;
  ativa: boolean;
  descricao: string;
  orientacao: string;
}

export interface ResolucaoIncompatibilidade {
  justificativa: string;
  responsavel: string;
  dataHora: string;
}

export interface OcorrenciaIncompatibilidade {
  regraId: string;
  titulo: string;
  tipo: TipoRegraIncompatibilidade;
  severidade: SeveridadeIncompatibilidade;
  motivo: string;
  orientacao: string;
  protocoloConflitante?: string;
  exameConflitante?: string;
  resolvida: boolean;
  justificativaResolucao?: string;
  resolvidaPor?: string;
  resolvidaEm?: string;
}

export interface AnaliseDisponibilidade {
  grade: GradeCalculada | null;
  vagasDisponiveis: number;
  capacidadeOperacional: number;
  taxaOcupacao: number;
  statusVaga: StatusGrade | 'Sem grade';
  temVaga: boolean;
}

export interface AnaliseSolicitacao {
  disponibilidade: AnaliseDisponibilidade;
  incompatibilidades: OcorrenciaIncompatibilidade[];
  bloqueantesPendentes: number;
  alertasPendentes: number;
  resolvidas: number;
  podeEncaminhar: boolean;
  motivoBloqueio: string | null;
}

export interface ParametrosGestaoVagas {
  alertaOcupacaoCriticaPct: number;
  intervaloPadraoContrasteDias: number;
  bloquearEncaminhamentoSemVaga: boolean;
  exigirJustificativaAlerta: boolean;
}

export interface RegistroMovimentacaoVaga {
  id: string;
  dataHora: string;
  protocolo?: string;
  exame: string;
  acao: string;
  detalhe: string;
  responsavel: string;
}
