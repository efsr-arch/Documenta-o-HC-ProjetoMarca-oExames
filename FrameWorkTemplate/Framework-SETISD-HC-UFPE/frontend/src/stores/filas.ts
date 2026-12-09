import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { solicitacoesEspera, resumirEspera } from '../data/filaEspera';
import { solicitacoesDemonstrativas } from '../data/filaMarcacao';
import { analisarCsvAghu, criarSolicitacaoAghu, type LoteAghu } from '../services/importacaoAghu';
import { useGestaoVagasStore } from './gestaoVagas';
import type { SolicitacaoEspera } from '../types/filaEspera';
import type { SolicitacaoFila } from '../types/solicitacao';
import { registrarExame } from '../data/examesConfiguraveis';
import { chavePreparo } from '../domain/catalogoConfiguravel';

interface PreviaImportacao extends LoteAghu {
  reimportado: boolean;
}

/** Cria uma coleção de filas independente para um recorte operacional. */
export function criarStoreFilas(
  id: string,
  incluirDadosIniciais: boolean,
  obterGestao: () => ReturnType<typeof useGestaoVagasStore>
    = useGestaoVagasStore,
) {
  return defineStore(id, () => {
    const encaminhadas = ref<SolicitacaoFila[]>([]);
    const importadas = ref<SolicitacaoFila[]>([]);
    const devolvidas = ref<SolicitacaoEspera[]>([]);
    const idsOcultosMarcacao = ref<string[]>([]);
    const lotesImportados = ref<(LoteAghu & { id: number })[]>([]);
    const previaImportacao = ref<PreviaImportacao | null>(null);
    const arquivosConfirmados = new Set<string>();
    let conteudoEmAnalise = '';
    const espera = computed(() => {
      const idsEncaminhados = new Set(
        encaminhadas.value.map(item => item.id)
      );
      const base = incluirDadosIniciais
        ? solicitacoesEspera.filter(
          item => !idsEncaminhados.has(item.id)
        )
        : [];
      const extras = devolvidas.value.filter(
        item => !idsEncaminhados.has(item.id)
      );
      const idsExtras = new Set(extras.map(item => item.id));
      return [
        ...extras,
        ...base.filter(item => !idsExtras.has(item.id)),
      ];
    });
    const resumoEspera = computed(() =>
      resumirEspera(espera.value)
    );
    const marcacao = computed(() => {
      const ocultos = new Set(idsOcultosMarcacao.value);
      const base = [
        ...importadas.value,
        ...(incluirDadosIniciais
          ? solicitacoesDemonstrativas
          : []),
      ];
      return [
        ...encaminhadas.value,
        ...base.filter(item => !ocultos.has(item.id)),
      ];
    });
    function moverParaMarcacao(id: string): boolean {
      const item = espera.value.find(
        solicitacao => solicitacao.id === id
      );

      if (!item) return false;

      devolvidas.value = devolvidas.value.filter(
        solicitacao => solicitacao.id !== id
      );

      encaminhadas.value.unshift({
        ...item,
        situacao: 'Pendente',
        responsavel: 'Não atribuído',
      });

      return true;
    }

    function encaminhar(id: string): boolean {
      return encaminharComGestao(id).ok;
    }

    function encaminharComGestao(
      id: string,
      opcoes?: { justificativaAlerta?: string; responsavel?: string },
    ): { ok: boolean; erro?: string; vagasRestantes?: number } {
      const item = espera.value.find(solicitacao => solicitacao.id === id);
      if (!item) {
        return { ok: false, erro: 'Solicitação não encontrada na Fila de Espera.' };
      }

      const gestao = obterGestao();
      const responsavel = opcoes?.responsavel?.trim() || 'Marcadora A';
      const todas = [...espera.value, ...marcacao.value];
      const analise = gestao.analisarSolicitacao(item, todas);

      if (!analise.podeEncaminhar) {
        return {
          ok: false,
          erro: analise.motivoBloqueio ?? 'Encaminhamento bloqueado pelas regras de vaga ou incompatibilidade.',
        };
      }

      if (analise.alertasPendentes > 0 && gestao.parametros.exigirJustificativaAlerta) {
        const justificativa = opcoes?.justificativaAlerta?.trim() ?? '';
        if (!justificativa) {
          return {
            ok: false,
            erro: 'Informe a justificativa clínica para prosseguir com os alertas de incompatibilidade.',
          };
        }
        for (const ocorrencia of analise.incompatibilidades) {
          if (ocorrencia.severidade === 'alerta' && !ocorrencia.resolvida) {
            gestao.resolverIncompatibilidade(item.id, ocorrencia.regraId, justificativa, responsavel);
          }
        }
      }

      let vagasRestantes: number | undefined;
      if (gestao.parametros.bloquearEncaminhamentoSemVaga || analise.disponibilidade.temVaga) {
        const consumo = gestao.consumirVagaParaProtocolo(item.id, item.exame, responsavel);
        if (!consumo.ok && gestao.parametros.bloquearEncaminhamentoSemVaga) {
          return { ok: false, erro: consumo.erro };
        }
        vagasRestantes = consumo.vagasRestantes;
      }

      moverParaMarcacao(id);
      return { ok: true, vagasRestantes };
    }

    function devolverParaEspera(
      id: string,
      motivo: string,
      responsavel = 'Marcadora A',
    ): { ok: boolean; erro?: string; vagaLiberada: boolean } {
      const motivoLimpo = motivo.trim();
      if (!motivoLimpo) {
        return { ok: false, erro: 'Informe o motivo da devolução para a Fila de Espera.', vagaLiberada: false };
      }

      const item = marcacao.value.find(solicitacao => solicitacao.id === id);
      if (!item) {
        return { ok: false, erro: 'Solicitação não encontrada na Fila de Marcação.', vagaLiberada: false };
      }

      const gestao = obterGestao();
      const eraEncaminhada = encaminhadas.value.some(solicitacao => solicitacao.id === id);
      if (eraEncaminhada) {
        encaminhadas.value = encaminhadas.value.filter(solicitacao => solicitacao.id !== id);
      } else {
        idsOcultosMarcacao.value.push(id);
      }

      const existeNaBaseEspera =
        incluirDadosIniciais &&
        solicitacoesEspera.some(
          solicitacao => solicitacao.id === id
        );
      if (!existeNaBaseEspera && !devolvidas.value.some(solicitacao => solicitacao.id === id)) {
        devolvidas.value.unshift({
          ...item,
          sid: item.codigoExterno ?? item.id,
          localizacao: item.unidadeSolicitante || 'Recife – PE',
          diasCorridos: 1,
          especialidade: item.clinica || item.unidadeSolicitante || 'Regulação',
          correspondeAoExame: true,
          situacao: 'Aguardando vaga',
          observacoes: `Devolvida da Fila de Marcação: ${motivoLimpo}`,
        });
      }

      const vagaLiberada = gestao.liberarVagaDoProtocolo(id, motivoLimpo, responsavel);
      if (!vagaLiberada) {
        gestao.movimentacoes.unshift({
          id: `mov-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          dataHora: new Date().toLocaleDateString('pt-BR') + ' ' + new Date().toTimeString().slice(0, 5),
          protocolo: id,
          exame: item.exame,
          acao: 'Devolvida à Fila de Espera',
          detalhe: motivoLimpo,
          responsavel,
        });
      }

      return { ok: true, vagaLiberada };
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
            registrarExame({
              sistema: 'AGHU', codigo: exame.codigo, nomeExame: exame.nome,
              chave: chavePreparo('AGHU', exame.codigo), cadastro: 'importacao_confirmada'
            });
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
      encaminhadas,
      espera,
      resumoEspera,
      marcacao,
      encaminhar,
      encaminharComGestao,
      devolverParaEspera,
      previaImportacao,
      lotesImportados,
      previsualizarImportacao,
      cancelarImportacao,
      confirmarImportacao,
    };
  });
}

export const useFilasStore = criarStoreFilas('filas', true);
