import assert from 'node:assert/strict';
import { test } from 'node:test';
import { autenticarDemo } from '../src/domain/autenticacaoDemo.ts';

test('credenciais sintéticas identificam automaticamente cada perfil e setor', () => {
  assert.deepEqual(autenticarDemo('marcadora01', 'marcadora123'), { identidadeId: 'demo-marcadora' });
  assert.deepEqual(autenticarDemo('marcadora02', 'marcadora123'), { identidadeId: 'demo-marcadora-b' });
  assert.deepEqual(autenticarDemo('marcadora03', 'marcadora123'), { identidadeId: 'demo-marcadora-c' });
  assert.equal(autenticarDemo('marcadora01', 'errada'), null);
  assert.notEqual(autenticarDemo('marcadora01', 'marcadora123')?.identidadeId,
    autenticarDemo('marcadora02', 'marcadora123')?.identidadeId);
});

test('coordenadora e administrador derivam seu perfil do vínculo cadastrado', () => {
  assert.deepEqual(autenticarDemo('coordenadora', 'coord123'), { identidadeId: 'demo-coordenadora' });
  assert.deepEqual(autenticarDemo('admin', 'admin'), { identidadeId: 'demo-setisd' });
});

test('credenciais inválidas e de solicitação pendente não autenticam', () => {
  for (const credencial of [
    ['marcadora01', 'incorreta'], ['solicitante-pendente', 'senha-demo'], ['coordenadora', 'admin'],
  ]) assert.equal(autenticarDemo(...credencial), null);
  assert.deepEqual(autenticarDemo('sem-vinculo', 'senha-demo'), { identidadeId: 'demo-sem-vinculo' },
    'A credencial pode identificar a pessoa, mas o store exige vínculo ativo antes de criar sessão.');
});

test('contas sintéticas e validador não são exportados pela variante institucional', () => {
  assert.equal(autenticarDemo('admin', 'admin', false), null);
});
