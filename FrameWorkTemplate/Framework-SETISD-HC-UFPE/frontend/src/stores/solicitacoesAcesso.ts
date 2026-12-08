import { defineStore } from 'pinia';
import { useAcessoSigexDemo } from './acessoSigexDemo';

export const useSolicitacoesAcesso = defineStore('solicitacoesAcesso', () => {
  const demo = useAcessoSigexDemo();

  return {
    solicitar: demo.solicitarAcesso,
    listarPendentes: demo.listarPendentes,
    listarPedidos: demo.listarPedidos,
    listarEventos: demo.listarEventos,
    decidirPedido: demo.decidirPedido,
  };
});
