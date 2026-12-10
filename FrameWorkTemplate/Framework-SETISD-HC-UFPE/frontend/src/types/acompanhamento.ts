export type StatusAcompanhamento =
  | 'PENDENTE'
  | 'EM_ANALISE'
  | 'CONTATO_EM_ANDAMENTO'
  | 'CONFIRMADO_PACIENTE'
  | 'AGENDADO_AGHU'
  | 'REALIZADO'
  | 'NAO_COMPARECEU'
  | 'CANCELADO';

export type CanalContato = 'WHATSAPP_INSTITUCIONAL' | 'TELEFONE' | 'PRESENCIAL';

export type ResultadoContato =
  | 'ACEITE'
  | 'RECUSA'
  | 'SEM_RESPOSTA'
  | 'OUTRA_DATA'
  | 'INDISPONIVEL';

export type DesfechoFinal = 'REALIZADO' | 'NAO_COMPARECEU';

export interface AcompanhamentoResumo {
  item_solicitacao_id?: number | null;
  id: number;
  item_key: string;
  item_solicitacao_id?: number | null;
  solicitacao_id: string;
  codigo_externo: string | null;
  paciente: string;
  prontuario: string | null;
  exame_codigo: string | null;
  exame_nome: string;
  clinica: string | null;
  unidade_solicitante: string | null;
  data_solicitacao: string | null;
  responsavel: string;
  status: StatusAcompanhamento;
  versao: number;
  created_at: string;
  updated_at: string;
}

export interface AgendamentoExame {
  id: number;
  acompanhamento_id: number;
  ativo: boolean;
  data_agendada: string;
  hora_agendada: string;
  local_execucao: string;
  slot_referencia: string | null;
  observacao_vaga: string | null;
  confirmado_paciente_em: string;
  confirmado_por: string;
  aghu_conferido: boolean;
  aghu_referencia: string | null;
  aghu_registrado_em: string | null;
  aghu_registrado_por: string | null;
  preparo_id: number | null;
  preparo_versao: number | null;
  preparo_canal: CanalContato | null;
  preparo_enviado_em: string | null;
  preparo_enviado_por: string | null;
  desfecho: string | null;
  desfecho_em: string | null;
  desfecho_por: string | null;
  motivo_desfecho: string | null;
  aghu_liberacao_conferida: boolean;
}

export interface ContatoPaciente {
  id: number;
  acompanhamento_id: number;
  canal: CanalContato;
  resultado: ResultadoContato;
  data_proposta: string | null;
  hora_proposta: string | null;
  observacao: string | null;
  registrado_por: string;
  registrado_em: string;
}

export interface PreparoExame {
  id: number;
  exame_chave: string;
  exame_nome: string;
  versao: number;
  titulo: string;
  instrucoes: string;
  demonstrativo: boolean;
  ativo: boolean;
  updated_at: string;
}

export interface EventoAcompanhamento {
  id: number;
  acompanhamento_id: number;
  tipo_evento: string;
  descricao: string;
  status_anterior: string | null;
  status_novo: string | null;
  motivo: string | null;
  usuario: string;
  criado_em: string;
}

export interface AcompanhamentoDetalhe {
  acompanhamento: AcompanhamentoResumo;
  agendamento_ativo: AgendamentoExame | null;
  agendamentos_anteriores: AgendamentoExame[];
  contatos: ContatoPaciente[];
  preparo_sugerido: PreparoExame | null;
  eventos: EventoAcompanhamento[];
}

export interface GarantirAcompanhamentoPayload {
  item_solicitacao_id?: number | null;
  item_key: string;
  solicitacao_id: string;
  codigo_externo?: string | null;
  paciente: string;
  prontuario?: string | null;
  exame_codigo?: string | null;
  exame_nome: string;
  clinica?: string | null;
  unidade_solicitante?: string | null;
  data_solicitacao?: string | null;
  responsavel?: string;
  situacao_inicial?: string;
}

export interface RegistrarContatoPayload {
  canal: CanalContato;
  resultado: ResultadoContato;
  data_proposta?: string | null;
  hora_proposta?: string | null;
  observacao?: string | null;
  versao?: number;
}

export interface ConfirmarPacientePayload {
  data_agendada: string;
  hora_agendada: string;
  local_execucao: string;
  slot_referencia?: string | null;
  observacao_vaga?: string | null;
  canal_contato?: CanalContato;
  versao?: number;
}

export interface RegistrarAghuPayload {
  aghu_conferido: boolean;
  aghu_referencia?: string | null;
  versao?: number;
}

export interface RegistrarPreparoPayload {
  preparo_id?: number | null;
  preparo_catalogo_demo?: { versao: number; texto: string; fonte: string };
  canal: CanalContato;
  observacao?: string | null;
  versao?: number;
}

