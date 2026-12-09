import { dataNoIntervalo } from '../data/intervaloDatas';
import type { AcompanhamentoDetalhe } from '../types/acompanhamento';
import type { FiltrosRelatorio } from './relatoriosService';

/** Os carimbos SQLite da F05 são gravados em UTC, inclusive quando serializados sem offset. */
function noPeriodo(instante: string | null, filtros: FiltrosRelatorio) {
  if (!instante) return false;
  const utc = instante.includes('T') && !/(Z|[+-]\d\d:\d\d)$/.test(instante) ? instante + 'Z' : instante;
  return dataNoIntervalo(utc, filtros);
}

export function indicadoresAcompanhamento(detalhes: readonly AcompanhamentoDetalhe[] | null, filtros: FiltrosRelatorio) {
  let marcacoes = 0, previstos = 0, realizados = 0, ausencias = 0, cancelamentos = 0;
  let dias = 0, amostraEspera = 0;
  for (const detalhe of detalhes ?? []) {
    const item = detalhe.acompanhamento;
    if ((filtros.exame && item.exame_nome !== filtros.exame) ||
        (filtros.marcadora && item.responsavel !== filtros.marcadora)) continue;
    cancelamentos += detalhe.eventos.filter(e => e.status_novo === 'CANCELADO' && noPeriodo(e.criado_em, filtros)).length;
    const agendas = detalhe.agendamento_ativo ? [...detalhe.agendamentos_anteriores, detalhe.agendamento_ativo] : detalhe.agendamentos_anteriores;
    for (const ag of agendas) {
      if (noPeriodo(ag.aghu_registrado_em, filtros)) marcacoes++;
      if (ag.aghu_registrado_em && noPeriodo(ag.data_agendada, filtros) && !['CANCELADO', 'REAGENDADO'].includes(ag.desfecho ?? '')) previstos++;
      if (!noPeriodo(ag.desfecho_em, filtros)) continue;
      if (ag.desfecho === 'NAO_COMPARECEU') ausencias++;
      if (ag.desfecho === 'REALIZADO') {
        realizados++;
        const espera = (Date.parse(ag.data_agendada) - Date.parse(item.data_solicitacao?.slice(0, 10) ?? '')) / 86400000;
        if (Number.isFinite(espera) && espera >= 0) { dias += espera; amostraEspera++; }
      }
    }
  }
  const total = realizados + ausencias;
  return [
    ['Marcações registradas no AGHU', marcacoes], ['Exames previstos pela data agendada', previstos],
    ['Realizações registradas', realizados], ['Ausências registradas', ausencias], ['Cancelamentos registrados', cancelamentos],
    ['Comparecimento entre desfechos informados', total ? (100 * realizados / total).toLocaleString('pt-BR', {maximumFractionDigits: 1}) + '%' : null],
    ['Espera média até a data agendada dos realizados (dias)', amostraEspera ? (dias / amostraEspera).toLocaleString('pt-BR', {maximumFractionDigits: 1}) : null],
    ['Estoque histórico ao fim do período', null], ['Capacidade histórica', null], ['Ocupação histórica', null], ['Reaproveitamento de vagas', null],
  ].map(([nome, valor]) => ({ nome: String(nome), valor: detalhes && valor != null ? String(valor) : 'Indisponível' }));
}
