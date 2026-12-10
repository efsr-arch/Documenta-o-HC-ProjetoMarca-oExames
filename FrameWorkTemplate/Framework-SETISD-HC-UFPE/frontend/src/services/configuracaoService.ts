import api from './api';

export const configuracaoService = {
  async listarPreparos(params: {setor_id:string; busca?:string; situacao?:string}) {
    return (await api.get('/api/configuracao/preparos', { params })).data;
  },
  async detalharPreparo(params: {setor_id:string; chave:string}) {
    return (await api.get('/api/configuracao/preparos/detalhe', { params })).data;
  },
  async cadastrarExame(payload: {sistema:'AGHU'|'local'; codigo:string; nome_exame:string; contexto?:string}) {
    return (await api.post('/api/configuracao/preparos/exames', payload)).data;
  },
  async salvarRascunho(payload: any) { return (await api.post('/api/configuracao/preparos/rascunho', payload)).data; },
  async comando(payload: any) { return (await api.post('/api/configuracao/preparos/comando', payload)).data; },
  async obterPrioridade(setor_id: string) { return (await api.get('/api/configuracao/prioridade', { params:{setor_id} })).data; },
  async publicarPrioridade(payload: any) { return (await api.post('/api/configuracao/prioridade/publicar', payload)).data; },
};
