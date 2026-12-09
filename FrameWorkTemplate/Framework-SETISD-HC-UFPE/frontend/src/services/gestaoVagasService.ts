import { nomesExames, type SolicitacaoFila } from '../types/solicitacao';
import type {
  AnaliseDisponibilidade,
  AnaliseSolicitacao,
  GradeCalculada,
  GradeCapacidadeExame,
  OcorrenciaIncompatibilidade,
  ParametrosGestaoVagas,
  RegraIncompatibilidade,
  ResolucaoIncompatibilidade,
  StatusGrade,
} from '../types/gestaoVagas';

export type SolicitacaoAnalisavel = Pick<
  SolicitacaoFila,
  'id' | 'paciente' | 'prontuario' | 'exame' | 'exames' | 'data' | 'situacao'
>;

export interface ContextoAnaliseIncompatibilidade {
  regras: readonly RegraIncompatibilidade[];
  grade: GradeCalculada | null;
  condicoes: readonly string[];
  outrasSolicitacoes?: readonly SolicitacaoAnalisavel[];
  resolucoes?: Readonly<Record<string, ResolucaoIncompatibilidade>>;
}

export function normalizarTexto(texto: string): string {
  return texto
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLocaleLowerCase('pt-BR')
    .trim();
}

function exameCorresponde(exameSolicitacao: string, exameRegra: string): boolean {
  if (exameRegra === '*') return true;
  const normSolicitacao = normalizarTexto(exameSolicitacao);
  const normRegra = normalizarTexto(exameRegra);
  if (!normSolicitacao || !normRegra) return false;
  if (normSolicitacao === normRegra) return true;
  return normRegra.length >= 4 && normSolicitacao.includes(normRegra);
}

/** Calcula capacidade operacional, vagas disponíveis, taxa de ocupação e status da grade. */
export function calcularGrade(grade: GradeCapacidadeExame): GradeCalculada {
  const capacidadeBase = Math.max(0, Math.floor(grade.capacidadeBase));
  const vagasExtras = Math.max(0, Math.floor(grade.vagasExtras));
  const vagasBloqueadas = Math.max(0, Math.floor(grade.vagasBloqueadas));
  const vagasOcupadas = Math.max(0, Math.floor(grade.vagasOcupadas));

  const capacidadeOperacional = Math.max(0, capacidadeBase + vagasExtras - vagasBloqueadas);
  const vagasDisponiveis = grade.bloqueada
    ? 0
    : Math.max(0, capacidadeOperacional - vagasOcupadas);

  const taxaOcupacao = capacidadeOperacional > 0
    ? Math.min(100, Math.round((vagasOcupadas / capacidadeOperacional) * 100))
    : 100;

  let status: StatusGrade;
  if (grade.bloqueada || capacidadeOperacional === 0) {
    status = 'Bloqueada';
  } else if (vagasDisponiveis === 0) {
    status = 'Esgotada';
  } else if (vagasDisponiveis <= 2) {
    status = 'Últimas vagas';
  } else {
    status = 'Disponível';
  }

  return {
    ...grade,
    capacidadeBase,
    vagasExtras,
    vagasBloqueadas,
    vagasOcupadas,
    capacidadeOperacional,
    vagasDisponiveis,
    taxaOcupacao,
    status,
  };
}

/** Encontra a grade correspondente ao exame solicitado e resume a disponibilidade. */
export function avaliarDisponibilidade(
  exame: string,
  grades: readonly GradeCapacidadeExame[],
): AnaliseDisponibilidade {
  const correspondentes = grades
    .filter(g => exameCorresponde(exame, g.exame))
    .map(calcularGrade);

  if (!correspondentes.length) {
    return {
      grade: null,
      vagasDisponiveis: 0,
      capacidadeOperacional: 0,
      taxaOcupacao: 0,
      statusVaga: 'Sem grade',
      temVaga: false,
    };
  }

  const escolhida = [...correspondentes].sort((a, b) => b.vagasDisponiveis - a.vagasDisponiveis)[0];
  return {
    grade: escolhida,
    vagasDisponiveis: escolhida.vagasDisponiveis,
    capacidadeOperacional: escolhida.capacidadeOperacional,
    taxaOcupacao: escolhida.taxaOcupacao,
    statusVaga: escolhida.status,
    temVaga: !escolhida.bloqueada && escolhida.vagasDisponiveis > 0,
  };
}

export function diferencaDiasCivis(dataA: string, dataB: string): number | null {
  const matchA = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dataA.slice(0, 10));
  const matchB = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dataB.slice(0, 10));
  if (!matchA || !matchB) return null;
  const msA = Date.UTC(Number(matchA[1]), Number(matchA[2]) - 1, Number(matchA[3]));
  const msB = Date.UTC(Number(matchB[1]), Number(matchB[2]) - 1, Number(matchB[3]));
  return Math.round(Math.abs(msA - msB) / 86_400_000);
}

