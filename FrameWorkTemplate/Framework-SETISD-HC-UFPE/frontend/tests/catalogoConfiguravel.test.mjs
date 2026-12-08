import assert from 'node:assert/strict';
import test from 'node:test';
import { criarCatalogoConfiguravel, chavePreparo } from '../src/domain/catalogoConfiguravel.ts';
import { copiarPreparo, examesParaPreparo, formatarPreparo } from '../src/services/preparoExames.ts';

const setorId = 'setor-demo-a';
const coord = { identidadeId: 'demo-coordenadora', perfil: 'coordenadora', setorId, modo: 'demonstracao', ativo: true };
const marcadora = { ...coord, perfil: 'marcadora', identidadeId: 'demo-marcadora' };
const outroSetor = { ...coord, setorId: 'setor-demo-b' };
const chave = chavePreparo('AGHU', 'DEMA1');
const outra = chavePreparo('AGHU', 'DEMB2');
const sem = chavePreparo('AGHU', 'DEMC3');
const texto = '  Texto sintético com acentuação.\n\n  <b>Literal</b>  ';
const motivo = 'Teste sintético';
const base = { chave, setorId, revisao: 1, tipo: 'instrucoes', texto, fonte: 'Cenário sintético', motivo };

function transicao(registro, versaoId, revisao, acao, alteracoes = {}) {
  registro.transicionar(coord, { chave, setorId, versaoId, revisao, acao, motivo, ...alteracoes });
}

test('busca por nome ou código e filtra situação incluindo exames sem preparo', () => {
  const registro = criarCatalogoConfiguravel();
  assert.equal(registro.buscar(coord, { busca: 'dema1' })[0].chave, chave);
  assert.equal(registro.buscar(coord, { busca: 'TOMOGRAFIA' })[0].codigo, 'demo-tomografia');
  assert.deepEqual(registro.buscar(coord, { situacao: 'sem_preparo' }).map(item => item.chave), [sem]);
  assert.deepEqual(registro.buscar(marcadora), []);
});

test('cadastra novos exames por chave exata e incorpora códigos de lotes confirmados', () => {
  const registro = criarCatalogoConfiguravel();
  const manual = registro.cadastrarExame(coord, { sistema: 'local', codigo: 'NOVO-01', contexto: 'adulto', nomeExame: 'Exame novo' });
  assert.equal(registro.buscar(coord, { busca: 'NOVO-01' })[0].cadastro, 'manual');
  assert.equal(registro.detalhar(coord, manual).exame.contexto, 'adulto');
  assert.throws(() => registro.cadastrarExame(coord, { sistema: 'local', codigo: 'NOVO-01', contexto: 'adulto', nomeExame: 'Outro nome' }), /associados/i);
  registro.registrarImportados([{ codigo: 'AGHU-900', nome: 'Exame importado' }, { codigo: 'AGHU-901', nome: null }]);
  const importado = registro.buscar(coord, { busca: 'AGHU-900' })[0];
  assert.equal(importado.cadastro, 'importacao_confirmada');
  assert.equal(importado.sistema, 'AGHU');
  assert.equal(registro.buscar(coord, { busca: 'AGHU-901' }).length, 0);
  const rascunho = registro.salvarRascunho(coord, { chave: importado.chave, setorId, revisao: 1,
    tipo: 'instrucoes', texto: 'Conteúdo sintético fornecido pela equipe.', fonte: 'Equipe autorizada', motivo });
  for (const [revisao, acao] of [[2,'solicitar_validacao'],[3,'autorizar_sinteticamente'],[4,'publicar']]) {
    registro.transicionar(coord, { chave: importado.chave, setorId, versaoId: rascunho, revisao, acao, motivo });
  }
  assert.equal(registro.lerVigente(marcadora, importado.chave).instrucoes, 'Conteúdo sintético fornecido pela equipe.');
  assert.equal(registro.lerVigente(marcadora, chavePreparo('AGHU', 'AGHU-900', 'contexto-desconhecido')), undefined);
});

test('rascunho não substitui versão vigente; validação, autorização e publicação são explícitas', async () => {
  const registro = criarCatalogoConfiguravel();
  const inicial = registro.lerVigente(marcadora, chave);
  const inalterado = registro.lerVigente(marcadora, outra);
  const id = registro.salvarRascunho(coord, base);
  assert.equal(registro.detalhar(coord, chave).versoes.at(-1).estado, 'rascunho');
  assert.deepEqual(registro.lerVigente(marcadora, chave), inicial);
  assert.throws(() => transicao(registro, id, 2, 'publicar'), /autoriz/i);
  transicao(registro, id, 2, 'solicitar_validacao');
  assert.throws(() => transicao(registro, id, 3, 'publicar'), /autoriz/i);
  transicao(registro, id, 3, 'autorizar_sinteticamente');
  assert.deepEqual(registro.lerVigente(marcadora, chave), inicial);
  transicao(registro, id, 4, 'publicar');
  const [anterior, atual] = registro.detalhar(coord, chave).versoes;
  assert.equal(anterior.estado, 'anterior');
  assert.equal(atual.estado, 'vigente');
  assert.equal(atual.numero, 2);
  assert.equal(atual.autoraId, coord.identidadeId);
  assert.equal(atual.autorizadaPor, coord.identidadeId);
  assert.equal(atual.instrucoes, texto);
  assert.deepEqual(registro.lerVigente(marcadora, outra), inalterado);
  assert.equal(registro.detalhar(marcadora, chave), null);
  const itens = examesParaPreparo({ id: 'teste', exame: 'Nome igual', exames: [
    { id: '1', codigo: 'DEMA1', nome: 'Nome igual' },
    { id: '2', codigo: 'DEMB2', nome: 'Nome igual' },
    { id: '3', codigo: 'DEMA1', nome: 'Nome igual', contextoPreparo: 'variante-nao-cadastrada' },
  ] }, (sistema, codigo, contexto) => registro.lerVigente(marcadora, chavePreparo(sistema, codigo, contexto)));
  const copias = [];
  await copiarPreparo(itens[0].preparo, { writeText: async valor => copias.push(valor) });
  assert.equal(copias[0], formatarPreparo(itens[0].preparo));
  assert.ok(copias[0].startsWith('CONTEÚDO DEMONSTRATIVO'));
  assert.ok(copias[0].endsWith(texto));
  assert.equal(itens[1].preparo.instrucoes, inalterado.instrucoes);
  assert.equal(itens[2].preparo, undefined);
  transicao(registro, id, 5, 'desativar');
  assert.equal(registro.lerVigente(marcadora, chave), undefined);
  assert.equal(registro.detalhar(coord, chave).versoes.at(-1).estado, 'desativada');
  assert.equal(registro.detalhar(coord, chave).eventos.length, 5);
  assert.throws(() => transicao(registro, id, 6, 'desativar'));
});

