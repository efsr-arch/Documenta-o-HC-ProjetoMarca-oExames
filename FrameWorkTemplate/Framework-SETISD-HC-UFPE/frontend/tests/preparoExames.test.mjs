import assert from 'node:assert/strict';
import test from 'node:test';
import { createPinia } from 'pinia';
import { useFilasStore } from '../src/stores/filas.ts';
import { examesParaPreparo as resolverExames, formatarPreparo, copiarPreparo } from '../src/services/preparoExames.ts';

import { chavePreparo, criarCatalogoConfiguravel } from '../src/domain/catalogoConfiguravel.ts';

const catalogo = criarCatalogoConfiguravel();
const sessao = {
  identidadeId: 'demo-marcadora', perfil: 'marcadora', setorId: 'setor-demo-a', modo: 'demonstracao', ativo: true,
};
const examesParaPreparo = solicitacao => resolverExames(solicitacao,
  (sistema, codigo, contexto) => catalogo.lerVigente(sessao, chavePreparo(sistema, codigo, contexto)));

const cabecalho = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
const linha = (codigo, nome) => ['00123', 'Paciente fictício', '', '', '', 'TESTE100', '2026-10-23 09:00:00.000', 'Unidade fictícia', codigo, nome, '', ''].join(',');
const item = (codigo, id = 'item') => ({ codigo, id, linha: 2, nome: 'Descrição semelhante' });

test('associa por código exato mesmo com nomes iguais e mantém a identidade dos itens', () => {
  const itens = examesParaPreparo({ id: 'teste', exame: 'Descrição semelhante', exames: [item('DEMA1', '1'), item('DEMB2', '2'), item('DEMA1', '3')] });
  assert.deepEqual(itens.map(exame => exame.preparo?.codigo), ['DEMA1', 'DEMB2', 'DEMA1']);
  assert.equal(new Set(itens.map(exame => exame.id)).size, 3);
  assert.notEqual(itens[0].preparo.instrucoes, itens[1].preparo.instrucoes);
});

test('exame desconhecido não herda preparo por descrição nem por associação local', () => {
  const [exame] = examesParaPreparo({ id: 'teste', exame: 'Tomografia', codigoPreparoLocal: 'demo-tomografia', exames: [item('SEM-PREPARO')] });
  assert.equal(exame.preparo, undefined);
});

test('exame demonstrativo sem código institucional exige referência local explícita', () => {
  const [comCodigo] = examesParaPreparo({ id: '001', exame: 'Tomografia', codigoPreparoLocal: 'demo-tomografia' });
  const [semCodigo] = examesParaPreparo({ id: '002', exame: 'Tomografia' });
  assert.equal(comCodigo.preparo.validacao, 'demonstrativo');
  assert.equal(semCodigo.preparo, undefined);
});

test('formata o texto preservando acentuação, linhas e recomendações e identifica demonstrações', () => {
  const preparo = { fonte: 'Teste', codigo: '001', nomeExame: 'Ecocardiografia', validacao: 'demonstrativo',
    instrucoes: 'Primeira linha com acentuação.\nSegunda linha.\n\nTerceira linha.',
    recomendacoes: 'Observação 1.\nObservação 2.' };
  assert.equal(formatarPreparo(preparo), 'CONTEÚDO DEMONSTRATIVO — IMPRÓPRIO PARA ENCAMINHAMENTO REAL\n\nPreparo do exame — Ecocardiografia\n\nPrimeira linha com acentuação.\nSegunda linha.\n\nTerceira linha.\n\nRecomendações\nObservação 1.\nObservação 2.');
  assert.equal(formatarPreparo({ ...preparo, validacao: 'oficial', recomendacoes: undefined }).startsWith('Preparo do exame'), true);
});

test('copia somente o item escolhido e preserva o estado da solicitação com vários exames', async () => {
  const filas = useFilasStore(createPinia());
  filas.previsualizarImportacao([cabecalho, linha('DEMA1', 'Exame A'), linha('DEMB2', 'Exame B')].join('\n'), 'teste.csv');
  assert.equal(filas.confirmarImportacao(), 1);
  const solicitacao = filas.marcacao[0];
  const antes = JSON.stringify(solicitacao);
  const [a, b] = examesParaPreparo(solicitacao);
  const copias = [];
  const clipboard = { writeText: async texto => { copias.push(texto); } };
  await copiarPreparo(b.preparo, clipboard);
  await copiarPreparo(a.preparo, clipboard);
  assert.deepEqual(copias, [formatarPreparo(b.preparo), formatarPreparo(a.preparo)]);
  assert.notEqual(copias[0], copias[1]);
  assert.ok(!copias.join('\n').includes('Paciente fictício'));
  assert.equal(JSON.stringify(solicitacao), antes);
});

test('indisponibilidade ou falha da Clipboard API não reporta sucesso', async () => {
  const [exame] = examesParaPreparo({ id: '001', exame: 'Tomografia', codigoPreparoLocal: 'demo-tomografia' });
  await assert.rejects(copiarPreparo(exame.preparo, undefined), /indisponível/);
  await assert.rejects(copiarPreparo(exame.preparo, { writeText: async () => { throw new Error('Bloqueada'); } }), /Bloqueada/);
});
