import { computed, reactive, watch } from 'vue';
import { defineStore } from 'pinia';
import type { Capacidade } from '../domain/acessoSigex';
import { dadosIniciaisDemo, setoresDemo } from '../data/acessoSigexDemo';
import { useAuthStore } from './auth';
import { criarStoreFilas, useFilasStore } from './filas';
import { resumirEspera } from '../data/filaEspera';

import { criarRegistroRedistribuicao, type EventoRedistribuicao } from '../domain/redistribuicaoDemo';
import { criarRegistroPrioridade, type RegistroSetorial } from '../domain/registroPrioridade';
import { useAcessoSigexDemo } from './acessoSigexDemo';

const filasPorSetor = new Map<string, typeof useFilasStore>(setoresDemo.map(({ id }) => [
  id,
  id === dadosIniciaisDemo.setorId ? useFilasStore : criarStoreFilas('filas:' + id, false),
]));

export const useFilasAutorizadas = defineStore('filasAutorizadas', () => {
  const auth = useAuthStore();
  const demo = useAcessoSigexDemo();
  const redistribuicao = criarRegistroRedistribuicao(reactive<EventoRedistribuicao[]>([]));
  const prioridade = criarRegistroPrioridade(reactive(new Map<string, RegistroSetorial>()));

  /** Obtém exclusivamente a coleção do setor autorizado para a operação. */
  function obterFilas(capacidade: Capacidade) {
    const setorId = auth.sessaoSigex?.setorId;
    if (setorId && auth.pode(capacidade, { setorId })) return filasPorSetor.get(setorId)?.();
    return undefined;
  }

  const esperaOriginal = computed(() => obterFilas('fila.operar')?.espera ?? []);
  const marcacaoOriginal = computed(() => {
    const setorId = auth.sessaoSigex?.setorId;
    const filas = obterFilas('solicitacao.ler');
    return setorId && filas ? redistribuicao.projetar(setorId, filas.marcacao) : [];
  });
  const esperaOrdenada = computed(() => prioridade.ordenar(auth.sessaoSigex, esperaOriginal.value));
  const marcacaoOrdenada = computed(() => prioridade.ordenar(auth.sessaoSigex, marcacaoOriginal.value));
  const espera = computed(() => esperaOrdenada.value.map(item => item.solicitacao));
  const marcacao = computed(() => marcacaoOrdenada.value.map(item => item.solicitacao));
  const pontuacoes = computed(() => new Map([...marcacaoOrdenada.value, ...esperaOrdenada.value]
    .map(item => [item.solicitacao.id, item.resultado])));
  const previaImportacao = computed(() => obterFilas('solicitacao.importar')?.previaImportacao ?? null);
  const lotesImportados = computed(() => obterFilas('solicitacao.importar')?.lotesImportados ?? []);
  const resumoEspera = computed(() => resumirEspera(espera.value));

  // Rascunhos pertencem à sessão que abriu o arquivo. Lotes confirmados pertencem ao setor.
  watch(() => auth.sessaoSigex, (_atual, anterior) => {
    if (anterior?.setorId) filasPorSetor.get(anterior.setorId)?.().cancelarImportacao();
  }, { flush: 'sync' });

  /** Encaminha somente uma solicitação da fila autorizada. */
  function encaminhar(id: string): boolean {
    return obterFilas('fila.operar')?.encaminhar(id) ?? false;
  }

  /** Apresenta a prévia ao perfil com permissão de importação. */
  function previsualizarImportacao(conteudo: string, arquivo: string): void {
    const filas = obterFilas('solicitacao.importar');
    if (!filas) throw new Error('Sua sessão não pode importar solicitações neste setor.');
    filas.previsualizarImportacao(conteudo, arquivo);
  }

  /** Descarta a prévia no escopo atual. */
  function cancelarImportacao(): void {
    obterFilas('solicitacao.importar')?.cancelarImportacao();
  }

  /** Confirma a prévia somente enquanto a capacidade continua autorizada. */
  function confirmarImportacao(): number {
    return obterFilas('solicitacao.importar')?.confirmarImportacao() ?? 0;
  }

  return {
    configuracaoPrioridade: () => prioridade.consultar(auth.sessaoSigex),
    resultadoPrioridade: (id: string) => pontuacoes.value.get(id),
    simularPrioridade: (entrada: unknown) =>
      prioridade.simular(auth.sessaoSigex, entrada, marcacaoOriginal.value, esperaOriginal.value),
    publicarPrioridade: (entrada: unknown) =>
      prioridade.publicar(auth.sessaoSigex, entrada, marcacaoOriginal.value, esperaOriginal.value),
    listarAtribuidas: (vinculoId: string) => redistribuicao.listarAtribuidas(
      auth.sessaoSigex, obterFilas('equipe.gerenciar')?.marcacao ?? [], demo.marcadorasDoSetor(), vinculoId,
    ),
    redistribuir: (entrada: unknown) => redistribuicao.redistribuir(
      auth.sessaoSigex, obterFilas('equipe.gerenciar')?.marcacao ?? [], demo.marcadorasDoSetor(), entrada,
    ),
    eventosRedistribuicao: () => redistribuicao.eventosDoSetor(auth.sessaoSigex),
    espera, marcacao, resumoEspera, previaImportacao, lotesImportados,
    encaminhar, previsualizarImportacao, cancelarImportacao, confirmarImportacao,
  };
});
