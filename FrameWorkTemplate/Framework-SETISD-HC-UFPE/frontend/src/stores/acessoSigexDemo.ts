import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { identidadesDemo, setoresDemo, vinculosIniciaisDemo, type VinculoDemo } from '../data/acessoSigexDemo';
import { nomesDosPerfis, pode, type SessaoSigex } from '../domain/acessoSigex';

export const modoDemoHabilitado = import.meta.env.VITE_SIGEX_DEMO === '1';

interface RegistroProvisionamento {
  responsavelId: string;
  registradoEm: string;
  anterior: null;
  novo: VinculoDemo;
}

export const useAcessoSigexDemo = defineStore('acessoSigexDemo', () => {
  const vinculos = ref(vinculosIniciaisDemo.map(vinculo => ({ ...vinculo })));
  const identidadeId = ref<string | null>(null);
  const provisionamentos = ref<RegistroProvisionamento[]>([]);
  const identidade = computed(() => identidadesDemo.find(item => item.id === identidadeId.value));
  const sessao = computed<SessaoSigex | null>(() => {
    if (!modoDemoHabilitado || !identidade.value) return null;
    const vinculo = vinculos.value.find(item => item.identidadeId === identidadeId.value);
    return vinculo ? { ...vinculo, modo: 'demonstracao' } : null;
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
    vinculos.value.push(novo);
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
    possuiVinculo: (id: string) => vinculos.value.some(vinculo => vinculo.identidadeId === id),
  };
});
