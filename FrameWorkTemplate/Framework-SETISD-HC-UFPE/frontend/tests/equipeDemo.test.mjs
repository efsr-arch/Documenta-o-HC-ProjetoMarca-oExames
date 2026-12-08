import assert from 'node:assert/strict';
import test from 'node:test';
import { criarRegistroEquipe, criarVinculoEquipe } from '../src/domain/equipeDemo.ts';

const setorId = 'setor-demo-a';
const coord = { identidadeId: 'demo-coordenadora', perfil: 'coordenadora', setorId, ativo: true, modo: 'demonstracao' };
const original = { identidadeId: 'demo-marcadora', perfil: 'marcadora', setorId, ativo: true };
const motivo = 'Saída sintética do setor';
function preparar() {
  const marcadora = criarVinculoEquipe(original);
  const outra = criarVinculoEquipe({ ...original, identidadeId: 'demo-marcadora-b', setorId: 'setor-demo-b' });
  const tecnica = criarVinculoEquipe({ ...coord, perfil: 'coordenadora' });
  const vinculos = [marcadora, outra, tecnica];
  const registro = criarRegistroEquipe(vinculos);
  const comando = { vinculoId: marcadora.id, revisao: 1, acao: 'desativar', motivo };
  return { registro, marcadora, outra, tecnica, comando, vinculos };
}
test('consulta a equipe setorial por nome, usuário, identificação e e-mail e inclui vínculos aprovados', () => {
  const { registro, marcadora, vinculos } = preparar();
  for (const busca of [' MARCADORA A ', 'marcadora01', 'demo-marcadora', 'demo-marcadora@hc.example']) {
    const equipe = registro.listar(coord, { busca });
    assert.deepEqual(equipe.marcadoras.map(item => item.id), [marcadora.id]);
    assert.deepEqual([equipe.total, equipe.ativas, equipe.inativas], [1, 1, 0]);
  }
  vinculos.push(criarVinculoEquipe({ ...original, identidadeId: 'demo-sem-vinculo' }, '2026-12-07T22:00:00Z'));
  assert.equal(registro.listar(coord, { busca: 'sem-vinculo' }).marcadoras[0].ingressoEm, '2026-12-07T22:00:00Z');
  assert.deepEqual(registro.listar(coord, { situacao: 'inativa' }).marcadoras, []);
});
test('desativa e reativa a mesma identidade com nova revisão, motivo e trilha preservada', () => {
  const { registro, comando, marcadora } = preparar();
  registro.alterar(coord, comando);
  const desativada = registro.listar(coord, { situacao: 'inativa' }).marcadoras[0];
  assert.equal(desativada.revisao, 2);
  assert.equal(desativada.ativo, false);
  assert.equal(desativada.identidadeId, marcadora.identidadeId);
  assert.throws(() => registro.alterar(coord, { ...comando, revisao: 2 }), /situação/i);
  assert.throws(() => registro.alterar(coord, { ...comando, acao: 'reativar' }), /revisão/i);
  registro.alterar(coord, { ...comando, acao: 'reativar', revisao: 2, motivo: 'Nova autorização' });
  assert.equal(registro.listar(coord, { situacao: 'ativa' }).marcadoras[0].revisao, 3);
  assert.throws(() => registro.alterar(coord, { ...comando, acao: 'reativar', revisao: 3 }), /situação/i);
  const [desativacao, reativacao] = registro.eventos(coord, marcadora.id);
  assert.equal(desativacao.atorId, coord.identidadeId);
  assert.equal(desativacao.motivo, motivo);
  assert.ok(Number.isFinite(Date.parse(desativacao.horario)));
  assert.deepEqual(desativacao.anterior, marcadora);
  assert.deepEqual(reativacao.anterior, desativacao.novo);
  assert.equal(reativacao.novo.perfil, 'marcadora');
});
test('rejeita gestão externa, perfis privilegiados, vínculo inexistente e comando inválido', () => {
  const { registro, comando, marcadora, outra, tecnica } = preparar();
  for (const sessao of [null, {...coord, perfil:'marcadora'}, {...coord, perfil:'administrador'}, {...coord, modo:'institucional'}]) {
    assert.throws(() => registro.alterar(sessao, comando), /indisponível/i);
    assert.deepEqual(registro.listar(sessao).marcadoras, []);
    assert.deepEqual(registro.eventos(sessao, marcadora.id), []);
  }
  for (const vinculoId of [outra.id, tecnica.id, 'ausente']) {
    assert.throws(() => registro.alterar(coord, {...comando, vinculoId}), /indisponível/i);
  }
  assert.throws(() => registro.alterar(coord, {...comando, perfil:'administrador'}));
  assert.throws(() => registro.alterar(coord, {...comando, motivo:'   '}));
  assert.equal(registro.listar(coord).marcadoras[0].revisao, 1);
  assert.deepEqual(registro.eventos(coord, marcadora.id), []);
});
