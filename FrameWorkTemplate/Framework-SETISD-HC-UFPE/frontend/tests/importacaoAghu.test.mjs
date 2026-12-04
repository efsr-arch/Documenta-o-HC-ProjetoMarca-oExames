import assert from 'node:assert/strict';
import test from 'node:test';
import { createPinia } from 'pinia';
import { analisarCsvAghu } from '../src/services/importacaoAghu.ts';
import { useFilasStore } from '../src/stores/filas.ts';
import { filtrarSolicitacoes } from '../src/data/filaMarcacao.ts';

const cabecalho = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
const linha = (alteracoes = {}) => {
  const campos = ['00001', 'Pessoa fictícia', '00000000000', 'Recife', 'Pernambuco', '00090', '2026-10-31 23:59:59.123', 'UDI', 'A01', 'Exame A', '00008', 'Profissional fictício'];
  for (const [indice, valor] of Object.entries(alteracoes)) campos[indice] = valor;
  return campos.join(',');
};
const csv = (...linhas) => [cabecalho, ...linhas].join('\r\n');
const filtros = { busca: '', exame: '', clinica: '', situacao: '' };

test('aceita cabeçalho original, BOM, aspas e quebra de linha em campo', () => {
  const lote = analisarCsvAghu('\uFEFF' + csv(linha({9: '"Exame, A\nparte dois"'}), linha({5: '00091'})), 'teste.csv');
  assert.equal(lote.grupos[0].linhas[0].exame.nome, 'Exame, A\nparte dois');
  assert.equal(lote.grupos[1].linhas[0].linha, 4);
  assert.throws(() => analisarCsvAghu(cabecalho.replace('data_solicitao', 'data_solicitacao')), /Cabeçalho/);
  assert.throws(() => analisarCsvAghu(csv(linha({9: '"sem fechamento'}))), /aspas/);
});

test('preserva identificadores e milissegundos, e separa unidade, solicitante e marcadora', () => {
  const filas = useFilasStore(createPinia());
  filas.previsualizarImportacao(csv(linha({0: '', 9: ''})), 'teste.csv');
  filas.confirmarImportacao();
  const item = filas.marcacao[0];
  assert.equal(item.codigoExterno, '00090');
  assert.ok(item.informacoesPendentes.some(texto => texto.includes('Prontuário ausente')));
  assert.equal(item.prontuario, null);
  assert.equal(item.codigoPaciente, null);
  assert.equal(item.dataOriginal, '2026-10-31 23:59:59.123');
  assert.equal(item.data, '2026-10-31');
  assert.equal(item.solicitante.codigo, '00008');
  assert.equal(item.responsavel, 'Não atribuído');
  assert.equal(item.origem, 'AGHU');
  assert.equal(item.unidadeSolicitante, 'UDI');
  assert.equal(item.clinica, '');
  assert.equal(item.exames[0].codigo, 'A01');
  assert.equal(item.exames[0].nome, null);
  for (const campo of ['telefone', 'localizacao', 'cidade', 'estado', 'sid', 'prioridade']) assert.ok(!(campo in item));
});

test('preserva cada ocorrência, sinaliza divergências, datas inválidas e linhas incompletas', () => {
  const lote = analisarCsvAghu(csv(
    linha(), linha(), linha({0: '00002', 1: 'Outro nome fictício', 6: '2026-11-01 23:59:59.123', 8: 'B02'}),
    linha({5: '00091', 6: '2026-02-30 25:00:00.000'}), linha({5: '00092', 6: '2026-10-31 25:00:00.000'}),
    linha({5: '', 8: ''}), 'campo',
  ));
  assert.equal(lote.totalLinhas, 7);
  assert.equal(lote.totalSolicitacoes, 3);
  assert.equal(lote.totalItens, 5);
  const [grupo, diaInvalido, horaInvalida, semCodigo, incompleta] = lote.grupos;
  assert.equal(grupo.linhas.length, 3);
  assert.match(grupo.motivos.join(' '), /repetido.*prontuário.*nome.*data/);
  assert.match(diaInvalido.motivos.join(' '), /Data inválida/);
  assert.match(horaInvalida.motivos.join(' '), /Data inválida/);
  assert.match(semCodigo.motivos.join(' '), /Código da solicitação ausente.*Código do exame ausente/);
  assert.match(incompleta.motivos.join(' '), /12 colunas/);
});

