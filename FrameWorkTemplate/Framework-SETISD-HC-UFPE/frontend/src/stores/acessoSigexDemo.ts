import { defineStore } from 'pinia';
import { computed, reactive, ref } from 'vue';
import { identidadesDemo, setoresDemo, vinculosIniciaisDemo, type VinculoDemo } from '../data/acessoSigexDemo';
import { nomesDosPerfis, pode, type SessaoSigex } from '../domain/acessoSigex';
import { criarRegistroEquipe, criarVinculoEquipe, type FiltrosEquipe } from '../domain/equipeDemo';
import { criarRegistroDePedidos, dominioDemo, type FiltrosAcesso, type PedidoDeAcesso } from '../domain/solicitacaoAcesso';

export const modoDemoHabilitado = import.meta.env.VITE_SIGEX_DEMO === '1';

interface RegistroProvisionamento {
  responsavelId: string;
  registradoEm: string;
  anterior: null;
  novo: VinculoDemo;
}

export const useAcessoSigexDemo = defineStore('acessoSigexDemo', () => {
  const vinculos = ref(vinculosIniciaisDemo.map(vinculo => criarVinculoEquipe(vinculo)));
  const equipe = criarRegistroEquipe(vinculos.value);
  const possuiVinculo = (id: string) => vinculos.value.some(vinculo => vinculo.identidadeId === id);
  const pedidos = criarRegistroDePedidos(
    ({ identificacaoFuncional, email }) =>
      possuiVinculo(identificacaoFuncional) || possuiVinculo(email.slice(0, -(dominioDemo.length + 1))),
    reactive<PedidoDeAcesso[]>([]),
    (vinculo, ingressoEm) => { vinculos.value.push(criarVinculoEquipe(vinculo, ingressoEm)); },
  );
  const identidadeId = ref<string | null>(null);
  const provisionamentos = ref<RegistroProvisionamento[]>([]);
  const identidade = computed(() => identidadesDemo.find(item => item.id === identidadeId.value));
  const vinculoAtual = computed(() => vinculos.value.find(item => item.identidadeId === identidadeId.value));
  const sessao = computed<SessaoSigex | null>(() => {
    if (!modoDemoHabilitado || !identidade.value) return null;
    const vinculo = vinculoAtual.value;
    return vinculo?.ativo ? Object.freeze({
      identidadeId: vinculo.identidadeId, perfil: vinculo.perfil, setorId: vinculo.setorId,
      ativo: vinculo.ativo, modo: 'demonstracao',
    }) : null;
  });

  const equipeTecnica = computed(() => pode(sessao.value, 'tecnica.acessar')
    ? vinculos.value.map(vinculo => ({
        ...vinculo,
        nome: identidadesDemo.find(item => item.id === vinculo.identidadeId)?.nome,
        perfilNome: nomesDosPerfis[vinculo.perfil],
        setorNome: setoresDemo.find(setor => setor.id === vinculo.setorId)?.nome ?? 'SETISD',
        provisionamento: provisionamentos.value.find(registro => registro.novo.identidadeId === vinculo.identidadeId),
      }))
    : []);

  const identidadesDisponiveis = computed(() => pode(sessao.value, 'coordenadora.provisionar')
    ? identidadesDemo.filter(item => !vinculos.value.some(vinculo => vinculo.identidadeId === item.id))
    : []);

  /** Encerra a sessão local, mantendo apenas o diretório sintético em memória. */
  function sair(): void {
    identidadeId.value = null;
  }

  /** Concede apenas o vínculo de coordenadora, a partir do diretório sintético. */
  function provisionarCoordenadora(id: string, setorId: string): void {
    const responsavel = sessao.value;
    if (!responsavel || !pode(responsavel, 'coordenadora.provisionar')) {
      throw new Error('Apenas o SETISD pode provisionar coordenadoras.');
    }
    if (!identidadesDisponiveis.value.some(item => item.id === id)
        || !setoresDemo.some(setor => setor.id === setorId)) {
      throw new Error('Selecione uma identidade disponível e um setor autorizado.');
    }
    const novo: VinculoDemo = { identidadeId: id, setorId, perfil: 'coordenadora', ativo: true };
    vinculos.value.push(criarVinculoEquipe(novo));
    provisionamentos.value.push({
      responsavelId: responsavel.identidadeId, registradoEm: new Date().toISOString(),
      anterior: null, novo: { ...novo },
    });
  }

  return {
    identidade, sessao, equipeTecnica, identidadesDisponiveis,
    sair, provisionarCoordenadora,
    async autenticar(usuario: string, senha: string, sinal?: AbortSignal): Promise<void> {
      if (!modoDemoHabilitado) throw new Error('Não foi possível autenticar com os dados informados.');
      const { autenticarDemo } = await import('../domain/autenticacaoDemo');
      if (sinal?.aborted) throw new Error('Não foi possível autenticar com os dados informados.');
      const autenticada = autenticarDemo(usuario, senha, modoDemoHabilitado);
      const vinculo = autenticada && vinculos.value.find(item => item.identidadeId === autenticada.identidadeId);
      if (!autenticada || !vinculo?.ativo) {
        throw new Error('Não foi possível autenticar com os dados informados.');
      }
      identidadeId.value = autenticada.identidadeId;
    },
    modoDemoHabilitado,
    solicitarAcesso(entrada: unknown): string {
      if (!modoDemoHabilitado || sessao.value) {
        throw new Error('A solicitação demonstrativa está indisponível para esta sessão.');
      }
      return pedidos.solicitar(entrada);
    },
    listarEquipe: (filtros?: FiltrosEquipe, pagina?: number) => equipe.listar(sessao.value, filtros, pagina),
    marcadorasDoSetor: () => equipe.marcadorasDoSetor(sessao.value),
    eventosEquipe: (vinculoId: string) => equipe.eventos(sessao.value, vinculoId),
    alterarVinculo(entrada: unknown): void {
      equipe.alterar(sessao.value, entrada);
      if (identidadeId.value && !sessao.value) sair();
    },
    listarPendentes: () => pedidos.listarPendentes(sessao.value),
    listarPedidos: (filtros?: FiltrosAcesso, pagina?: number) => pedidos.listarPedidos(sessao.value, filtros, pagina),
    listarEventos: (pedidoId: string) => pedidos.listarEventos(sessao.value, pedidoId),
    decidirPedido: (entrada: unknown) => pedidos.decidirPedido(sessao.value, entrada),
  };
});