export interface RegistrarDesfechoPayload {
  desfecho: DesfechoFinal;
  observacao?: string | null;
  versao?: number;
}

export interface CancelarOuReagendarPayload {
  motivo: string;
  aghu_liberacao_conferida: boolean;
  versao?: number;
}

export const ROTULOS_STATUS: Record<StatusAcompanhamento, string> = {
  PENDENTE: 'Pendente',
  EM_ANALISE: 'Em análise',
  CONTATO_EM_ANDAMENTO: 'Contato em andamento',
  CONFIRMADO_PACIENTE: 'Confirmado pelo paciente',
  AGENDADO_AGHU: 'Agendado no AGHU',
  REALIZADO: 'Realizado',
  NAO_COMPARECEU: 'Não compareceu',
  CANCELADO: 'Cancelado',
};

export const ROTULOS_CANAL: Record<CanalContato, string> = {
  WHATSAPP_INSTITUCIONAL: 'WhatsApp institucional',
  TELEFONE: 'Telefone',
  PRESENCIAL: 'Presencial',
};

export const ROTULOS_RESULTADO_CONTATO: Record<ResultadoContato, string> = {
  ACEITE: 'Aceite do paciente',
  RECUSA: 'Recusa do paciente',
  SEM_RESPOSTA: 'Sem resposta',
  OUTRA_DATA: 'Solicitou outra data',
  INDISPONIVEL: 'Contato indisponível',
};

export const SITUACOES_FILA: string[] = [
  'Pendente',
  'Em análise',
  'Contato em andamento',
  'Confirmado pelo paciente',
  'Agendado no AGHU',
  'Realizado',
  'Não compareceu',
  'Cancelado',
];

export function rotuloStatus(status: string): string {
  return ROTULOS_STATUS[status as StatusAcompanhamento] ?? status;
}

export function classeSituacao(situacao: string): string {
  switch (situacao) {
    case 'Em análise':
    case 'EM_ANALISE':
      return 'analise';
    case 'Contato em andamento':
    case 'CONTATO_EM_ANDAMENTO':
      return 'contato';
    case 'Confirmado pelo paciente':
    case 'CONFIRMADO_PACIENTE':
      return 'confirmado';
    case 'Agendado no AGHU':
    case 'AGENDADO_AGHU':
      return 'agendado';
    case 'Realizado':
    case 'REALIZADO':
      return 'realizado';
    case 'Não compareceu':
    case 'NAO_COMPARECEU':
      return 'ausencia';
    case 'Cancelado':
    case 'CANCELADO':
      return 'cancelado';
    default:
      return 'pendente';
  }
}

export interface AcoesPermitidas {
  contato: boolean;
  confirmarPaciente: boolean;
  painelAghuVisivel: boolean;
  registrarAghu: boolean;
  registrarPreparo: boolean;
  registrarDesfecho: boolean;
  reagendar: boolean;
  cancelar: boolean;
  exigeConferenciaAghuAoAlterar: boolean;
}

export function obterAcoesPermitidas(status: StatusAcompanhamento): AcoesPermitidas {
  const preConfirmacao =
    status === 'PENDENTE' || status === 'EM_ANALISE' || status === 'CONTATO_EM_ANDAMENTO';
  return {
    contato: preConfirmacao,
    confirmarPaciente: preConfirmacao,
    painelAghuVisivel: status === 'CONFIRMADO_PACIENTE' || status === 'AGENDADO_AGHU',
    registrarAghu: status === 'CONFIRMADO_PACIENTE',
    registrarPreparo: status === 'CONFIRMADO_PACIENTE' || status === 'AGENDADO_AGHU',
    registrarDesfecho: status === 'AGENDADO_AGHU',
    reagendar: status === 'CONFIRMADO_PACIENTE' || status === 'AGENDADO_AGHU',
    cancelar: preConfirmacao || status === 'CONFIRMADO_PACIENTE' || status === 'AGENDADO_AGHU',
    exigeConferenciaAghuAoAlterar: status === 'AGENDADO_AGHU',
  };
}

export function chaveItemExame(
  solicitacaoId: string,
  exameIdOuCodigo?: string | null,
  exameNome?: string | null,
): string {
  const sufixo = (exameIdOuCodigo || exameNome || 'unico')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
  return `${solicitacaoId}::${sufixo || 'unico'}`;
}

export function formatarDataBr(dataIso?: string | null): string {
  if (!dataIso) return 'Não informado';
  const parte = dataIso.slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(parte)) return dataIso;
  return parte.split('-').reverse().join('/');
}

export function formatarDataHoraBr(dataHoraIso?: string | null): string {
  if (!dataHoraIso) return 'Não informado';
  const dt = new Date(dataHoraIso);
  if (Number.isNaN(dt.getTime())) return dataHoraIso;
  return new Intl.DateTimeFormat('pt-BR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(dt);
}
