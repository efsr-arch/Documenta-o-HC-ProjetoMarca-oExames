import { defineStore } from 'pinia';
import { reactive } from 'vue';
import { criarRegistroDePedidos, dominioDemo, type PedidoDeAcesso } from '../domain/solicitacaoAcesso';
import { modoDemoHabilitado, useAcessoSigexDemo } from './acessoSigexDemo';
import { useAuthStore } from './auth';

export const useSolicitacoesAcesso = defineStore('solicitacoesAcesso', () => {
  const auth = useAuthStore();
  const demo = useAcessoSigexDemo();
  const registro = criarRegistroDePedidos(({ identificacaoFuncional, email }) =>
    demo.possuiVinculo(identificacaoFuncional) || demo.possuiVinculo(email.slice(0, -(dominioDemo.length + 1))),
    reactive<PedidoDeAcesso[]>([]));

  return {
    solicitar(entrada: unknown): string {
      if (!modoDemoHabilitado || auth.isAuthenticated) {
        throw new Error('A solicitação demonstrativa está indisponível para esta sessão.');
      }
      return registro.solicitar(entrada);
    },
    listarPendentes(): readonly PedidoDeAcesso[] {
      return modoDemoHabilitado ? registro.listarPendentes(auth.sessaoSigex) : [];
    },
  };
});
