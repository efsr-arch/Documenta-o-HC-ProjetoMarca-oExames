import api from './api';
import type {
  AcompanhamentoDetalhe,
  AcompanhamentoResumo,
  CancelarOuReagendarPayload,
  ConfirmarPacientePayload,
  GarantirAcompanhamentoPayload,
  PreparoExame,
  RegistrarAghuPayload,
  RegistrarContatoPayload,
  RegistrarDesfechoPayload,
  RegistrarPreparoPayload,
} from '../types/acompanhamento';

const BASE = '/api/acompanhamento';

export const acompanhamentoService = {
  async listar(): Promise<AcompanhamentoResumo[]> {
    const { data } = await api.get<AcompanhamentoResumo[]>(BASE);
    return data;
  },

  async listarPreparos(): Promise<PreparoExame[]> {
    const { data } = await api.get<PreparoExame[]>(`${BASE}/preparos`);
    return data;
  },

  async garantir(payload: GarantirAcompanhamentoPayload): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/garantir`, payload);
    return data;
  },

  async obter(id: number): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.get<AcompanhamentoDetalhe>(`${BASE}/${id}`);
    return data;
  },

  async registrarContato(
    id: number,
    payload: RegistrarContatoPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/${id}/contatos`, payload);
    return data;
  },

  async confirmarPaciente(
    id: number,
    payload: ConfirmarPacientePayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(
      `${BASE}/${id}/confirmar-paciente`,
      payload,
    );
    return data;
  },

  async registrarAghu(
    id: number,
    payload: RegistrarAghuPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/${id}/registrar-aghu`, payload);
    return data;
  },

  async registrarPreparo(
    id: number,
    payload: RegistrarPreparoPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(
      `${BASE}/${id}/registrar-preparo`,
      payload,
    );
    return data;
  },

  async registrarDesfecho(
    id: number,
    payload: RegistrarDesfechoPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/${id}/desfecho`, payload);
    return data;
  },

  async cancelar(
    id: number,
    payload: CancelarOuReagendarPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/${id}/cancelar`, payload);
    return data;
  },

  async reagendar(
    id: number,
    payload: CancelarOuReagendarPayload,
  ): Promise<AcompanhamentoDetalhe> {
    const { data } = await api.post<AcompanhamentoDetalhe>(`${BASE}/${id}/reagendar`, payload);
    return data;
  },
};
