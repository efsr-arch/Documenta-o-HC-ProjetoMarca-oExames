import api from './api';

export interface SetorOption { id: string; nome: string; }
export interface PedidoAcesso {
  id: string; nome: string; email: string; identificacao_funcional: string; setor_id: string;
  situacao: 'pendente'|'aprovado'|'recusado'; revisao: number; solicitado_em: string;
  decidido_em?: string|null; decidido_por?: string|null; motivo?: string|null;
}
export interface EventoAcesso { id: string; acao: string; ator_id?: string|null; motivo?: string|null; horario: string; anterior?: any; novo?: any; }

export const acessoService = {
  async setoresPublicos() { return (await api.get<SetorOption[]>('/api/publico/setores')).data; },
  async solicitar(payload: {nome:string; email:string; identificacaoFuncional?:string; identificacao_funcional?:string; setorId?:string; setor_id?:string}) {
    const body = {
      nome: payload.nome,
      email: payload.email,
      identificacao_funcional: payload.identificacao_funcional ?? payload.identificacaoFuncional,
      setor_id: payload.setor_id ?? payload.setorId,
    };
    return (await api.post('/api/publico/solicitacoes-acesso', body)).data as {status:string};
  },
  async listarPedidos(params: {situacao?: string; busca?: string} = {}) {
    return (await api.get<PedidoAcesso[]>('/api/acesso/pedidos', { params })).data;
  },
  async decidir(id: string, payload: {decisao:'aprovado'|'recusado'; motivo?: string|null; revisao:number}) {
    return (await api.post(/api/acesso/pedidos//decisao, payload)).data;
  },
  async listarEventos(pedidoId: string) {
    return (await api.get<EventoAcesso[]>(/api/acesso/pedidos//eventos)).data;
  },
  async equipe(setorId?: string) {
    return (await api.get('/api/acesso/equipe', { params: setorId ? {setor_id: setorId} : {} })).data;
  },
  async alterarVinculo(vinculoId: string, payload: {acao:'desativar'|'reativar'; motivo:string; revisao:number}) {
    return (await api.post(/api/acesso/equipe//alterar, payload)).data;
  },
  async identidadesDisponiveis() { return (await api.get('/api/acesso/identidades-disponiveis')).data; },
  async setores() { return (await api.get<SetorOption[]>('/api/acesso/setores')).data; },
  async provisionarCoordenadora(payload:{identidade_id:string; setor_id:string}) {
    return (await api.post('/api/acesso/provisionar-coordenadora', payload)).data;
  },
  async sessao() { return (await api.get('/api/acesso/sessao')).data; },
};
