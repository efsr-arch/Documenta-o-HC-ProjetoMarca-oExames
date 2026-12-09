import { defineStore } from 'pinia';
import { ref } from 'vue';
import { useAuthStore } from './auth';
import { modoDemoHabilitado, useAcessoSigexDemo } from './acessoSigexDemo';
import { acessoService, type PedidoAcesso } from '../services/acessoService';

export const useSolicitacoesAcesso = defineStore('solicitacoesAcesso', () => {
  const demo = useAcessoSigexDemo();
  const auth = useAuthStore();
  const pedidos = ref<PedidoAcesso[]>([]);

  function usarApi() {
    return auth.sessaoSigex?.modo === 'institucional';
  }

  async function carregar(params: {situacao?: string; busca?: string} = {}) {
    if (!usarApi()) return;
    pedidos.value = await acessoService.listarPedidos(params);
  }

  async function solicitar(payload: {nome:string; email:string; identificacao_funcional:string; setor_id:string}) {
    if (modoDemoHabilitado && auth.sessaoSigex?.modo === 'demonstracao') {
      return demo.solicitarAcesso(payload);
    }
    if (modoDemoHabilitado && !auth.isAuthenticated) {
      // modo demonstração sem sessão: mantém comportamento demonstrativo local
      return demo.solicitarAcesso(payload);
    }
    await acessoService.solicitar(payload);
    return 'Recebemos sua solicitação. Se os dados estiverem corretos, a coordenação vai analisar.';
  }

  async function decidirPedido(payload: {pedidoId:string; decisao:'aprovado'|'recusado'; motivo?:string; revisao:number}) {
    if (usarApi()) {
      await acessoService.decidir(payload.pedidoId, { decisao: payload.decisao, motivo: payload.motivo, revisao: payload.revisao });
      await carregar();
      return;
    }
    return demo.decidirPedido(payload);
  }

  async function listarEventos(pedidoId: string) {
    if (usarApi()) return acessoService.listarEventos(pedidoId);
    return demo.listarEventos(pedidoId);
  }

  return {
    pedidos,
    carregar,
    solicitar,
    decidirPedido,
    listarEventos,
    // compat demo
    listarPendentes: demo.listarPendentes,
    listarPedidos: demo.listarPedidos,
  };
});
