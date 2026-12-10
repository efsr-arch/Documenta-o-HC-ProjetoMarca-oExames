import api from './api';

export const filaService = {
  async listar(params: {setor_id?: string; status?: string} = {}) {
    return (await api.get('/api/filas/solicitacoes', { params })).data;
  },
  async detalhe(id: string) { return (await api.get(/api/filas/solicitacoes/)).data; },
  async confirmarImportacao(payload: any) {
    return (await api.post('/api/filas/importacoes/confirmar', payload)).data;
  },
  async atribuir(id: string, payload: {responsavel_vinculo_id?: string|null; revisao:number}) {
    return (await api.post(/api/filas/solicitacoes//atribuir, payload)).data;
  },
  async situacao(id: string, payload: {status:string; motivo?:string|null; revisao:number}) {
    return (await api.post(/api/filas/solicitacoes//situacao, payload)).data;
  },
  async resolverPendencia(id: number, payload: {decisao:string; observacao?:string|null}) {
    return (await api.post(/api/filas/pendencias//resolver, payload)).data;
  },
};
