import assert from 'node:assert/strict';
import test from 'node:test';
import { createPinia } from 'pinia';
import { avaliarProtocolo, pesosIniciais } from '../src/domain/prioridade.ts';
import { useFilasStore } from '../src/stores/filas.ts';
import { useGestaoVagasStore } from '../src/stores/gestaoVagas.ts';
import { filtrarSolicitacoes } from '../src/data/filaMarcacao.ts';

test('calcula os indicadores da fila e usa somente pontuações da escala demonstrativa', () => {
  const filas = useFilasStore(createPinia());
  assert.deepEqual(filas.resumoEspera, { total: 8, maiorEspera: 18, totalExames: 4 });
  assert.deepEqual(
    [...new Set(filas.espera.map(item => avaliarProtocolo(item, pesosIniciais, 1).pontuacao))].sort((a, b) => a - b),
    [0, 20, 40, 60, 80, 100],
  );
});

test('combina busca, exame e clínica nas solicitações em espera', () => {
  const filas = useFilasStore(createPinia());
  const filtros = { busca: ' #000205 ', exame: 'Tomografia', clinica: 'Oncologia', situacao: '' };
  assert.deepEqual(filtrarSolicitacoes(filas.espera, filtros).map(item => item.id), ['000205']);
  assert.deepEqual(filtrarSolicitacoes(filas.espera, { ...filtros, exame: 'Ressonância' }), []);
});

test('encaminha uma vez, preserva a data e atualiza as duas filas e seus indicadores', () => {
  const pinia = createPinia();
  const filas = useFilasStore(pinia);
  const gestao = useGestaoVagasStore(pinia);

  const antes = filas.espera.find(item => item.id === '000201');
  assert.ok(antes);

  assert.equal(filas.encaminhar(antes.id), true);
  assert.equal(filas.encaminhar(antes.id), false);
  assert.equal(filas.espera.some(item => item.id === antes.id), false);

  assert.deepEqual(filas.marcacao[0], {
    ...antes,
    situacao: 'Pendente',
    responsavel: 'Não atribuído',
  });

  assert.equal(filas.marcacao.length, 13);
  assert.deepEqual(filas.resumoEspera, {
    total: 7,
    maiorEspera: 15,
    totalExames: 4,
  });

  // Verifica que não é possível encaminhar sem vaga.
  assert.equal(filas.encaminhar('000206'), false);

  // Abre uma vaga extra na grade de Ecocardiograma.
  const gradeEco = gestao.grades.find(
    g => g.exame === 'Ecocardiograma'
  );

  assert.ok(gradeEco);
  assert.equal(gestao.ajustarVagasExtras(gradeEco.id, 1).ok, true);

  // Agora o encaminhamento deve funcionar.
  assert.equal(filas.encaminhar('000206'), true);
  assert.equal(filas.resumoEspera.totalExames, 3);
});

test('mantém o estado vazio coerente quando todas as solicitações são encaminhadas', () => {
  const pinia = createPinia();
  const filas = useFilasStore(pinia);
  const gestao = useGestaoVagasStore(pinia);

  // Prepara capacidade suficiente para todas as solicitações.
  const vagasExtras = [
    { exame: 'Tomografia', quantidade: 1 },
    { exame: 'Ressonância', quantidade: 2 },
    { exame: 'Ecocardiograma', quantidade: 1 },
  ];

  for (const ajuste of vagasExtras) {
    const grade = gestao.grades.find(
      g => g.exame === ajuste.exame
    );

    assert.ok(grade);

    const resultado = gestao.ajustarVagasExtras(
      grade.id,
      ajuste.quantidade
    );

    assert.equal(resultado.ok, true);
  }

  // Prepara e encaminha cada solicitação no cenário de teste.
for (const item of [...filas.espera]) {
  const todas = [...filas.espera, ...filas.marcacao];

  const analise = gestao.analisarSolicitacao(item, todas);

  // Simula pareceres técnicos para incompatibilidades bloqueantes.
  for (const ocorrencia of analise.incompatibilidades) {
    if (
      ocorrencia.severidade === 'bloqueante' &&
      !ocorrencia.resolvida
    ) {
      const liberacao = gestao.resolverIncompatibilidade(
        item.id,
        ocorrencia.regraId,
        'Parecer técnico fictício para teste automatizado.'
      );

      assert.equal(liberacao.ok, true);
    }
  }

  // Encaminha a solicitação com justificativa para eventuais alertas.
  const resultado = filas.encaminharComGestao(item.id, {
    justificativaAlerta: 'Justificativa fictícia para teste automatizado.',
  });

  assert.equal(
    resultado.ok,
    true,
    `Falha no protocolo ${item.id}: ${resultado.erro ?? ''}`
  );
}

  assert.deepEqual(filas.resumoEspera, {
    total: 0,
    maiorEspera: 0,
    totalExames: 0,
  });

  assert.equal(filas.marcacao.length, 20);
  assert.equal(useFilasStore(createPinia()).espera.length, 8);
});
