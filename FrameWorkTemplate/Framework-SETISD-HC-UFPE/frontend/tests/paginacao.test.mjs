import assert from 'node:assert/strict';
import test from 'node:test';
import { limitarPagina, paginasVisiveis } from '../src/data/paginacao.ts';

test('lista todas as páginas quando o total é pequeno', () => {
  assert.deepEqual(paginasVisiveis(1, 1), [1]);
  assert.deepEqual(paginasVisiveis(3, 5), [1, 2, 3, 4, 5]);
});

for (const total of [50, 100, 1000]) {
  test('limita a navegação no início, meio e fim com ' + total + ' páginas', () => {
    const meio = total / 2;
    assert.deepEqual(paginasVisiveis(1, total), [1, 2, 3, 4, 'fim', total]);
    assert.deepEqual(paginasVisiveis(meio, total), [1, 'inicio', meio - 1, meio, meio + 1, 'fim', total]);
    assert.deepEqual(paginasVisiveis(total, total), [1, 'inicio', total - 3, total - 2, total - 1, total]);
  });
}

test('limita destinos inválidos e adapta a página ao total após filtros', () => {
  assert.equal(limitarPagina(1000, 3), 3);
  assert.equal(limitarPagina(42, 0), 1);
  assert.equal(limitarPagina(0, 1000), 1);
  assert.equal(limitarPagina(6.8, 1000), 6);
  assert.equal(limitarPagina(NaN, 1000), 1);
  assert.equal(limitarPagina(Infinity, 1000), 1);
});
