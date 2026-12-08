import assert from 'node:assert/strict';
import test from 'node:test';
import { criarRegistroRedistribuicao } from '../src/domain/redistribuicaoDemo.ts';
import { solicitacoesDemonstrativas } from '../src/data/filaMarcacao.ts';
import { eventosHistoricoDemonstrativos } from '../src/data/historico.ts';

const setorId = 'setor-demo-a';
const sessao = { identidadeId:'demo-coordenadora', perfil:'coordenadora', setorId, ativo:true, modo:'demonstracao' };
const origem = { id:'vinculo-demo-marcadora', nome:'Marcadora A', perfil:'marcadora', setorId, ativo:false };
const destino = { ...origem, id:'vinculo-demo-sem-vinculo', nome:'Marcadora aprovada', ativo:true };
const comando = { solicitacaoId:'000134', origemVinculoId: origem.id, destinoId:destino.id, revisao:1, motivo:'Cobertura sintética' };
const base = solicitacoesDemonstrativas;
const historico = structuredClone(eventosHistoricoDemonstrativos);

test('identifica atribuição estruturada, redistribui e preserva conteúdo e autoria operacional', () => {
  const registro = criarRegistroRedistribuicao([]);
  const equipe = [origem, destino];
  const atribuicoes = registro.listarAtribuidas(sessao, base, equipe, origem.id);
  assert.deepEqual(atribuicoes.map(item => item.id), ['000134']);
  registro.redistribuir(sessao, base, equipe, comando);
  assert.deepEqual(registro.listarAtribuidas(sessao, base, equipe, origem.id), []);
  const [atual] = registro.projetar(setorId, base);
  assert.deepEqual(atual, { ...base[0], responsavel: destino.nome, atribuicao: { vinculoId: destino.id, revisao: 2 } });
  assert.deepEqual(eventosHistoricoDemonstrativos, historico);
  const [evento] = registro.eventosDoSetor(sessao);
  assert.equal(evento.atorId, sessao.identidadeId);
  assert.equal(evento.motivo, comando.motivo);
  assert.equal(evento.anterior.vinculoId, origem.id);
  assert.equal(evento.novo.vinculoId, destino.id);
  assert.ok(Number.isFinite(Date.parse(evento.horario)));
  assert.throws(() => registro.redistribuir(sessao, base, equipe, comando), /revisão/i);
});
test('rejeita destinos inativos, alheios, técnicos e casos sem atribuição verificável', () => {
  const registro = criarRegistroRedistribuicao([]);
  for (const alvo of [{ ...destino, ativo:false }, {...destino, setorId:'setor-demo-b'}, {...destino, perfil:'coordenadora'}]) {
    assert.throws(() => registro.redistribuir(sessao, base, [origem, alvo], comando), /destino/i);
  }
  assert.throws(() => registro.redistribuir(sessao, base, [{...origem, ativo:true}, destino], comando), /inativa/i);
  assert.throws(() => registro.redistribuir(sessao, base, [origem, destino], { ...comando, solicitacaoId: '000139' }), /indisponível/i);
  assert.throws(() => registro.redistribuir(sessao, [{ ...base[0], situacao: 'Concluída' }], [origem, destino], comando), /indisponível/i);
  assert.throws(() => registro.redistribuir({...sessao, perfil:'marcadora'}, base, [origem, destino], comando), /indisponível/i);
  assert.deepEqual(registro.eventosDoSetor(sessao), []);
});

test('rótulos legados de 000136 e 000137 não viram atribuições verificadas', () => {
  for (const id of ['000136', '000137']) {
    const solicitacao = solicitacoesDemonstrativas.find(item => item.id === id);
    assert.equal(solicitacao.atribuicao, undefined);
    assert.equal(solicitacao.responsavel, 'Responsável legado não verificado');
  }
});
