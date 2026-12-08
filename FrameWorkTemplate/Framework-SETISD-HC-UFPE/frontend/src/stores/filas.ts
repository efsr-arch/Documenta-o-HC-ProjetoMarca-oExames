import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { solicitacoesEspera, resumirEspera } from '../data/filaEspera';
import { solicitacoesDemonstrativas } from '../data/filaMarcacao';
import { analisarCsvAghu, criarSolicitacaoAghu, type LoteAghu } from '../services/importacaoAghu';
import type { SolicitacaoFila } from '../types/solicitacao';
import { registrarExame } from '../data/examesConfiguraveis';
import { chavePreparo } from '../domain/catalogoConfiguravel';

interface PreviaImportacao extends LoteAghu {
  reimportado: boolean;
}

/** Cria uma coleção de filas independente para um recorte operacional. */
export function criarStoreFilas(id: string, incluirDadosIniciais: boolean) {
  return defineStore(id, () => {
    const encaminhadas = ref<SolicitacaoFila[]>([]);
    const importadas = ref<SolicitacaoFila[]>([]);
    const lotesImportados = ref<(LoteAghu & { id: number })[]>([]);
    const previaImportacao = ref<PreviaImportacao | null>(null);
    const arquivosConfirmados = new Set<string>();
    let conteudoEmAnalise = '';
    const espera = computed(() => {
      const idsEncaminhados = new Set(encaminhadas.value.map(item => item.id));
      return incluirDadosIniciais ? solicitacoesEspera.filter(item => !idsEncaminhados.has(item.id)) : [];
    });
    const resumoEspera = computed(() => resumirEspera(espera.value));
    const marcacao = computed(() => [
      ...encaminhadas.value, ...importadas.value, ...(incluirDadosIniciais ? solicitacoesDemonstrativas : []),
    ]);

    function encaminhar(id: string): boolean {
      const item = espera.value.find(solicitacao => solicitacao.id === id);
      if (!item) return false;

      encaminhadas.value.unshift({
        ...item,
        situacao: 'Pendente',
        responsavel: 'Não atribuído',
      });
      return true;
    }

    function cancelarImportacao(): void {
      previaImportacao.value = null;
      conteudoEmAnalise = '';
    }

    function previsualizarImportacao(conteudo: string, arquivo: string): void {
      cancelarImportacao();
      const lote = analisarCsvAghu(conteudo, arquivo);
      conteudoEmAnalise = conteudo.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').trimEnd();
      const reimportado = arquivosConfirmados.has(conteudoEmAnalise);
      const codigosAnteriores = new Set(lotesImportados.value.flatMap(anterior => anterior.grupos.map(grupo => grupo.codigo)));
      for (const grupo of lote.grupos) {
        if (reimportado) grupo.motivos.push('Este arquivo já foi confirmado nesta sessão.');
        else if (grupo.codigo && codigosAnteriores.has(grupo.codigo)) {
          grupo.motivos.push('Código da solicitação já encontrado em lote anterior. Confira os itens antes de vincular.');
        }
      }
      previaImportacao.value = { ...lote, reimportado };
    }

    function confirmarImportacao(): number {
      const previa = previaImportacao.value;
      if (!previa || previa.reimportado) return 0;
      const { arquivo, totalLinhas, totalSolicitacoes, totalItens, grupos } = previa;
      const id = lotesImportados.value.length + 1;
      const aptas = grupos.filter(grupo => !grupo.motivos.length).map(grupo => criarSolicitacaoAghu(grupo, id));
      for (const solicitacao of aptas) {
        for (const exame of solicitacao.exames ?? []) {
          if (exame.codigo && exame.nome) {
            registrarExame({ sistema: 'AGHU', codigo: exame.codigo, nomeExame: exame.nome,
              chave: chavePreparo('AGHU', exame.codigo), cadastro: 'importacao_confirmada' });
          }
        }
      }
      importadas.value.unshift(...aptas);
      lotesImportados.value.push({ id, arquivo, totalLinhas, totalSolicitacoes, totalItens, grupos });
      arquivosConfirmados.add(conteudoEmAnalise);
      cancelarImportacao();
      return aptas.length;
    }

    return {
      encaminhadas, espera, resumoEspera, marcacao, encaminhar, previaImportacao, lotesImportados,
      previsualizarImportacao, cancelarImportacao, confirmarImportacao,
    };
  });
}

export const useFilasStore = criarStoreFilas('filas', true);
