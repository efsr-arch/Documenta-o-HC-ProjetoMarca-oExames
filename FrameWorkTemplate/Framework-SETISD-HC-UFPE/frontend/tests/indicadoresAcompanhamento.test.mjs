import test from 'node:test';
import assert from 'node:assert/strict';
import { indicadoresAcompanhamento } from '../src/services/indicadoresAcompanhamento.ts';

const filtros = { dataInicial: '2026-12-31', dataFinal: '2027-01-01', exame: 'RX', marcadora: 'Ana' };
const detalhe = {
  acompanhamento: { exame_nome: 'RX', responsavel: 'Ana', data_solicitacao: '2026-12-25' },
  eventos: [], agendamento_ativo: null,
  agendamentos_anteriores: [{ data_agendada: '2027-01-01', aghu_registrado_em: '2026-12-30T15:00:00Z',
    desfecho_em: '2027-01-02T01:00:00', desfecho: 'REALIZADO' }],
};
const valores = (dados, f = filtros) => Object.fromEntries(indicadoresAcompanhamento(dados, f).map(r => [r.nome, r.valor]));
test('virada de ano distingue registro AGHU, data prevista e desfecho no horário do Recife', () => {
  const dados = valores([detalhe]);
  assert.equal(dados['Marcações registradas no AGHU'], '0');
  assert.equal(dados['Exames previstos pela data agendada'], '1');
  assert.equal(dados['Realizações registradas'], '1');
  assert.equal(dados['Comparecimento entre desfechos informados'], '100%');
  assert.equal(dados['Espera média até a data agendada dos realizados (dias)'], '7');
});
test('fonte ausente, denominador vazio e filtro sem eventos têm resultados distintos', () => {
  assert.equal(valores(null)['Ausências registradas'], 'Indisponível');
  assert.equal(valores([])['Comparecimento entre desfechos informados'], 'Indisponível');
  assert.equal(valores([detalhe], {...filtros, marcadora:'Bia'})['Realizações registradas'], '0');
});
