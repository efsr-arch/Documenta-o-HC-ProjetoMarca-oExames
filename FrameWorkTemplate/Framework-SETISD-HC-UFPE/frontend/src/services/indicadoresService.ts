import api from './api';

export interface IndicadoresAgregados {
  total_solicitacoes: number;
  pendencias_abertas: number;
  por_status: Record<string, number>;
  por_setor: Record<string, number>;
}

export const indicadoresService = {
  async agregados(): Promise<IndicadoresAgregados> {
    const { data } = await api.get<IndicadoresAgregados>('/api/indicadores/agregados');
    return data;
  },
};
