import assert from 'node:assert/strict';
import test from 'node:test';
import { access } from 'node:fs/promises';

const arquivo = new URL('../src/domain/solicitacaoAcesso.ts', import.meta.url);
const modulo = await access(arquivo).then(() => import(arquivo.href), error => {
  if (error.code === 'ENOENT') return {};
  throw error;
});
const dados = { nome: 'Pessoa Sintética', email: ' Pessoa@HC.example ', identificacaoFuncional: ' 00123 ', setorId: 'setor-demo-a' };
const autorizada = { identidadeId: 'coord', setorId: 'setor-demo-a', ativo: true, perfil: 'coordenadora', modo: 'demonstracao' };
const criar = () => {
  assert.equal(typeof modulo.criarRegistroDePedidos, 'function', 'O registro de pedidos deve existir');
  return modulo.criarRegistroDePedidos(() => false);
};

test('pedido normaliza os campos, preserva zeros e nasce pendente no próprio setor', () => {
  const registro = criar();
  registro.solicitar(dados);
  const [pedido] = registro.listarPendentes(autorizada);
  assert.equal(pedido.identificacaoFuncional, '00123');
  assert.equal(pedido.email, 'pessoa@hc.example');
  assert.equal(pedido.situacao, 'pendente');
  assert.equal(pedido.revisao, 1);
  assert.ok(pedido.id && pedido.solicitadoEm);
  assert.equal(registro.listarPendentes({...autorizada, setorId: 'setor-demo-b'}).length, 0);
  assert.equal(registro.listarPendentes({...autorizada, perfil: 'administrador'}).length, 0);
});

test('conflitos de e-mail e identificação preservam o primeiro pedido com a mesma resposta', () => {
  const registro = criar();
  const primeira = registro.solicitar(dados);
  assert.deepEqual(registro.solicitar({...dados, identificacaoFuncional: '999'}), primeira);
  assert.deepEqual(registro.solicitar({...dados, email: 'outra@hc.example', setorId: 'setor-demo-b'}), primeira);
  assert.equal(registro.listarPendentes(autorizada).length, 1);
  assert.equal(registro.listarPendentes({...autorizada, setorId: 'setor-demo-b'}).length, 0);
});

test('rejeita campo ausente, e-mail inválido ou externo, setor desconhecido e papel extra', () => {
  const registro = criar();
  for (const alteracao of [{nome:''}, {email:'erro'}, {email:'a@real.example'}, {identificacaoFuncional:''}, {setorId:'outro'}, {perfil:'administrador'}]) {
    assert.throws(() => registro.solicitar({...dados, ...alteracao}));
  }
  assert.equal(registro.listarPendentes(autorizada).length, 0);
});

test('pedido de identidade vinculada recebe confirmação neutra e não cria pendência', () => {
  assert.equal(typeof modulo.criarRegistroDePedidos, 'function');
  const registro = modulo.criarRegistroDePedidos(() => true);
  assert.deepEqual(registro.solicitar(dados), criar().solicitar(dados));
  assert.equal(registro.listarPendentes(autorizada).length, 0);
});
