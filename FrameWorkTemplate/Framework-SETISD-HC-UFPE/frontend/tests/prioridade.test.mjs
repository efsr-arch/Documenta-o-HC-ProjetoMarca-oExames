import assert from 'node:assert/strict';
import test from 'node:test';
import { calcularPrioridade, avaliarProtocolo, ordenarPorPrioridade, evidenciasSinteticas, pesosIniciais } from '../src/domain/prioridade.ts';
import { criarRegistroPrioridade } from '../src/domain/registroPrioridade.ts';

const setorId = 'setor-demo-a';
const coord = { identidadeId: 'demo-coordenadora', perfil: 'coordenadora', setorId, ativo: true, modo: 'demonstracao' };
const sid = { sid: 100, localizacao: 0, especialidade: 0 };
const dados = (id, valores, extra = {}) => ({
  id, exame: 'Exame sintético', situacao: 'Pendente', evidenciasPrioridade: evidenciasSinteticas(...valores), ...extra,
});

test('calcula a função ponderada, as contribuições e os limites sem arredondar para a escala', () => {
  const resultado = calcularPrioridade({ sid: 40, localizacao: 30, especialidade: 30 }, { sid: 70, localizacao: 20, especialidade: 40.125 });
  assert.deepEqual(resultado.contribuicoes, { sid: 28, localizacao: 6, especialidade: 12.0375 });
  assert.equal(resultado.pontuacao, 46.0375);
  for (const limite of [0, 100]) {
    assert.equal(calcularPrioridade(pesosIniciais, { sid: limite, localizacao: limite, especialidade: limite }).pontuacao, limite);
  }
});

test('rejeita pesos ou dados inválidos, inclusive critério inválido de peso zero', () => {
  for (const pesos of [{ ...sid, sid: 99 }, { ...sid, sid: 101, localizacao: -1 }, { ...sid, sid: '100' },
    { ...sid, sid: Infinity }, { ...sid, sid: 99.5, localizacao: 0.5 }, { ...sid, diasCorridos: 5 }]) {
    assert.throws(() => calcularPrioridade(pesos, { sid: 90 }));
  }
  for (const valor of [-1, 101, Infinity, NaN, '0']) assert.throws(() => calcularPrioridade(sid, { sid: 50, localizacao: valor }));
});

test('separa ausência e zero e conserva contribuições conhecidas', () => {
  const incompleta = calcularPrioridade(pesosIniciais, { sid: 0, especialidade: 100 });
  assert.deepEqual(incompleta, { pontuacao: null, faltantes: ['localizacao'], contribuicoes: { sid: 0, localizacao: null, especialidade: 33 } });
  assert.deepEqual(calcularPrioridade(sid, { sid: 0, localizacao: null }),
    { pontuacao: 0, faltantes: [], contribuicoes: { sid: 0, localizacao: 0, especialidade: 0 } });
  const cedo = avaliarProtocolo(dados('x', [33, 12, 45], { diasCorridos: 1 }), pesosIniciais, 1);
  const tarde = avaliarProtocolo(dados('x', [33, 12, 45], { diasCorridos: 999 }), pesosIniciais, 1);
  assert.deepEqual(cedo, tarde);
});

test('preserva resultados individuais, usa a maior nota completa e empata de forma estável sem arredondar', () => {
  const itens = [
    { id: 'a', codigo: 'SINTA', nome: 'Sintético A', evidenciasPrioridade: evidenciasSinteticas(12.347) },
    { id: 'b', codigo: 'SINTB', nome: 'Sintético B' },
    { id: 'c', codigo: 'SINTC', nome: 'Sintético C', evidenciasPrioridade: evidenciasSinteticas(12.346) },
  ];
  const grupo = dados('grupo', [100, 100, 100], { exames: itens });
  const resultado = avaliarProtocolo(grupo, sid, 2);
  assert.ok(Math.abs(resultado.pontuacao - 12.347) < 1e-12);
  assert.equal(resultado.incompleta, true);
  assert.deepEqual(resultado.itens.map(item => [item.id, item.resultado?.pontuacao?.toFixed(3) ?? null]),
    [['a', '12.347'], ['b', null], ['c', '12.346']]);
  const fila = [dados('menor',[12.346]), dados('empate',[12.347]), grupo, dados('falta',[])];
  assert.deepEqual(ordenarPorPrioridade(fila, sid, 2).map(item => item.solicitacao.id), ['empate', 'grupo', 'menor', 'falta']);
});

