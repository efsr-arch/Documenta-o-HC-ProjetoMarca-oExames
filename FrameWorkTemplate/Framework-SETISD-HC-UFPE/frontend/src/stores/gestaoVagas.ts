import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import {
  condicoesIniciaisPorProtocolo,
  gradesCapacidadeIniciais,
  parametrosGestaoVagasPadrao,
  regrasIncompatibilidadeIniciais,
} from '../data/gestaoVagas';
import {
  analisarSolicitacao as analisarSolicitacaoService,
  avaliarDisponibilidade,
  calcularGrade,
  type SolicitacaoAnalisavel,
} from '../services/gestaoVagasService';
import type {
  AnaliseSolicitacao,
  GradeCapacidadeExame,
  ParametrosGestaoVagas,
  RegistroMovimentacaoVaga,
  RegraIncompatibilidade,
  ResolucaoIncompatibilidade,
  TurnoGrade,
} from '../types/gestaoVagas';

function agoraFormatado(): string {
  const agora = new Date();
  const dia = String(agora.getDate()).padStart(2, '0');
  const mes = String(agora.getMonth() + 1).padStart(2, '0');
  const ano = agora.getFullYear();
  const hora = String(agora.getHours()).padStart(2, '0');
  const min = String(agora.getMinutes()).padStart(2, '0');
  return `${dia}/${mes}/${ano} ${hora}:${min}`;
}

