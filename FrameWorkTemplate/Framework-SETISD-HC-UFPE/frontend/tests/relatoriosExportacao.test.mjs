import assert from 'node:assert/strict';
import test from 'node:test';
import { criarCsvRelatorio } from '../src/services/relatoriosExportacao.ts';
import { consultarRelatorio, filtrosIniciaisRelatorio } from '../src/services/relatoriosService.ts';

test('o CSV demonstrativo inclui apenas o recorte aplicado e seus totais', () => {
  const filtros = { ...filtrosIniciaisRelatorio, dataInicial: '2026-10-01', dataFinal: '2026-10-28', exame: 'Tomografia' };
  const csv = criarCsvRelatorio(filtros, consultarRelatorio(filtros));

  assert.match(csv, /Relatório demonstrativo SIGEx-HC/);
  assert.ok(csv.includes('"Data inicial";"01/10/2026"'));
  assert.ok(csv.includes('"Data final";"28/10/2026"'));
  assert.doesNotMatch(csv, /Período|Clínica/);
  assert.match(csv, /"Tomografia";"25";"11";"10";"1";"12,6"/);
  assert.match(csv, /"Total";"25";"11";"10";"1";"12,6"$/);
  assert.doesNotMatch(csv, /Ultrassonografia|Ressonância magnética/);
});