function mesmoPaciente(a: SolicitacaoAnalisavel, b: SolicitacaoAnalisavel): boolean {
  if (a.prontuario && b.prontuario) {
    return normalizarTexto(a.prontuario) === normalizarTexto(b.prontuario);
  }
  const nomeA = normalizarTexto(a.paciente);
  const nomeB = normalizarTexto(b.paciente);
  if (!nomeA || !nomeB || nomeA === 'nao informado' || nomeB === 'nao informado') return false;
  return nomeA === nomeB;
}

function criarOcorrencia(
  protocoloId: string,
  regra: Pick<RegraIncompatibilidade, 'id' | 'titulo' | 'tipo' | 'severidade' | 'orientacao'>,
  motivo: string,
  resolucoes?: Readonly<Record<string, ResolucaoIncompatibilidade>>,
  extra?: { protocoloConflitante?: string; exameConflitante?: string },
): OcorrenciaIncompatibilidade {
  const chave = `${protocoloId}:${regra.id}`;
  const resolucao = resolucoes?.[chave];
  return {
    regraId: regra.id,
    titulo: regra.titulo,
    tipo: regra.tipo,
    severidade: regra.severidade,
    motivo,
    orientacao: regra.orientacao,
    protocoloConflitante: extra?.protocoloConflitante,
    exameConflitante: extra?.exameConflitante,
    resolvida: Boolean(resolucao),
    justificativaResolucao: resolucao?.justificativa,
    resolvidaPor: resolucao?.responsavel,
    resolvidaEm: resolucao?.dataHora,
  };
}

/** Detecta incompatibilidades clínicas, de recurso da grade e de conflito entre exames. */
export function detectarIncompatibilidades(
  item: SolicitacaoAnalisavel,
  contexto: ContextoAnaliseIncompatibilidade,
): OcorrenciaIncompatibilidade[] {
  const ocorrencias: OcorrenciaIncompatibilidade[] = [];
  const examesItem = nomesExames(item);
  const condicoesNorm = contexto.condicoes.map(normalizarTexto);
  const regrasAtivas = contexto.regras.filter(regra => regra.ativa);

  // 1. Regras de condição clínica e requisito de recurso da grade
  for (const regra of regrasAtivas) {
    const aplicaAoExame = examesItem.some(ex => exameCorresponde(ex, regra.exameOrigem));
    if (!aplicaAoExame) continue;

    if (regra.tipo === 'condicao_clinica' && regra.condicaoClinica) {
      const condNorm = normalizarTexto(regra.condicaoClinica);
      if (condicoesNorm.some(c => c === condNorm || c.includes(condNorm))) {
        ocorrencias.push(
          criarOcorrencia(item.id, regra, regra.descricao, contexto.resolucoes),
        );
      }
    }

    if (regra.tipo === 'recurso_grade' && regra.recursoExigido && contexto.grade) {
      const exigeCondicao = regra.condicaoClinica
        ? condicoesNorm.some(c => c === normalizarTexto(regra.condicaoClinica!))
        : false;
      if (!exigeCondicao) continue;

      const recursoAusente =
        (regra.recursoExigido === 'sedacao' && !contexto.grade.suporteSedacao) ||
        (regra.recursoExigido === 'contraste' && !contexto.grade.aceitaContraste);

      if (recursoAusente) {
        ocorrencias.push(
          criarOcorrencia(
            item.id,
            regra,
            `${regra.descricao} (Grade atual: ${contexto.grade.equipamento})`,
            contexto.resolucoes,
          ),
        );
      }
    }
  }

  // 2. Regras de conflito entre exames (no mesmo protocolo ou entre solicitações do mesmo paciente)
  const outras = (contexto.outrasSolicitacoes ?? []).filter(
    outra => outra.id !== item.id && mesmoPaciente(item, outra),
  );

  for (const regra of regrasAtivas) {
    if (regra.tipo !== 'exame_exame' || !regra.exameConflitante) continue;

    // 2a. Múltiplos exames na mesma solicitação (ex: importação AGHU)
    if (examesItem.length > 1) {
      const temOrigem = examesItem.some(ex => exameCorresponde(ex, regra.exameOrigem));
      const temConflito = examesItem.some(ex => exameCorresponde(ex, regra.exameConflitante!));
      if (temOrigem && temConflito) {
        ocorrencias.push(
          criarOcorrencia(
            item.id,
            regra,
            `Solicitação reúne ${regra.exameOrigem} e ${regra.exameConflitante} no mesmo protocolo. ${regra.descricao}`,
            contexto.resolucoes,
            { exameConflitante: regra.exameConflitante },
          ),
        );
      }
    }

    // 2b. Outras solicitações ativas do mesmo paciente dentro da janela mínima
    for (const outra of outras) {
      const examesOutra = nomesExames(outra);
      const matchDireto =
        examesItem.some(ex => exameCorresponde(ex, regra.exameOrigem)) &&
        examesOutra.some(ex => exameCorresponde(ex, regra.exameConflitante!));
      const matchInverso =
        examesItem.some(ex => exameCorresponde(ex, regra.exameConflitante!)) &&
        examesOutra.some(ex => exameCorresponde(ex, regra.exameOrigem));

      if (!matchDireto && !matchInverso) continue;

      const intervalo = diferencaDiasCivis(item.data, outra.data);
      const minimo = regra.intervaloMinimoDias ?? 0;
      if (intervalo === null || intervalo <= minimo) {
        const exameConflitante = matchDireto ? regra.exameConflitante : regra.exameOrigem;
        ocorrencias.push(
          criarOcorrencia(
            item.id,
            regra,
            `Paciente possui solicitação de ${exameConflitante} (#${outra.id}) em intervalo de ${intervalo ?? 0} dia(s) (mínimo recomendado: ${minimo} dias).`,
            contexto.resolucoes,
            { protocoloConflitante: outra.id, exameConflitante },
          ),
        );
      }
    }
  }

  // 3. Duplicidade do mesmo exame para o mesmo paciente em fila ativa
  for (const outra of outras) {
    const examesOutra = nomesExames(outra);
    const mesmoExame = examesItem.some(ex =>
      examesOutra.some(outroEx => normalizarTexto(ex) === normalizarTexto(outroEx)),
    );
    if (mesmoExame) {
      ocorrencias.push(
        criarOcorrencia(
          item.id,
          {
            id: `duplicidade-${outra.id}`,
            titulo: 'Solicitação duplicada para o mesmo paciente',
            tipo: 'exame_exame',
            severidade: 'alerta',
            orientacao: 'Conferir se a solicitação anterior já contempla o exame antes de consumir nova vaga.',
          },
          `O mesmo paciente já possui solicitação de ${item.exame} no protocolo #${outra.id} (${outra.situacao}).`,
          contexto.resolucoes,
          { protocoloConflitante: outra.id, exameConflitante: item.exame },
        ),
      );
    }
  }

  // Ordenar: bloqueantes pendentes primeiro, depois alertas pendentes, depois resolvidas
  return ocorrencias.sort((a, b) => {
    if (a.resolvida !== b.resolvida) return a.resolvida ? 1 : -1;
    if (a.severidade !== b.severidade) return a.severidade === 'bloqueante' ? -1 : 1;
    return a.titulo.localeCompare(b.titulo, 'pt-BR');
  });
}

