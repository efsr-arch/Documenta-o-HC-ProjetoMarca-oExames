import assert from 'node:assert/strict';
import test from 'node:test';
import { criarRegistroDePedidos } from '../src/domain/solicitacaoAcesso.ts';

const setorId = 'setor-demo-a';
const outroSetor = 'setor-demo-b';
const coordenadora = { identidadeId: 'demo-coordenadora', perfil: 'coordenadora', setorId, modo: 'demonstracao', ativo: true };
const dados = {
  nome: 'Profissional Sintética',
  email: 'demo-sem-vinculo@hc.example',
  identificacaoFuncional: 'demo-sem-vinculo',
  setorId,
};

function preparar(entrada = dados) {
  const vinculos = [];
  const registro = criarRegistroDePedidos(
    ({ identificacaoFuncional }) => vinculos.some(item => item.identidadeId === identificacaoFuncional),
    [], vinculo => vinculos.push(vinculo),
  );
  const confirmacao = registro.solicitar(entrada);
  const [pedido] = registro.listarPendentes({ ...coordenadora, setorId: entrada.setorId });
  const comando = { pedidoId: pedido.id, revisao: pedido.revisao, decisao: 'aprovado' };
  return { registro, vinculos, comando, pedido, confirmacao };
}

test('consulta contém somente o setor, busca nos três campos e conta pendentes antes do filtro', () => {
  const { registro, pedido } = preparar();
  registro.solicitar({ ...dados, email: 'alheia@hc.example', identificacaoFuncional: 'alheia', setorId: outroSetor });
  for (const busca of ['profissional sintetica', 'VINCULO', '@hc.example']) {
    const lista = registro.listarPedidos(coordenadora, { busca, situacao: 'pendente' }, 1);
    assert.equal(lista.totalPendentes, 1);
    assert.deepEqual(lista.pedidos, [pedido]);
  }
  const vazia = registro.listarPedidos(coordenadora, { situacao: 'recusado' }, 1);
  assert.equal(vazia.totalPendentes, 1);
  assert.deepEqual(vazia.pedidos, []);
  assert.equal(registro.listarPedidos(null).totalPendentes, 0);
});

test('aprova exatamente um vínculo ativo de marcadora e registra decisão sem alterar a confirmação pública', () => {
  const { registro, vinculos, pedido, comando, confirmacao } = preparar();
  registro.decidirPedido(coordenadora, comando);
  const [decidido] = registro.listarPedidos(coordenadora, { situacao: 'aprovado' }).pedidos;
  assert.deepEqual(vinculos, [{ identidadeId: dados.identificacaoFuncional, perfil: 'marcadora', setorId, ativo: true }]);
  assert.equal(decidido.revisao, 2);
  assert.equal(decidido.decididoPor, coordenadora.identidadeId);
  assert.ok(Number.isFinite(Date.parse(decidido.decididoEm)));
  assert.equal(decidido.solicitadoEm, pedido.solicitadoEm);
  assert.deepEqual(registro.listarPendentes(coordenadora), []);
  assert.equal(registro.solicitar(dados), confirmacao);
  assert.throws(() => registro.decidirPedido(coordenadora, comando));
  assert.throws(() => registro.decidirPedido(coordenadora, { ...comando, revisao: 2 }), /já foi decidida/i);
  assert.equal(vinculos.length, 1);
});

test('recusa com motivo, registra responsável, data e revisão e preserva histórico sem vínculo', () => {
  const { registro, vinculos, comando } = preparar();
  const recusa = { ...comando, decisao: 'recusado' };
  assert.throws(() => registro.decidirPedido(coordenadora, { ...recusa, motivo: '  ' }));
  registro.decidirPedido(coordenadora, { ...recusa, motivo: '  Validação sintética recusada  ' });
  const [decidido] = registro.listarPedidos(coordenadora, { situacao: 'recusado' }).pedidos;
  assert.equal(decidido.motivo, 'Validação sintética recusada');
  assert.equal(decidido.revisao, 2);
  assert.equal(decidido.decididoPor, coordenadora.identidadeId);
  assert.ok(Number.isFinite(Date.parse(decidido.decididoEm)));
  assert.deepEqual(vinculos, []);
  assert.throws(() => registro.decidirPedido(coordenadora, { ...comando, revisao: 2 }));
});

test('rejeita outros perfis, modo institucional, outro setor, revisão obsoleta e papel extra', () => {
  const { registro, vinculos, comando, pedido } = preparar();
  for (const sessao of [
    null, { ...coordenadora, setorId: outroSetor }, { ...coordenadora, perfil: 'marcadora' },
    { ...coordenadora, perfil: 'administrador' }, { ...coordenadora, modo: 'institucional' },
    { ...coordenadora, ativo: false },
  ]) {
    assert.throws(() => registro.decidirPedido(sessao, comando), /acesso/i);
    assert.deepEqual(registro.listarPedidos(sessao).pedidos, []);
  }
  assert.throws(() => registro.decidirPedido(coordenadora, { ...comando, revisao: 2 }), /revisão/i);
  for (const perfil of ['coordenadora', 'administrador']) {
    assert.throws(() => registro.decidirPedido(coordenadora, { ...comando, perfil }));
  }
  assert.deepEqual(registro.listarPendentes(coordenadora), [pedido]);
  assert.deepEqual(vinculos, []);
});

