import assert from 'node:assert/strict';
import test from 'node:test';
import {
  montarCamposAghu,
  montarMensagemPreparo,
  montarResumoAghu,
} from '../src/services/clipboardAghu.ts';
import {
  chaveItemExame,
  classeSituacao,
  formatarDataBr,
  obterAcoesPermitidas,
  rotuloStatus,
} from '../src/types/acompanhamento.ts';

const acompanhamentoBase = {
  solicitacao_id: 'aghu-00090',
  codigo_externo: '00090',
  paciente: 'Maria Silva',
  prontuario: '987654',
  exame_codigo: 'TC01',
  exame_nome: 'Tomografia de Crânio',
  clinica: 'Neurologia',
  unidade_solicitante: 'UDI',
};

const agendamentoBase = {
  data_agendada: '2026-11-12',
  hora_agendada: '09:30',
  local_execucao: 'UDI · Sala 02',
  observacao_vaga: 'Trazer creatinina recente.',
};

test('monta campos copiáveis para o AGHU e resumo textual completo', () => {
  const campos = montarCamposAghu(acompanhamentoBase, agendamentoBase);
  assert.equal(campos.find((c) => c.id === 'prontuario')?.valor, '987654');
  assert.equal(campos.find((c) => c.id === 'protocolo')?.valor, '00090');
  assert.equal(campos.find((c) => c.id === 'exame')?.valor, 'TC01 · Tomografia de Crânio');
  assert.equal(campos.find((c) => c.id === 'data_hora')?.valor, '12/11/2026 às 09:30');

  const resumo = montarResumoAghu(campos);
  assert.match(resumo, /Prontuário: 987654/);
  assert.match(resumo, /Sala \/ Unidade executante: UDI · Sala 02/);
  assert.match(resumo, /Observação da vaga: Trazer creatinina recente\./);
});

test('desabilita cópia de prontuário ausente e usa fallback quando preparo não está cadastrado', () => {
  const campos = montarCamposAghu(
    { ...acompanhamentoBase, prontuario: null, unidade_solicitante: null, clinica: null },
    { ...agendamentoBase, observacao_vaga: null },
  );
  assert.equal(campos.find((c) => c.id === 'prontuario')?.copiavel, false);
  assert.equal(campos.find((c) => c.id === 'unidade')?.copiavel, false);

  const msgSemPreparo = montarMensagemPreparo(acompanhamentoBase, agendamentoBase, null, true);
  assert.match(msgSemPreparo, /HC-UFPE · Confirmação de exame/);
  assert.match(msgSemPreparo, /12\/11\/2026 às 09:30/);
  assert.match(msgSemPreparo, /ainda não cadastradas/);

  const msgComPreparo = montarMensagemPreparo(
    acompanhamentoBase,
    agendamentoBase,
    { titulo: 'Preparo TC', instrucoes: 'Jejum de 4 horas.', versao: 2 },
    false,
  );
  assert.equal(msgComPreparo, 'Preparo TC (v2)\nJejum de 4 horas.');
});

test('controla ações permitidas por status na máquina de estados', () => {
  const pendente = obterAcoesPermitidas('PENDENTE');
  assert.equal(pendente.confirmarPaciente, true);
  assert.equal(pendente.painelAghuVisivel, false);
  assert.equal(pendente.registrarDesfecho, false);

  const confirmado = obterAcoesPermitidas('CONFIRMADO_PACIENTE');
  assert.equal(confirmado.confirmarPaciente, false);
  assert.equal(confirmado.painelAghuVisivel, true);
  assert.equal(confirmado.registrarAghu, true);
  assert.equal(confirmado.registrarPreparo, true);
  assert.equal(confirmado.registrarDesfecho, false);
  assert.equal(confirmado.exigeConferenciaAghuAoAlterar, false);

  const agendado = obterAcoesPermitidas('AGENDADO_AGHU');
  assert.equal(agendado.registrarAghu, false);
  assert.equal(agendado.registrarDesfecho, true);
  assert.equal(agendado.reagendar, true);
  assert.equal(agendado.exigeConferenciaAghuAoAlterar, true);

  const realizado = obterAcoesPermitidas('REALIZADO');
  assert.equal(realizado.cancelar, false);
  assert.equal(realizado.reagendar, false);
  assert.equal(realizado.registrarDesfecho, false);
});

test('gera chave estável de exame e formata rótulos e datas', () => {
  assert.equal(chaveItemExame('000134', null, 'Ressonância Magnética'), '000134::ressonancia-magnetica');
  assert.equal(chaveItemExame('aghu-90', 'TC-01', 'Tomografia'), 'aghu-90::tc-01');
  assert.equal(rotuloStatus('AGENDADO_AGHU'), 'Agendado no AGHU');
  assert.equal(classeSituacao('CONFIRMADO_PACIENTE'), 'confirmado');
  assert.equal(formatarDataBr('2026-11-12'), '12/11/2026');
});
