import assert from 'node:assert/strict';
import test from 'node:test';
import { createPinia, setActivePinia } from 'pinia';
import {
  analisarSolicitacao,
  avaliarDisponibilidade,
  calcularGrade,
  detectarIncompatibilidades,
} from '../src/services/gestaoVagasService.ts';
import { regrasIncompatibilidadeIniciais } from '../src/data/gestaoVagas.ts';
import { useFilasStore } from '../src/stores/filas.ts';
import { useGestaoVagasStore } from '../src/stores/gestaoVagas.ts';

function criarPiniaAtivo() {
  const pinia = createPinia();
  setActivePinia(pinia);
  return pinia;
}

test('calcula capacidade operacional, vagas livres e status da grade corretamente', () => {
  const disponivel = calcularGrade({
    id: 'g1',
    exame: 'Ultrassonografia',
    equipamento: 'Sala 03',
    turno: 'Manhã',
    capacidadeBase: 10,
    vagasExtras: 2,
    vagasBloqueadas: 1,
    vagasOcupadas: 7,
    bloqueada: false,
    motivoBloqueio: '',
    aceitaContraste: false,
    suporteSedacao: false,
    ultimaAtualizacao: '25/11/2026',
  });
  assert.equal(disponivel.capacidadeOperacional, 11);
  assert.equal(disponivel.vagasDisponiveis, 4);
  assert.equal(disponivel.taxaOcupacao, 64);
  assert.equal(disponivel.status, 'Disponível');

  const ultimas = calcularGrade({ ...disponivel, vagasOcupadas: 9 });
  assert.equal(ultimas.vagasDisponiveis, 2);
  assert.equal(ultimas.status, 'Últimas vagas');

  const esgotada = calcularGrade({ ...disponivel, vagasOcupadas: 11 });
  assert.equal(esgotada.vagasDisponiveis, 0);
  assert.equal(esgotada.status, 'Esgotada');

  const bloqueada = calcularGrade({ ...disponivel, bloqueada: true, motivoBloqueio: 'Manutenção' });
  assert.equal(bloqueada.vagasDisponiveis, 0);
  assert.equal(bloqueada.status, 'Bloqueada');
});

test('impede reduzir capacidade abaixo das vagas já ocupadas e permite abrir vagas extras', () => {
  criarPiniaAtivo();
  const gestao = useGestaoVagasStore();

  const eco = gestao.gradesCalculadas.find(g => g.exame === 'Ecocardiograma');
  assert.ok(eco);
  assert.equal(eco.vagasDisponiveis, 0);

  const reducaoInvalida = gestao.atualizarGrade(eco.id, { capacidadeBase: 5 });
  assert.equal(reducaoInvalida.ok, false);

  const extra = gestao.ajustarVagasExtras(eco.id, 2);
  assert.equal(extra.ok, true);
  assert.equal(avaliarDisponibilidade('Ecocardiograma', gestao.grades).vagasDisponiveis, 2);

  const removendo = gestao.ajustarVagasExtras(eco.id, -1);
  assert.equal(removendo.ok, true);
  assert.equal(avaliarDisponibilidade('Ecocardiograma', gestao.grades).vagasDisponiveis, 1);
});

test('detecta incompatibilidades clínicas, de recurso da grade e entre exames do mesmo paciente', () => {
  const gradeTcSemSedacao = calcularGrade({
    id: 'grade-tc',
    exame: 'Tomografia',
    equipamento: 'Tomógrafo 64 canais',
    turno: 'Integral',
    capacidadeBase: 10,
    vagasExtras: 0,
    vagasBloqueadas: 0,
    vagasOcupadas: 5,
    bloqueada: false,
    motivoBloqueio: '',
    aceitaContraste: true,
    suporteSedacao: false,
    ultimaAtualizacao: '25/11/2026',
  });

  const ocorrencias = detectarIncompatibilidades(
    {
      id: '9001',
      paciente: 'Maria Silva',
      prontuario: 'PRONT-90',
      exame: 'Tomografia',
      data: '2026-11-20',
      situacao: 'Aguardando vaga',
    },
    {
      regras: regrasIncompatibilidadeIniciais,
      grade: gradeTcSemSedacao,
      condicoes: ['Alergia a contraste iodado', 'Necessita sedação'],
      outrasSolicitacoes: [
        {
          id: '9002',
          paciente: 'Maria Silva',
          prontuario: 'PRONT-90',
          exame: 'Ressonância',
          data: '2026-11-22',
          situacao: 'Pendente',
        },
        {
          id: '9003',
          paciente: 'Maria Silva',
          prontuario: 'PRONT-90',
          exame: 'Tomografia',
          data: '2026-11-24',
          situacao: 'Em análise',
        },
      ],
    },
  );

  assert.ok(ocorrencias.some(o => o.regraId === 'reg-tc-alergia-contraste' && o.severidade === 'bloqueante'));
  assert.ok(ocorrencias.some(o => o.regraId === 'reg-recurso-sedacao' && o.severidade === 'bloqueante'));
  assert.ok(ocorrencias.some(o => o.regraId === 'reg-tc-rm-contraste' && o.severidade === 'alerta'));
  assert.ok(ocorrencias.some(o => o.regraId === 'duplicidade-9003' && o.severidade === 'alerta'));
});

