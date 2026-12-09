import test from 'node:test';
import assert from 'node:assert/strict';
import { resumirEntradas } from '../src/services/entradasRelatorio.ts';
const filas = [
  { id: 'A', data: '2026-12-01', responsavel: 'Ana', exames: [{ nome: 'RX' }, { nome: 'TC' }] },
  { id: 'B', data: '2026-12-02', exame: 'RX' },
];
test('dois protocolos nas filas podem conter três itens', () => {
  const resumo = resumirEntradas(filas, {});
  assert.equal(resumo.solicitacoes, 2);
  assert.equal(resumo.itens, 3);
  assert.deepEqual(resumo.porExame, [['RX', 2], ['TC', 1]]);
});
test('datas inclusivas, exame e responsável recortam a mesma série', () => {
  const resumo = resumirEntradas(filas, { exame: 'RX', marcadora: 'Ana', dataFinal: '2026-12-01' });
  assert.equal(resumo.itens, 1);
  assert.equal(resumo.serie[0].solicitacoes, 1);
  assert.equal(resumirEntradas(filas, { dataInicial: '2027-01-01' }).solicitacoes, 0);
});

import { criarCsvAgregado } from '../src/services/relatoriosExportacao.ts';
test('CSV concilia contagens filtradas e exporta somente os agregados', () => {
  const dados = resumirEntradas(filas, {exame:'RX'});
  const csv = criarCsvAgregado('RX', dados, [['Capacidade histórica', 'Indisponível']]);
  assert.match(csv, /"Solicitações";"2"/);
  assert.match(csv, /"RX";"2"/);
  assert.match(csv, /"Capacidade histórica";"Indisponível"/);
  assert.ok(!csv.includes('Ana'));
});