test('prévia e cancelamento preservam as filas, e somente confirmação insere protocolos aptos', () => {
  const filas = useFilasStore(createPinia());
  const conteudo = csv(linha(), linha({8: 'B02', 9: 'Exame B'}), linha({5: '00091'}), linha({5: '00091'}));
  filas.previsualizarImportacao(conteudo, 'teste.csv');
  assert.equal(filas.marcacao.length, 12);
  assert.equal(filas.previaImportacao.totalLinhas, 4);
  filas.cancelarImportacao();
  assert.equal(filas.previaImportacao, null);
  assert.equal(filas.confirmarImportacao(), 0);
  assert.equal(filas.marcacao.length, 12);
  filas.previsualizarImportacao(conteudo, 'teste.csv');
  assert.equal(filas.confirmarImportacao(), 1);
  assert.equal(filas.marcacao.length, 13);
  assert.equal(filas.espera.length, 8);
  assert.equal(filas.lotesImportados[0].grupos[1].linhas.length, 2);
  const [item] = filtrarSolicitacoes(filas.marcacao, { ...filtros, busca: '#00090', exame: 'Exame B', dataInicial: '2026-10-31', dataFinal: '2026-10-31' });
  assert.deepEqual(item.exames.map(exame => exame.codigo), ['A01', 'B02']);
  assert.equal(new Set(item.exames.map(exame => exame.id)).size, 2);
  assert.equal(filtrarSolicitacoes(filas.marcacao, { ...filtros, busca: '00090', dataInicial: '2026-11-01' }).length, 0);
  assert.equal(filtrarSolicitacoes(filas.marcacao, filtros).length, 13);
  const espera = filas.espera[0];
  assert.ok(filas.encaminhar(espera.id));
  assert.equal(filas.marcacao.find(s => s.id === espera.id).data, espera.data);
  assert.equal(filas.marcacao.find(s => s.id === item.id).dataOriginal, '2026-10-31 23:59:59.123');
});

test('lotes já confirmados e protocolos repetidos preservam as atribuições anteriores', () => {
  const filas = useFilasStore(createPinia());
  const conteudo = csv(linha());
  filas.previsualizarImportacao(conteudo, 'teste.csv');
  filas.confirmarImportacao();
  filas.marcacao[0].responsavel = 'Marcadora A';
  filas.marcacao[0].situacao = 'Em análise';
  filas.previsualizarImportacao(conteudo.replaceAll('\r\n', '\n'), 'copia.csv');
  assert.equal(filas.previaImportacao.reimportado, true);
  assert.equal(filas.confirmarImportacao(), 0);
  filas.previsualizarImportacao(csv(linha(), linha({5: '00092'})), 'outro.csv');
  assert.match(filas.previaImportacao.grupos[0].motivos.join(' '), /lote anterior/);
  assert.equal(filas.confirmarImportacao(), 1);
  assert.equal(filas.marcacao.length, 14);
  assert.equal(filas.marcacao.find(s => s.codigoExterno === '00092').prontuario, '00001');
  assert.equal(filas.marcacao.find(s => s.codigoExterno === '00090').responsavel, 'Marcadora A');
  assert.equal(filas.marcacao.find(s => s.codigoExterno === '00090').situacao, 'Em análise');
});

test('um lote composto apenas de ambiguidades é retido sem entrar na fila', () => {
  const filas = useFilasStore(createPinia());
  filas.previsualizarImportacao(csv(linha(), linha()), 'repetidos.csv');
  assert.equal(filas.confirmarImportacao(), 0);
  assert.equal(filas.marcacao.length, 12);
  assert.equal(filas.lotesImportados[0].grupos[0].linhas.length, 2);
  filas.previsualizarImportacao(csv(linha(), linha({8: 'B02'})), 'outro.csv');
  assert.match(filas.previaImportacao.grupos[0].motivos.join(' '), /lote anterior/);
});