test('detecta conflito entre exames dentro de um mesmo protocolo importado com múltiplos exames', () => {
  const analise = analisarSolicitacao(
    {
      id: 'aghu-777',
      paciente: 'Paciente Multi',
      prontuario: '12345',
      exame: 'Tomografia',
      exames: [
        { id: '1', linha: 2, codigo: 'TC01', nome: 'Tomografia' },
        { id: '2', linha: 3, codigo: 'RM01', nome: 'Ressonância' },
      ],
      data: '2026-11-20',
      situacao: 'Pendente',
    },
    [],
    regrasIncompatibilidadeIniciais,
    [],
    [],
  );

  assert.ok(analise.incompatibilidades.some(o => o.regraId === 'reg-tc-rm-contraste'));
});

test('encaminhamento com gestão bloqueia sem vaga, bloqueia incompatibilidade e consome/devolve vaga corretamente', () => {
  criarPiniaAtivo();
  const filas = useFilasStore();
  const gestao = useGestaoVagasStore();

  // 1. Protocolo #000206 (Ecocardiograma) inicia sem vaga disponível
  const semVaga = filas.encaminharComGestao('000206');
  assert.equal(semVaga.ok, false);
  assert.match(semVaga.erro ?? '', /Sem vagas disponíveis/i);

  // Abrir 1 vaga extra em Ecocardiograma libera o encaminhamento
  const gradeEco = gestao.grades.find(g => g.exame === 'Ecocardiograma');
  assert.ok(gradeEco);
  gestao.ajustarVagasExtras(gradeEco.id, 1);

  const encaminhouEco = filas.encaminharComGestao('000206');
  assert.equal(encaminhouEco.ok, true);
  assert.equal(encaminhouEco.vagasRestantes, 0);
  assert.equal(avaliarDisponibilidade('Ecocardiograma', gestao.grades).vagasDisponiveis, 0);

  // 2. Devolver à Fila de Espera devolve a vaga consumida para a grade
  const devolucao = filas.devolverParaEspera('000206', 'Grade do turno ajustada no AGHUx');
  assert.equal(devolucao.ok, true);
  assert.equal(devolucao.vagaLiberada, true);
  assert.equal(avaliarDisponibilidade('Ecocardiograma', gestao.grades).vagasDisponiveis, 1);
  assert.ok(filas.espera.some(item => item.id === '000206'));

  // 3. Protocolo #000205 (Tomografia) tem alergia a contraste (bloqueante)
  const bloqueado = filas.encaminharComGestao('000205');
  assert.equal(bloqueado.ok, false);
  assert.match(bloqueado.erro ?? '', /bloqueante/i);

  // Liberar com parecer técnico permite encaminhar
  const liberacao = gestao.resolverIncompatibilidade(
    '000205',
    'reg-tc-alergia-contraste',
    'Protocolo sem contraste autorizado pela Oncologia.',
  );
  assert.equal(liberacao.ok, true);
  const encaminhouTc = filas.encaminharComGestao('000205');
  assert.equal(encaminhouTc.ok, true);

  // 4. Protocolo #000204 (Tomografia) possui alerta (creatinina pendente) e exige justificativa
  const semJustificativa = filas.encaminharComGestao('000204');
  assert.equal(semJustificativa.ok, false);
  assert.match(semJustificativa.erro ?? '', /justificativa/i);

  const comJustificativa = filas.encaminharComGestao('000204', {
    justificativaAlerta: 'Creatinina recente de 0,8 mg/dL conferida no AGHUx.',
  });
  assert.equal(comJustificativa.ok, true);
  assert.equal(comJustificativa.vagasRestantes, 0);
});

test('desativar ou cadastrar nova regra de incompatibilidade altera imediatamente a análise da fila', () => {
  criarPiniaAtivo();
  const filas = useFilasStore();
  const gestao = useGestaoVagasStore();

  const item201 = filas.espera.find(item => item.id === '000201');
  assert.ok(item201);
  assert.equal(gestao.analisarSolicitacao(item201, filas.espera).bloqueantesPendentes, 0);

  // Cadastrar nova regra bloqueante aplicável a Tomografia + Gestante
  const nova = gestao.salvarRegra({
    titulo: 'Restrição de radiação em gestante',
    tipo: 'condicao_clinica',
    exameOrigem: 'Tomografia',
    condicaoClinica: 'Gestante / suspeita de gravidez',
    severidade: 'bloqueante',
    ativa: true,
    descricao: 'Exposição à radiação ionizante requer avaliação obstétrica.',
    orientacao: 'Substituir por Ultrassonografia ou Ressonância sem contraste.',
  });
  assert.equal(nova.ok, true);
  assert.ok(nova.id);

  gestao.adicionarCondicaoProtocolo('000201', 'Gestante / suspeita de gravidez');
  assert.equal(gestao.analisarSolicitacao(item201, filas.espera).bloqueantesPendentes, 1);

  // Desativar a regra remove o bloqueio
  gestao.alternarRegra(nova.id);
  assert.equal(gestao.analisarSolicitacao(item201, filas.espera).bloqueantesPendentes, 0);
});
