import { registrosRelatorio, type RegistroRelatorio } from '../data/relatorios';

import { dataNoIntervalo, formatarDataCivil, type IntervaloDatas } from '../data/intervaloDatas';

export interface FiltrosRelatorio extends IntervaloDatas {
  exame: string;
  marcadora: string;
}

interface TotaisRelatorio {
  solicitacoes: number;
  agendados: number;
  realizados: number;
  ausencias: number;
  desistencias: number;
  diasEsperaAcumulados: number;
}

export const filtrosIniciaisRelatorio: Readonly<FiltrosRelatorio> = {
  dataInicial: '',
  dataFinal: '',
  exame: '',
  marcadora: '',
};

const formatadorDecimal = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
const formatadorPercentual = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 1 });

/** Formata o tempo médio, mantendo a distinção entre zero e ausência de agendamentos. */
export function formatarEspera(dias: number | null): string {
  return dias === null ? '—' : formatadorDecimal.format(dias);
}

/** Formata taxas sobre exames com comparecimento informado. */
export function formatarTaxa(taxa: number | null): string {
  return taxa === null ? '—' : formatadorPercentual.format(taxa);
}

/** Retorna as opções da base completa, inclusive as que podem resultar em recortes vazios. */
export function obterOpcoesRelatorio(registros: readonly RegistroRelatorio[] = registrosRelatorio) {
  return {
    exames: listarOpcoes(registros, 'exame'),
    marcadoras: listarOpcoes(registros, 'marcadora'),
  };
}

/** Lista valores únicos em ordem alfabética. */
function listarOpcoes(registros: readonly RegistroRelatorio[], campo: 'exame' | 'marcadora'): string[] {
  return [...new Set(registros.map((registro) => registro[campo]))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
}

/** Soma os lotes e calcula os indicadores com seus respectivos denominadores. */
function consolidar(registros: readonly RegistroRelatorio[]) {
  const totais = registros.reduce<TotaisRelatorio>((soma, registro) => ({
    solicitacoes: soma.solicitacoes + registro.solicitacoes,
    agendados: soma.agendados + registro.agendados,
    realizados: soma.realizados + registro.realizados,
    ausencias: soma.ausencias + registro.ausencias,
    desistencias: soma.desistencias + registro.desistencias,
    diasEsperaAcumulados: soma.diasEsperaAcumulados + registro.diasEsperaAcumulados,
  }), { solicitacoes: 0, agendados: 0, realizados: 0, ausencias: 0, desistencias: 0, diasEsperaAcumulados: 0 });
  const comComparecimentoInformado = totais.realizados + totais.ausencias;

  return {
    ...totais,
    outrosPendentes: totais.solicitacoes - comComparecimentoInformado - totais.desistencias,
    esperaMedia: totais.agendados ? totais.diasEsperaAcumulados / totais.agendados : null,
    taxaComparecimento: comComparecimentoInformado ? totais.realizados / comComparecimentoInformado : null,
    taxaAusencia: comComparecimentoInformado ? totais.ausencias / comComparecimentoInformado : null,
  };
}

/** Agrupa os lotes do recorte em semanas a partir do primeiro registro. */
function agruparPorSemana(registros: readonly RegistroRelatorio[]) {
  const datas = registros.map(registro => registro.data).sort();
  if (!datas.length) return [];
  const primeiro = Date.parse(datas[0]);
  const ultimo = Date.parse(datas[datas.length - 1]);
  const diaMs = 86_400_000;
  const semanaMs = 7 * diaMs;
  const semanas = Array.from({ length: Math.floor((ultimo - primeiro) / semanaMs) + 1 }, (_, indice) => {
    const inicioSemana = primeiro + indice * semanaMs;
    const inicioIso = new Date(inicioSemana).toISOString().slice(0, 10);
    const fimIso = new Date(Math.min(inicioSemana + 6 * diaMs, ultimo)).toISOString().slice(0, 10);
    const descricao = formatarDataCivil(inicioIso) + ' a ' + formatarDataCivil(fimIso);
    return { semana: indice + 1, descricao, solicitacoes: 0 };
  });
  for (const registro of registros) {
    const indice = Math.floor((Date.parse(registro.data) - primeiro) / semanaMs);
    semanas[indice].solicitacoes += registro.solicitacoes;
  }
  return semanas;
}

/** Consolida o recorte por intervalo da solicitação, exame e marcadora. */
export function consultarRelatorio(filtros: FiltrosRelatorio, registros: readonly RegistroRelatorio[] = registrosRelatorio) {
  const filtrados = registros.filter((registro) =>
    dataNoIntervalo(registro.data, filtros)
    && (!filtros.exame || registro.exame === filtros.exame)
    && (!filtros.marcadora || registro.marcadora === filtros.marcadora),
  );
  const porSemana = agruparPorSemana(filtrados);
  const porExame = listarOpcoes(filtrados, 'exame').map((exame) => ({
    exame,
    ...consolidar(filtrados.filter((registro) => registro.exame === exame)),
  })).sort((a, b) => b.solicitacoes - a.solicitacoes);

  return { totais: consolidar(filtrados), porSemana, porExame };
}

export type ResumoRelatorio = ReturnType<typeof consultarRelatorio>;