test('primeiro cadastro distingue declaração sintética de ausência e não herda por origem ou contexto', () => {
  const registro = criarCatalogoConfiguravel();
  assert.equal(registro.lerVigente(marcadora, sem), undefined);
  assert.equal(registro.lerVigente(marcadora, chavePreparo('local', 'DEMA1')), undefined);
  assert.throws(() => registro.salvarRascunho(coord, { ...base, chave: chavePreparo('AGHU', 'DEMC3', 'desconhecido') }));
  const id = registro.salvarRascunho(coord, { ...base, chave: sem, tipo: 'sem_preparo_explicito' });
  for (const [revisao, acao] of [[2,'solicitar_validacao'],[3,'autorizar_sinteticamente'],[4,'publicar']]) {
    transicao(registro, id, revisao, acao, { chave: sem });
  }
  const vigente = registro.lerVigente(marcadora, sem);
  assert.equal(vigente.tipo, 'sem_preparo_explicito');
  assert.match(formatarPreparo(vigente), /Declaração sintética de ausência de necessidade de preparo/);
});

test('bloqueia revisão obsoleta, operação repetida, metadados inválidos e perfis alheios', () => {
  const registro = criarCatalogoConfiguravel();
  for (const sessao of [null, marcadora, { ...coord, perfil:'administrador' }, { ...coord, modo:'institucional' }, outroSetor]) {
    assert.throws(() => registro.salvarRascunho(sessao, base));
  }
  for (const variante of [{ texto:'   ' }, { fonte:'  ' }, { motivo:' ' }, { validacao:'oficial' }]) {
    assert.throws(() => registro.salvarRascunho(coord, { ...base, ...variante }));
  }
  const id = registro.salvarRascunho(coord, base);
  assert.throws(() => registro.salvarRascunho(coord, base), /revisão/i);
  assert.throws(() => registro.salvarRascunho(coord, { ...base, revisao: 2 }), /idêntic/i);
  transicao(registro, id, 2, 'solicitar_validacao');
  assert.throws(() => transicao(registro, id, 2, 'solicitar_validacao'), /revisão/i);
  assert.throws(() => transicao(registro, id, 3, 'solicitar_validacao'));
  assert.equal(registro.lerVigente(outroSetor, chave), undefined);
  assert.equal(registro.lerVigente(outroSetor, chave, setorId), undefined);
  const copia = registro.detalhar(coord, chave);
  copia.versoes[0].instrucoes = 'Tentativa de alterar histórico';
  assert.notEqual(registro.detalhar(coord, chave).versoes[0].instrucoes, copia.versoes[0].instrucoes);
});

test('o contexto da solicitação é respeitado nos itens e referências em conflito ficam sem instrução', () => {
  const registro = criarCatalogoConfiguravel();
  const resolver = (sistema, codigo, contexto) => registro.lerVigente(marcadora, chavePreparo(sistema, codigo, contexto));
  const solicitacao = { id: 'grupo', exame: 'Exames sintéticos', contextoPreparo: 'protocolo-desconhecido',
    exames: [{ id: '1', codigo: 'DEMA1', nome: 'Exame A' }] };
  assert.equal(examesParaPreparo(solicitacao, resolver)[0].preparo, undefined);
  const conflitante = { ...solicitacao, exames: [{ ...solicitacao.exames[0], contextoPreparo: 'outro-protocolo' }] };
  assert.equal(examesParaPreparo(conflitante, () => { throw new Error('Contexto conflitante não deve ser resolvido'); })[0].preparo, undefined);
});

test('duplicata em validação é rejeitada e edição legítima marca a versão de trabalho anterior como substituída', () => {
  const registro = criarCatalogoConfiguravel();
  const id = registro.salvarRascunho(coord, base);
  transicao(registro, id, 2, 'solicitar_validacao');
  assert.throws(() => registro.salvarRascunho(coord, { ...base, revisao: 3 }), /idêntic/i);
  const revisada = registro.salvarRascunho(coord, { ...base, revisao: 3, texto: texto + '\nRevisão sintética' });
  const [, substituida, nova] = registro.detalhar(coord, chave).versoes;
  assert.equal(substituida.id, id);
  assert.equal(substituida.estado, 'substituida');
  assert.equal(substituida.instrucoes, texto);
  assert.equal(nova.id, revisada);
  assert.equal(nova.estado, 'rascunho');
  assert.throws(() => transicao(registro, id, 4, 'autorizar_sinteticamente'));
});
