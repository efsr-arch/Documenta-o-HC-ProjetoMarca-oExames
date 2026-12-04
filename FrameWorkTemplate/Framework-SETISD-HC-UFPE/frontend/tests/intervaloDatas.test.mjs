import assert from 'node:assert/strict';
import test from 'node:test';
import { filtrarSolicitacoes, solicitacoesDemonstrativas } from '../src/data/filaMarcacao.ts';
import { filtrarHistorico, eventosHistoricoDemonstrativos } from '../src/data/historico.ts';
import { consultarRelatorio, filtrosIniciaisRelatorio } from '../src/services/relatoriosService.ts';

const filtros = { busca: '', exame: '', clinica: '', situacao: '' };
const itens = Object.freeze(solicitacoesDemonstrativas.map(item => Object.freeze({ ...item })));
for (const [cenario, dataInicial, dataFinal, ids] of [
  ['inclui as duas extremidades', '2026-10-23', '2026-10-24', ['000136', '000137', '000138', '000139']],
  ['apenas início', '2026-10-27', '', ['000144', '000145']],
  ['apenas fim', '', '2026-10-22', ['000134', '000135']],
  ['mesmo dia', '2026-10-23', '2026-10-23', ['000136', '000137']],
  ['invertido', '2026-10-24', '2026-10-23', []],
  ['dia inexistente', '', '2026-02-31', []],
  ['nenhum resultado', '2027-01-01', '', []],
  ['limpeza restaura a ordem e os registros', '', '', itens.map(item => item.id)],
]) {
  test(cenario, () => {
    assert.deepEqual(filtrarSolicitacoes(itens, { ...filtros, dataInicial, dataFinal }).map(item => item.id), ids);
  });
}

test('intervalo combinado com busca, exame, clínica e situação', () => {
  const criterio = { busca: 'paciente', exame: 'Tomografia', clinica: 'Oncologia', situacao: 'Em análise', dataFinal: '2026-10-26' };
  assert.deepEqual(filtrarSolicitacoes(itens, criterio).map(item => item.id), ['000134']);
});

test('histórico filtra pelo dia do evento e pelo responsável', () => {
  const criterio = { busca: '000134', periodo: 'out2026', tipoAcao: '', responsavel: 'Marcadora A', dataFinal: '2026-10-26' };
  assert.deepEqual(filtrarHistorico(eventosHistoricoDemonstrativos, criterio), []);
});

test('o mesmo lote alimenta totais, gráfico e tabela do relatório', () => {
  const resumo = consultarRelatorio({ ...filtrosIniciaisRelatorio, dataInicial: '2026-10-03', dataFinal: '2026-10-03' });
  assert.equal(resumo.totais.solicitacoes, 10);
  assert.deepEqual(resumo.porSemana.map(s => s.solicitacoes), [10]);
  assert.deepEqual(resumo.porExame.map(e => e.exame), ['Tomografia']);
});

test('instantes com fuso usam o dia de Recife e horários locais preservam o dia civil', async () => {
  const { dataNoIntervalo } = await import('../src/data/intervaloDatas.ts');
  const dia = { dataInicial: '2026-10-27', dataFinal: '2026-10-27' };
  assert.equal(dataNoIntervalo('2026-10-28T02:59:59Z', dia), true);
  assert.equal(dataNoIntervalo('2026-10-28T03:00:00Z', dia), false);
  assert.equal(dataNoIntervalo('2026-10-27T00:00:00', dia), true);
  assert.equal(dataNoIntervalo('2026-10-27T23:59:59-03:00', dia), true);
});

test('relatório atravessa a virada do mês sem duplicar semanas', () => {
  const filtros = { ...filtrosIniciaisRelatorio, dataInicial: '2026-10-31', dataFinal: '2026-11-07' };
  const resumo = consultarRelatorio(filtros);
  assert.equal(resumo.totais.solicitacoes, 14);
  assert.deepEqual(resumo.porSemana.map(s => s.solicitacoes), [6, 8]);
});