test('rejeita identidade inexistente, par divergente, lotação incompatível e vínculo que surgiu depois do pedido', () => {
  for (const entrada of [
    { ...dados, identificacaoFuncional: 'nao-verificada', email: 'nao-verificada@hc.example' },
    { ...dados, email: 'outra@hc.example' },
    { ...dados, setorId: outroSetor },
  ]) {
    const { registro, comando, pedido, vinculos } = preparar(entrada);
    const sessao = { ...coordenadora, setorId: entrada.setorId };
    assert.throws(() => registro.decidirPedido(sessao, comando), /identidade/i);
    assert.deepEqual(registro.listarPendentes(sessao), [pedido]);
    assert.deepEqual(vinculos, []);
  }
  const { registro, comando, pedido, vinculos } = preparar();
  vinculos.push({ identidadeId: dados.identificacaoFuncional, perfil: 'coordenadora', setorId, ativo: false });
  assert.throws(() => registro.decidirPedido(coordenadora, comando), /vínculo/i);
  assert.deepEqual(registro.listarPendentes(coordenadora), [pedido]);
  assert.equal(vinculos.length, 1);
});

test('falha ao conceder preserva o pedido e snapshots consultados não o alteram', () => {
  const registro = criarRegistroDePedidos(() => false, [], () => { throw new Error('Falha sintética'); });
  registro.solicitar(dados);
  const [pedido] = registro.listarPedidos(coordenadora).pedidos;
  pedido.situacao = 'aprovado';
  assert.throws(() => registro.decidirPedido(coordenadora, { pedidoId: pedido.id, revisao: 1, decisao: 'aprovado' }), /Falha sintética/);
  assert.equal(registro.listarPendentes(coordenadora)[0].revisao, 1);
  assert.equal(registro.listarPendentes(coordenadora)[0].situacao, 'pendente');
});

test('trilha setorial distingue origem pública e decisão, com snapshots e vínculo concedido', () => {
  const { registro, comando, pedido } = preparar();
  registro.decidirPedido(coordenadora, { ...comando, motivo: 'Conferência sintética' });
  const [origem, decisao] = registro.listarEventos(coordenadora, pedido.id);
  assert.equal(origem.origem, 'publica');
  assert.equal(origem.atorId, null);
  assert.equal(origem.acao, 'solicitado');
  assert.equal(origem.anterior, null);
  assert.deepEqual(origem.novo, pedido);
  assert.equal(decisao.origem, 'coordenacao');
  assert.equal(decisao.atorId, coordenadora.identidadeId);
  assert.equal(decisao.pedidoId, pedido.id);
  assert.equal(decisao.setorId, setorId);
  assert.equal(decisao.acao, 'aprovado');
  assert.equal(decisao.motivo, 'Conferência sintética');
  assert.equal(decisao.horario, decisao.novo.decididoEm);
  assert.notEqual(decisao.id, origem.id);
  assert.deepEqual(decisao.anterior, pedido);
  assert.equal(decisao.novo.situacao, 'aprovado');
  assert.equal(decisao.vinculoNovo.perfil, 'marcadora');
  decisao.novo.nome = 'Alteração externa';
  assert.equal(registro.listarEventos(coordenadora, pedido.id)[1].novo.nome, dados.nome);
  assert.deepEqual(registro.listarEventos({ ...coordenadora, setorId: outroSetor }, pedido.id), []);
});

test('falha ao preparar auditoria preserva solicitação e impede concessão parcial', () => {
  const { registro, comando, vinculos, pedido } = preparar();
  const original = crypto.randomUUID;
  crypto.randomUUID = () => { throw new Error('Falha sintética na auditoria'); };
  try {
    assert.throws(() => registro.decidirPedido(coordenadora, comando), /Falha sintética na auditoria/);
  } finally {
    crypto.randomUUID = original;
  }
  assert.deepEqual(registro.listarPendentes(coordenadora), [pedido]);
  assert.deepEqual(vinculos, []);
  assert.equal(registro.listarEventos(coordenadora, pedido.id).length, 1);
});

test('paginação consulta dez pedidos por vez e mantém o total do setor', () => {
  const { registro } = preparar();
  for (let i = 0; i < 10; i++) {
    registro.solicitar({ ...dados, email: `pessoa${i}@hc.example`, identificacaoFuncional: `pessoa${i}` });
  }
  const primeira = registro.listarPedidos(coordenadora, {}, 1);
  const ultima = registro.listarPedidos(coordenadora, {}, 2);
  assert.equal(primeira.totalPaginas, 2);
  assert.equal(primeira.pedidos.length, 10);
  assert.equal(ultima.pedidos.length, 1);
  assert.equal(ultima.totalPendentes, 11);
  assert.ok(primeira.pedidos.every(pedido => pedido.id !== ultima.pedidos[0].id));
});