test('simulação não escreve e a publicação guarda cálculo comparável, versões e resultados anteriores', () => {
  const registro = criarRegistroPrioridade();
  const fila = [dados('A', [100,0,0]), dados('B',[0,90,80]), dados('C',[50])];
  const proposta = { setorId, revisao: 1, pesos: sid };
  const antes = JSON.stringify(fila);
  const previa = registro.simular(coord, proposta, fila);
  assert.deepEqual(previa.ordenacao.map(item => [item.id,item.atual,item.proposta]), [['A',2,1],['B',1,3],['C',3,2]]);
  assert.equal(registro.consultar(coord).vigente.versao, 1);
  assert.deepEqual(registro.consultar(coord).eventos, []);
  const comando = { ...proposta, motivo: 'Simulação sintética', confirmada: true };
  registro.publicar(coord, comando, fila);
  const estado = registro.consultar(coord);
  assert.equal(estado.vigente.versao, 2);
  assert.equal(estado.vigente.autoraId, coord.identidadeId);
  assert.ok(Number.isFinite(Date.parse(estado.vigente.publicadaEm)));
  assert.equal(estado.versoes[0].situacao, 'anterior');
  assert.deepEqual(estado.eventos[0].resultados, previa.ordenacao);
  assert.equal(JSON.stringify(fila), antes);
  assert.throws(() => registro.publicar(coord, comando, fila), /revisão/i);
  assert.throws(() => registro.publicar(coord, { ...comando, revisao: 2 }, fila), /vigente/i);
  estado.eventos[0].resultados[0].proposta = 99;
  assert.equal(registro.consultar(coord).eventos[0].resultados[0].proposta, 1);
});

test('ignora pendências operacionais e concluídas, conserva congeladas e bloqueia publicação fora do escopo', () => {
  const registro = criarRegistroPrioridade();
  const congelada = { ...calcularPrioridade(sid, { sid: 15 }), versao: 1 };
  const fila = [dados('fechada',[99],{situacao:'Concluída', prioridadeCongelada: congelada}),
    dados('pendencia',[99],{informacoesPendentes:['Conferir vínculo']}), dados('apta',[50])];
  assert.equal(avaliarProtocolo(fila[0], pesosIniciais, 2).pontuacao, 15);
  assert.equal(avaliarProtocolo(fila[1], sid, 2).elegivel, false);
  const comando = { setorId, revisao: 1, pesos: sid, confirmada: true, motivo: 'Exemplo' };
  for (const sessao of [null, { ...coord, perfil:'marcadora' }, { ...coord, perfil:'administrador' },
    { ...coord, setorId:'setor-demo-b' }, { ...coord, modo:'institucional' }]) {
    assert.throws(() => registro.publicar(sessao, comando, fila));
  }
  assert.throws(() => registro.publicar(coord, { ...comando, confirmada:false }, fila));
  registro.publicar(coord, comando, fila);
  assert.deepEqual(registro.consultar(coord).eventos[0].resultados.map(item => item.id), ['apta']);
  assert.equal(registro.consultar({ ...coord, setorId:'setor-demo-b' }).vigente.versao, 1);
  assert.equal(registro.consultar({ ...coord, perfil:'marcadora' }), null);
});

test('empates matemáticos decimais preservam a ordem mesmo com distribuição diferente dos termos', () => {
  const fila = [dados('primeira', [0.01, 0.23, 0.01]), dados('segunda', [0.01, 0.01, 0.23])];
  const ordenada = ordenarPorPrioridade(fila, pesosIniciais, 1);
  assert.deepEqual(ordenada.map(item => item.solicitacao.id), ['primeira', 'segunda']);
  assert.deepEqual(ordenada.map(item => item.resultado.pontuacao), [0.0826, 0.0826]);
});

test('AGHU sem evidência autorizada não permite comparação quantitativa de posições', () => {
  const importada = dados('aghu', [80, 90, 100], { origem: 'AGHU' });
  const simulado = criarRegistroPrioridade().simular(coord, { setorId, revisao: 1, pesos: sid }, [importada]);
  assert.equal(simulado.ordenacao[0].resultadoAtual.pontuacao, null);
  assert.equal(simulado.ordenacao[0].resultadoProposta.pontuacao, null);
  assert.equal(simulado.comparavel, false);
});
