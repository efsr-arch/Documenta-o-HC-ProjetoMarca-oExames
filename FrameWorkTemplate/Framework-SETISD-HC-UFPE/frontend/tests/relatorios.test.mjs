import assert from 'node:assert/strict';
import test from 'node:test';
import { registrosRelatorio } from '../src/data/relatorios.ts';
import {
  consultarRelatorio,
  filtrosIniciaisRelatorio,
  formatarEspera,
  formatarTaxa,
} from '../src/services/relatoriosService.ts';

test('o recorte inicial concilia cards, desfechos, semanas e exames', () => {
  const { totais, porSemana, porExame } = consultarRelatorio(filtrosIniciaisRelatorio);

  assert.equal(totais.solicitacoes, 140);
  assert.equal(totais.agendados, 59);
  assert.equal(totais.realizados, 50);
  assert.equal(totais.ausencias, 7);
  assert.equal(totais.desistencias, 12);
  assert.equal(totais.outrosPendentes, 71);
  assert.equal(totais.esperaMedia, 673 / 59);
  assert.equal(totais.taxaComparecimento, 50 / 57);
  assert.equal(totais.taxaAusencia, 7 / 57);
  assert.equal(porSemana.reduce((soma, semana) => soma + semana.solicitacoes, 0), totais.solicitacoes);
  for (const campo of ['solicitacoes', 'agendados', 'realizados', 'ausencias', 'diasEsperaAcumulados']) {
    assert.equal(porExame.reduce((soma, linha) => soma + linha[campo], 0), totais[campo]);
  }
  for (const registro of registrosRelatorio) {
    assert.ok(registro.realizados + registro.ausencias <= registro.agendados);
    assert.ok(registro.agendados + registro.desistencias <= registro.solicitacoes);
  }
});

test('exame e marcadora combinam em todas as datas e em um intervalo', () => {
  const filtros = { ...filtrosIniciaisRelatorio, exame: 'Tomografia', marcadora: 'Marcadora A' };
  const { totais, porExame } = consultarRelatorio(filtros);
  assert.equal(totais.solicitacoes, 39);
  assert.deepEqual(porExame.map(({ exame }) => exame), ['Tomografia']);
  assert.equal(consultarRelatorio({ ...filtros, marcadora: 'Marcadora B' }).totais.solicitacoes, 9);
  assert.equal(consultarRelatorio({ ...filtros, dataInicial: '2026-09-04', dataFinal: '2026-10-03' }).totais.solicitacoes, 24);
});

test('os limites incluem lotes da virada do ano em clínicas diferentes', () => {
  const lotes = [
    { ...registrosRelatorio[0], data: '2026-12-30' },
    { ...registrosRelatorio[0], data: '2026-12-31' },
    { ...registrosRelatorio[1], data: '2027-01-01' },
    { ...registrosRelatorio[1], data: '2027-01-02' },
  ];
  const filtros = { ...filtrosIniciaisRelatorio, dataInicial: '2026-12-31', dataFinal: '2027-01-01' };
  const resumo = consultarRelatorio(filtros, lotes);
  assert.equal(resumo.totais.solicitacoes, 25);
  assert.equal(resumo.porSemana[0].descricao, '31/12/2026 a 01/01/2027');
});

test('recortes vazios e sem agendamentos têm totais e denominadores coerentes', () => {
  const filtros = { ...filtrosIniciaisRelatorio, dataInicial: '2026-11-17' };
  const pendente = consultarRelatorio(filtros);
  assert.equal(pendente.totais.solicitacoes, 12);
  assert.equal(pendente.totais.agendados, 0);
  assert.equal(formatarEspera(pendente.totais.esperaMedia), '—');
  assert.equal(formatarTaxa(pendente.totais.taxaComparecimento), '—');
  assert.equal(formatarTaxa(pendente.totais.taxaAusencia), '—');

  const vazio = consultarRelatorio({ ...filtros, exame: 'Ultrassonografia' });
  assert.equal(vazio.totais.solicitacoes, 0);
  assert.deepEqual(vazio.porExame, []);
  assert.ok(vazio.porSemana.every(({ solicitacoes }) => solicitacoes === 0));
});
