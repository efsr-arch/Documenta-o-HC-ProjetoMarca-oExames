import { defineStore } from 'pinia';
import { reactive } from 'vue';
import { chavePreparo, criarCatalogoConfiguravel, type RegistroPreparo, type SituacaoCatalogo } from '../domain/catalogoConfiguravel';
import type { ResolverPreparo } from '../services/preparoExames';
import { useAuthStore } from './auth';

export const useCatalogoConfiguravel = defineStore('catalogoConfiguravel', () => {
  const auth = useAuthStore();
  const registro = criarCatalogoConfiguravel(reactive(new Map<string, RegistroPreparo>()));

  const resolver: ResolverPreparo = (sistema, codigo, contexto) =>
    registro.lerVigente(auth.sessaoSigex, chavePreparo(sistema, codigo, contexto));

  return {
    resolver,
    cadastrarExame: (entrada: unknown) => registro.cadastrarExame(auth.sessaoSigex, entrada),
    buscar: (filtros?: { busca?: string; situacao?: SituacaoCatalogo }) => registro.buscar(auth.sessaoSigex, filtros),
    detalhar: (chave: string) => registro.detalhar(auth.sessaoSigex, chave),
    salvarRascunho: (entrada: unknown) => registro.salvarRascunho(auth.sessaoSigex, entrada),
    transicionar: (entrada: unknown) => registro.transicionar(auth.sessaoSigex, entrada),
  };
});