/** Consolida disponibilidade de vagas, capacidade e incompatibilidades de uma solicitação. */
export function analisarSolicitacao(
  item: SolicitacaoAnalisavel,
  grades: readonly GradeCapacidadeExame[],
  regras: readonly RegraIncompatibilidade[],
  condicoes: readonly string[],
  outrasSolicitacoes: readonly SolicitacaoAnalisavel[] = [],
  resolucoes: Readonly<Record<string, ResolucaoIncompatibilidade>> = {},
  parametros?: Partial<ParametrosGestaoVagas>,
): AnaliseSolicitacao {
  const disponibilidade = avaliarDisponibilidade(item.exame, grades);
  const incompatibilidades = detectarIncompatibilidades(item, {
    regras,
    grade: disponibilidade.grade,
    condicoes,
    outrasSolicitacoes,
    resolucoes,
  });

  const bloqueantesPendentes = incompatibilidades.filter(
    occ => occ.severidade === 'bloqueante' && !occ.resolvida,
  ).length;
  const alertasPendentes = incompatibilidades.filter(
    occ => occ.severidade === 'alerta' && !occ.resolvida,
  ).length;
  const resolvidas = incompatibilidades.filter(occ => occ.resolvida).length;

  const bloquearSemVaga = parametros?.bloquearEncaminhamentoSemVaga ?? true;
  let motivoBloqueio: string | null = null;

  if (bloquearSemVaga && !disponibilidade.temVaga) {
    if (disponibilidade.statusVaga === 'Bloqueada') {
      motivoBloqueio = `A grade de ${item.exame} está bloqueada no momento.`;
    } else if (disponibilidade.statusVaga === 'Sem grade') {
      motivoBloqueio = `Nenhuma grade de capacidade configurada para ${item.exame}.`;
    } else {
      motivoBloqueio = `Sem vagas disponíveis na grade de ${item.exame} (${disponibilidade.grade?.vagasOcupadas ?? 0}/${disponibilidade.capacidadeOperacional} ocupadas).`;
    }
  } else if (bloqueantesPendentes > 0) {
    motivoBloqueio = `Há ${bloqueantesPendentes} incompatibilidade(s) bloqueante(s) pendente(s) de liberação.`;
  }

  return {
    disponibilidade,
    incompatibilidades,
    bloqueantesPendentes,
    alertasPendentes,
    resolvidas,
    podeEncaminhar: motivoBloqueio === null,
    motivoBloqueio,
  };
}
