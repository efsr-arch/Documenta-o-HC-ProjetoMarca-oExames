import { reactive } from 'vue';
import type { PreparoExame } from './catalogoPreparos';

export type DefinicaoExame = Pick<PreparoExame, 'sistema' | 'codigo' | 'nomeExame' | 'contexto'> & {
  chave: string;
  cadastro: 'manual' | 'importacao_confirmada' | 'semente';
};

/** Registros conhecidos manualmente ou em lotes confirmados nesta sessão da SPA. */
export const definicoesExames = reactive<DefinicaoExame[]>([]);

export function registrarExame(definicao: DefinicaoExame): void {
  const atual = definicoesExames.find(item => item.chave === definicao.chave);
  if (atual) {
    if (atual.nomeExame !== definicao.nomeExame) return;
    return;
  }
  definicoesExames.push(definicao);
}
