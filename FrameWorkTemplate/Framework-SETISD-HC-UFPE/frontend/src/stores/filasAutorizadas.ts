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
import {
  criarStoreGestaoVagas,
  useGestaoVagasStore,
} from './gestaoVagas';

const gestaoPorSetor = new Map<string, typeof useGestaoVagasStore>(
  setoresDemo.map(({ id }) => [
    id,
    id === dadosIniciaisDemo.setorId
      ? useGestaoVagasStore
      : criarStoreGestaoVagas('gestaoVagas:' + id, false),
  ]),
);

const filasPorSetor = new Map<string, typeof useFilasStore>(
  setoresDemo.map(({ id }) => [
    id,
    id === dadosIniciaisDemo.setorId
      ? useFilasStore
      : criarStoreFilas(
        'filas:' + id,
        false,
        gestaoPorSetor.get(id)!,
      ),
  ]),
);

const useGestaoSemSetor =
  criarStoreGestaoVagas('gestaoVagas:sem-setor', false);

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

  const gestaoVagas = computed(() => {
    const setorId = auth.sessaoSigex?.setorId;

    if (setorId && auth.pode('fila.operar', { setorId })) {
      const obterGestao = gestaoPorSetor.get(setorId);

      if (obterGestao) return obterGestao();
    }

    return useGestaoSemSetor();
  });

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
    return encaminharComGestao(id).ok;
  }

  /** Encaminha uma solicitação autorizada com gestão de vagas. */
  function encaminharComGestao(
    id: string,
    opcoes?: {
      justificativaAlerta?: string;
      responsavel?: string;
    },
  ): { ok: boolean; erro?: string; vagasRestantes?: number } {
    const filas = obterFilas('fila.operar');

    if (!filas) {
      return {
        ok: false,
        erro: 'Sua sessão não pode encaminhar solicitações neste setor.',
      };
    }

    if (!espera.value.some(item => item.id === id)) {
      return {
        ok: false,
        erro: 'Solicitação não encontrada na fila autorizada.',
      };
    }

    return filas.encaminharComGestao(id, {
      ...opcoes,
      responsavel: auth.sessaoSigex!.identidadeId,
    });
  }

  /** Devolve uma solicitação autorizada e libera sua vaga. */
  function devolverParaEspera(
    id: string,
    motivo: string,
  ): { ok: boolean; erro?: string; vagaLiberada: boolean } {
    const filas = obterFilas('fila.operar');

    if (!filas) {
      return {
        ok: false,
        erro: 'Sua sessão não pode devolver solicitações neste setor.',
        vagaLiberada: false,
      };
    }

    if (!marcacao.value.some(item => item.id === id)) {
      return {
        ok: false,
        erro: 'Solicitação não encontrada na fila autorizada.',
        vagaLiberada: false,
      };
    }

    return filas.devolverParaEspera(
      id,
      motivo,
      auth.sessaoSigex!.identidadeId,
    );
  }

  function atualizarLimiteOcupacao(
    limite: number,
  ): { ok: boolean; erro?: string } {
    const sessao = auth.sessaoSigex;

    if (
      !sessao?.setorId ||
      !auth.pode('coordenacao.acessar', {
        setorId: sessao.setorId,
      })
    ) {
      return {
        ok: false,
        erro: 'Sua sessão não pode alterar parâmetros deste setor.',
      };
    }

    const obterGestao = gestaoPorSetor.get(sessao.setorId);

    if (!obterGestao) {
      return {
        ok: false,
        erro: 'Gestão de vagas do setor não encontrada.',
      };
    }

    return obterGestao().atualizarLimiteOcupacao(
      limite,
      sessao.identidadeId,
    );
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
    espera,
    marcacao,
    resumoEspera,
    previaImportacao,
    lotesImportados,
    encaminhar,
    encaminharComGestao,
    devolverParaEspera,
    atualizarLimiteOcupacao,
    previsualizarImportacao,
    cancelarImportacao,
    confirmarImportacao,
    gestaoVagas
  };
});
