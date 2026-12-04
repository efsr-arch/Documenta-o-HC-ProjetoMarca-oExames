import assert from 'node:assert/strict';
import test from 'node:test';
import { copyOperationalText, formatExamSlot, preparationMessage } from '../src/services/sigexItemClipboard.ts';

test('copia somente o campo selecionado sem remover zeros à esquerda', async () => {
  const writes = [];
  const clipboard = { writeText: async value => { writes.push(value); } };
  await copyOperationalText('000714', clipboard);
  assert.deepEqual(writes, ['000714']);
});

test('não copia campos ausentes e propaga falhas para feedback na tela', async () => {
  await assert.rejects(copyOperationalText(' ', { writeText: async () => assert.fail() }));
  await assert.rejects(copyOperationalText('000714', { writeText: async () => { throw Error('Bloqueado'); } }), /Bloqueado/);
});

test('formata dia e hora no fuso operacional, incluindo a virada de ano', () => {
  assert.deepEqual(formatExamSlot('2027-01-01T01:20:00Z'), {
    date: '31/12/2026',
    time: '22:20',
  });
});

test('mensagem usa somente exame, vaga e a versão de preparo fornecida', () => {
  const text = preparationMessage('Exame sintético', '2026-12-07T11:30:00Z', 'Sala fictícia', {
    instructions: 'Texto sintético de validação.',
    recommendations: null,
  });
  assert.equal(text, 'Exame sintético\nData: 07/12/2026\nHorário: 08:30\nLocal: Sala fictícia\n\nTexto sintético de validação.');
});