export function criarStoreGestaoVagas(
  id: string,
  incluirDadosIniciais: boolean,
) {
  return defineStore(id, () => {
    const grades = ref<GradeCapacidadeExame[]>(
      incluirDadosIniciais
        ? gradesCapacidadeIniciais.map(grade => ({ ...grade }))
        : [],
    );

    const regras = ref<RegraIncompatibilidade[]>(
      regrasIncompatibilidadeIniciais.map(regra => ({ ...regra })),
    );

    const condicoesPorProtocolo = ref<Record<string, string[]>>(
      incluirDadosIniciais
        ? Object.fromEntries(
          Object.entries(condicoesIniciaisPorProtocolo)
            .map(([k, v]) => [k, [...v]]),
        )
        : {},
    );

    const resolucoes = ref<Record<string, ResolucaoIncompatibilidade>>({});
    const alocacoesPorProtocolo = ref<Record<string, string>>({});
    const parametros = ref<ParametrosGestaoVagas>({ ...parametrosGestaoVagasPadrao });
    const movimentacoes = ref<RegistroMovimentacaoVaga[]>(
      incluirDadosIniciais ? [
        {
          id: 'mov-inicial-1',
          dataHora: '25/11/2026 09:00',
          exame: 'Ressonância',
          acao: 'Bloqueio parcial de capacidade',
          detalhe: '2 vagas bloqueadas por manutenção preventiva parcial no período da tarde.',
          responsavel: 'Coordenação',
        },
        {
          id: 'mov-inicial-2',
          dataHora: '25/11/2026 08:15',
          exame: 'Ultrassonografia',
          acao: 'Abertura de vagas extras',
          detalhe: '+2 vagas extras adicionadas para absorção da fila de espera.',
          responsavel: 'Coordenação',
        },
      ] : [],
    );

    const gradesCalculadas = computed(() => grades.value.map(calcularGrade));

    const resumoCapacidade = computed(() => {
      const lista = gradesCalculadas.value;
      const totalCapacidade = lista.reduce((soma, g) => soma + g.capacidadeOperacional, 0);
      const totalOcupadas = lista.reduce((soma, g) => soma + g.vagasOcupadas, 0);
      const totalBloqueadas = lista.reduce((soma, g) => soma + g.vagasBloqueadas, 0);
      const totalDisponiveis = lista.reduce((soma, g) => soma + g.vagasDisponiveis, 0);
      const taxaOcupacaoGlobal = totalCapacidade > 0
        ? Math.min(100, Math.round((totalOcupadas / totalCapacidade) * 100))
        : 0;
      const gradesCriticas = lista.filter(
        g => g.status === 'Esgotada' || g.status === 'Bloqueada',
      ).length;

      return {
        totalCapacidade,
        totalOcupadas,
        totalBloqueadas,
        totalDisponiveis,
        taxaOcupacaoGlobal,
        gradesCriticas,
      };
    });

    function registrarMovimentacao(
      dados: Omit<RegistroMovimentacaoVaga, 'id' | 'dataHora'>,
    ): void {
      movimentacoes.value.unshift({
        id: `mov-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        dataHora: agoraFormatado(),
        ...dados,
      });
    }

    function atualizarLimiteOcupacao(
      limite: number,
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string } {
      if (!Number.isInteger(limite) || limite < 50 || limite > 100) {
        return {
          ok: false,
          erro: 'O limite deve ser um número inteiro entre 50 e 100.',
        };
      }

      const anterior = parametros.value.alertaOcupacaoCriticaPct;

      parametros.value.alertaOcupacaoCriticaPct = limite;

      if (anterior !== limite) {
        registrarMovimentacao({
          exame: 'Todos os exames',
          acao: 'Parâmetro de ocupação atualizado',
          detalhe: `Limite de ocupação crítica: ${anterior}% → ${limite}%.`,
          responsavel,
        });
      }

      return { ok: true };
    }

    function condicoesDoProtocolo(protocoloId: string): string[] {
      return condicoesPorProtocolo.value[protocoloId] ?? [];
    }

    function analisarSolicitacao(
      item: SolicitacaoAnalisavel,
      todasSolicitacoes: readonly SolicitacaoAnalisavel[] = [],
    ): AnaliseSolicitacao {
      return analisarSolicitacaoService(
        item,
        grades.value,
        regras.value,
        condicoesDoProtocolo(item.id),
        todasSolicitacoes,
        resolucoes.value,
        parametros.value,
      );
    }

    function ajustarVagasExtras(
      gradeId: string,
      delta: number,
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string } {
      const grade = grades.value.find(g => g.id === gradeId);
      if (!grade) return { ok: false, erro: 'Grade não encontrada.' };

      const novoValor = Math.max(0, grade.vagasExtras + delta);
      const calculada = calcularGrade({ ...grade, vagasExtras: novoValor });
      if (calculada.capacidadeOperacional < grade.vagasOcupadas) {
        return {
          ok: false,
          erro: `Não é possível reduzir abaixo das ${grade.vagasOcupadas} vagas já ocupadas.`,
        };
      }

      const diferenca = novoValor - grade.vagasExtras;
      grade.vagasExtras = novoValor;
      grade.ultimaAtualizacao = agoraFormatado();

      if (diferenca !== 0) {
        registrarMovimentacao({
          exame: grade.exame,
          acao: diferenca > 0 ? 'Abertura de vaga extra' : 'Redução de vaga extra',
          detalhe: `${diferenca > 0 ? '+' : ''}${diferenca} vaga(s) extra(s). Disponíveis agora: ${calcularGrade(grade).vagasDisponiveis}.`,
          responsavel,
        });
      }
      return { ok: true };
    }

    function atualizarGrade(
      gradeId: string,
      patch: Partial<Omit<GradeCapacidadeExame, 'id'>>,
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string } {
      const grade = grades.value.find(g => g.id === gradeId);
      if (!grade) return { ok: false, erro: 'Grade não encontrada.' };

      const candidata: GradeCapacidadeExame = {
        ...grade,
        ...patch,
        capacidadeBase: Math.max(0, Math.floor(patch.capacidadeBase ?? grade.capacidadeBase)),
        vagasExtras: Math.max(0, Math.floor(patch.vagasExtras ?? grade.vagasExtras)),
        vagasBloqueadas: Math.max(0, Math.floor(patch.vagasBloqueadas ?? grade.vagasBloqueadas)),
        vagasOcupadas: Math.max(0, Math.floor(patch.vagasOcupadas ?? grade.vagasOcupadas)),
      };

      const calculada = calcularGrade(candidata);
      if (!candidata.bloqueada && calculada.capacidadeOperacional < candidata.vagasOcupadas) {
        return {
          ok: false,
          erro: `A capacidade operacional (${calculada.capacidadeOperacional}) não pode ser menor que as vagas já ocupadas (${candidata.vagasOcupadas}).`,
        };
      }

      Object.assign(grade, candidata, { ultimaAtualizacao: agoraFormatado() });
      registrarMovimentacao({
        exame: grade.exame,
        acao: 'Capacidade atualizada',
        detalhe: `Base: ${grade.capacidadeBase}, Extras: ${grade.vagasExtras}, Bloqueadas: ${grade.vagasBloqueadas}, Disponíveis: ${calcularGrade(grade).vagasDisponiveis}.`,
        responsavel,
      });
      return { ok: true };
    }

    function adicionarGrade(
      dados: {
        exame: string;
        equipamento: string;
        turno: TurnoGrade;
        capacidadeBase: number;
        vagasExtras?: number;
        vagasBloqueadas?: number;
        aceitaContraste: boolean;
        suporteSedacao: boolean;
      },
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string; id?: string } {
      const exame = dados.exame.trim();
      const equipamento = dados.equipamento.trim();
      if (!exame || !equipamento) {
        return { ok: false, erro: 'Informe o nome do exame e o equipamento/sala.' };
      }

      const id = `grade-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`;
      const nova: GradeCapacidadeExame = {
        id,
        exame,
        equipamento,
        turno: dados.turno,
        capacidadeBase: Math.max(0, Math.floor(dados.capacidadeBase)),
        vagasExtras: Math.max(0, Math.floor(dados.vagasExtras ?? 0)),
        vagasBloqueadas: Math.max(0, Math.floor(dados.vagasBloqueadas ?? 0)),
        vagasOcupadas: 0,
        bloqueada: false,
        motivoBloqueio: '',
        aceitaContraste: dados.aceitaContraste,
        suporteSedacao: dados.suporteSedacao,
        ultimaAtualizacao: agoraFormatado(),
      };
      grades.value.push(nova);
      registrarMovimentacao({
        exame: nova.exame,
        acao: 'Nova grade configurada',
        detalhe: `${nova.equipamento} (${nova.turno}) com capacidade base de ${nova.capacidadeBase} vagas.`,
        responsavel,
      });
      return { ok: true, id };
    }

    function alternarBloqueioGrade(
      gradeId: string,
      motivo = '',
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string } {
      const grade = grades.value.find(g => g.id === gradeId);
      if (!grade) return { ok: false, erro: 'Grade não encontrada.' };

      const novoEstado = !grade.bloqueada;
      if (novoEstado && !motivo.trim()) {
        return { ok: false, erro: 'Informe o motivo para bloquear a grade.' };
      }

      grade.bloqueada = novoEstado;
      grade.motivoBloqueio = novoEstado ? motivo.trim() : '';
      grade.ultimaAtualizacao = agoraFormatado();

      registrarMovimentacao({
        exame: grade.exame,
        acao: novoEstado ? 'Grade bloqueada' : 'Grade liberada',
        detalhe: novoEstado ? `Motivo: ${grade.motivoBloqueio}` : 'Agenda reaberta para recebimento de solicitações.',
        responsavel,
      });
      return { ok: true };
    }

    function consumirVagaParaProtocolo(
      protocoloId: string,
      exame: string,
      responsavel = 'Marcadora A',
    ): { ok: boolean; erro?: string; gradeId?: string; vagasRestantes?: number } {
      const disponibilidade = avaliarDisponibilidade(exame, grades.value);
      if (!disponibilidade.temVaga || !disponibilidade.grade) {
        return {
          ok: false,
          erro: `Sem vaga disponível para ${exame}. Ajuste a capacidade ou libere a grade antes de encaminhar.`,
        };
      }

      const grade = grades.value.find(g => g.id === disponibilidade.grade!.id);
      if (!grade) return { ok: false, erro: 'Grade não localizada.' };

      grade.vagasOcupadas += 1;
      grade.ultimaAtualizacao = agoraFormatado();
      alocacoesPorProtocolo.value[protocoloId] = grade.id;
      const restantes = calcularGrade(grade).vagasDisponiveis;

      registrarMovimentacao({
        protocolo: protocoloId,
        exame: grade.exame,
        acao: 'Vaga reservada no encaminhamento',
        detalhe: `1 vaga consumida na grade ${grade.equipamento}. Vagas restantes: ${restantes}.`,
        responsavel,
      });

      return { ok: true, gradeId: grade.id, vagasRestantes: restantes };
    }

    function liberarVagaDoProtocolo(
      protocoloId: string,
      motivo = 'Devolução para Fila de Espera',
      responsavel = 'Marcadora A',
    ): boolean {
      const gradeId = alocacoesPorProtocolo.value[protocoloId];
      if (!gradeId) return false;

      const grade = grades.value.find(g => g.id === gradeId);
      delete alocacoesPorProtocolo.value[protocoloId];
      if (!grade) return false;

      grade.vagasOcupadas = Math.max(0, grade.vagasOcupadas - 1);
      grade.ultimaAtualizacao = agoraFormatado();

      registrarMovimentacao({
        protocolo: protocoloId,
        exame: grade.exame,
        acao: 'Vaga devolvida à grade',
        detalhe: `${motivo}. Disponíveis agora: ${calcularGrade(grade).vagasDisponiveis}.`,
        responsavel,
      });

      return true;
    }

    function alternarRegra(regraId: string, responsavel = 'Coordenação'): boolean {
      const regra = regras.value.find(r => r.id === regraId);
      if (!regra) return false;
      regra.ativa = !regra.ativa;
      registrarMovimentacao({
        exame: regra.exameOrigem === '*' ? 'Todos os exames' : regra.exameOrigem,
        acao: regra.ativa ? 'Regra de incompatibilidade ativada' : 'Regra de incompatibilidade desativada',
        detalhe: regra.titulo,
        responsavel,
      });
      return true;
    }

    function salvarRegra(
      dados: Omit<RegraIncompatibilidade, 'id'> & { id?: string },
      responsavel = 'Coordenação',
    ): { ok: boolean; erro?: string; id?: string } {
      const titulo = dados.titulo.trim();
      const descricao = dados.descricao.trim();
      if (!titulo || !descricao) {
        return { ok: false, erro: 'Informe o título e a descrição da regra.' };
      }

      if (dados.id) {
        const existente = regras.value.find(r => r.id === dados.id);
        if (!existente) return { ok: false, erro: 'Regra não encontrada.' };
        Object.assign(existente, { ...dados, titulo, descricao });
        registrarMovimentacao({
          exame: existente.exameOrigem === '*' ? 'Todos os exames' : existente.exameOrigem,
          acao: 'Regra de incompatibilidade editada',
          detalhe: `${existente.titulo} (${existente.severidade})`,
          responsavel,
        });
        return { ok: true, id: existente.id };
      }

      const id = `reg-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`;
      regras.value.unshift({
        ...dados,
        id,
        titulo,
        descricao,
      });
      registrarMovimentacao({
        exame: dados.exameOrigem === '*' ? 'Todos os exames' : dados.exameOrigem,
        acao: 'Nova regra de incompatibilidade',
        detalhe: `${titulo} (${dados.severidade})`,
        responsavel,
      });
      return { ok: true, id };
    }

    function adicionarCondicaoProtocolo(
      protocoloId: string,
      condicao: string,
      responsavel = 'Marcadora A',
    ): void {
      const limpa = condicao.trim();
      if (!limpa) return;
      const atuais = condicoesPorProtocolo.value[protocoloId] ?? [];
      if (atuais.includes(limpa)) return;
      condicoesPorProtocolo.value[protocoloId] = [...atuais, limpa];
      registrarMovimentacao({
        protocolo: protocoloId,
        exame: 'Triagem clínica',
        acao: 'Condição clínica sinalizada',
        detalhe: limpa,
        responsavel,
      });
    }

    function removerCondicaoProtocolo(
      protocoloId: string,
      condicao: string,
      responsavel = 'Marcadora A',
    ): void {
      const atuais = condicoesPorProtocolo.value[protocoloId] ?? [];
      if (!atuais.includes(condicao)) return;
      condicoesPorProtocolo.value[protocoloId] = atuais.filter(c => c !== condicao);
      registrarMovimentacao({
        protocolo: protocoloId,
        exame: 'Triagem clínica',
        acao: 'Condição clínica removida',
        detalhe: condicao,
        responsavel,
      });
    }

    function resolverIncompatibilidade(
      protocoloId: string,
      regraId: string,
      justificativa: string,
      responsavel = 'Marcadora A',
    ): { ok: boolean; erro?: string } {
      const texto = justificativa.trim();
      if (!texto) {
        return { ok: false, erro: 'Informe uma justificativa ou parecer técnico para liberar a incompatibilidade.' };
      }
      const chave = `${protocoloId}:${regraId}`;
      resolucoes.value[chave] = {
        justificativa: texto,
        responsavel,
        dataHora: agoraFormatado(),
      };
      registrarMovimentacao({
        protocolo: protocoloId,
        exame: 'Análise de incompatibilidade',
        acao: 'Incompatibilidade liberada com parecer',
        detalhe: `${regraId} · Justificativa: ${texto}`,
        responsavel,
      });
      return { ok: true };
    }

    function reabrirIncompatibilidade(
      protocoloId: string,
      regraId: string,
      responsavel = 'Marcadora A',
    ): void {
      const chave = `${protocoloId}:${regraId}`;
      if (!resolucoes.value[chave]) return;
      delete resolucoes.value[chave];
      registrarMovimentacao({
        protocolo: protocoloId,
        exame: 'Análise de incompatibilidade',
        acao: 'Parecer de incompatibilidade reaberto',
        detalhe: `Regra ${regraId} voltou para verificação pendente.`,
        responsavel,
      });
    }

    return {
      grades,
      gradesCalculadas,
      resumoCapacidade,
      regras,
      condicoesPorProtocolo,
      resolucoes,
      alocacoesPorProtocolo,
      parametros,
      movimentacoes,
      atualizarLimiteOcupacao,
      condicoesDoProtocolo,
      analisarSolicitacao,
      ajustarVagasExtras,
      atualizarGrade,
      adicionarGrade,
      alternarBloqueioGrade,
      consumirVagaParaProtocolo,
      liberarVagaDoProtocolo,
      alternarRegra,
      salvarRegra,
      adicionarCondicaoProtocolo,
      removerCondicaoProtocolo,
      resolverIncompatibilidade,
      reabrirIncompatibilidade,
    };
  });
}

export const useGestaoVagasStore =
  criarStoreGestaoVagas('gestaoVagas', true);
