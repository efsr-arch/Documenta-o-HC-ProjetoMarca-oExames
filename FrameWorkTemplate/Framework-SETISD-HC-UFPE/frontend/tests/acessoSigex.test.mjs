import assert from 'node:assert/strict';
import { access } from 'node:fs/promises';
import test from 'node:test';

const moduloPolitica = new URL('../src/domain/acessoSigex.ts', import.meta.url);

// A ausência da política é um resultado de produto no RED. Um módulo
// presente com erro de sintaxe ou dependência deve falhar na inicialização.
const politica = await access(moduloPolitica).then(
  () => import(moduloPolitica.href),
  error => {
    if (error.code === 'ENOENT') return {};
    throw error;
  },
);
const setorId = 'setor-demo-a';
const recursoDoSetor = { setorId };
const recursoDeOutroSetor = { setorId: 'setor-demo-b' };
const sessao = (perfil, propriedades = {}) => ({
  identidadeId: 'identidade-sintetica',
  perfil,
  setorId,
  modo: 'demonstracao',
  ativo: true,
  ...propriedades,
});

function avaliar(sujeito, capacidades, recurso) {
  assert.equal(typeof politica.pode, 'function',
    'A aplicação precisa expor o avaliador central de capacidades SIGEx');
  return Object.fromEntries(capacidades.map(capacidade =>
    [capacidade, politica.pode(sujeito, capacidade, recurso)],
  ));
}

function verificar(sujeito, esperado, recurso = recursoDoSetor) {
  assert.deepEqual(avaliar(sujeito, Object.keys(esperado), recurso), esperado);
}

test('marcadora opera filas, importa, consulta histórico e copia preparo no próprio escopo', () => {
  verificar(sessao('marcadora'), {
    'fila.operar': true,
    'solicitacao.ler': true,
    'solicitacao.importar': true,
    'historico.operacional': true,
    'preparo.copiar': true,
    'coordenacao.acessar': false,
    'relatorio.gerencial': false,
    'preparo.configurar': false,
    'prioridade.configurar': false,
    'coordenadora.provisionar': false,
  });
});

test('coordenadora reúne operação e gestão de setor sem provisionamento técnico', () => {
  verificar(sessao('coordenadora'), {
    'fila.operar': true,
    'solicitacao.importar': true,
    'preparo.copiar': true,
    'coordenacao.acessar': true,
    'acesso.decidir': true,
    'equipe.gerenciar': true,
    'preparo.configurar': true,
    'prioridade.configurar': true,
    'relatorio.gerencial': true,
    'coordenadora.provisionar': false,
  });
});

test('administrador SETISD pode provisionar e consultar agregados sem permissão clínica implícita', () => {
  verificar(sessao('administrador', { setorId: null }), {
    'coordenadora.provisionar': true,
    'indicador.agregado': true,
    'fila.operar': false,
    'solicitacao.ler': false,
    'solicitacao.importar': false,
    'historico.operacional': false,
    'preparo.copiar': false,
    'coordenacao.acessar': false,
    'relatorio.gerencial': false,
  });
});

test('o setor do recurso limita operações e gestão mesmo com vínculo ativo', () => {
  verificar(sessao('coordenadora'), {
    'solicitacao.ler': false,
    'acesso.decidir': false,
    'equipe.gerenciar': false,
    'relatorio.gerencial': false,
  }, recursoDeOutroSetor);
  verificar(sessao('marcadora'), { 'solicitacao.ler': false }, recursoDeOutroSetor);
});

test('sessão ausente, vínculo inativo e capacidade desconhecida são negados', () => {
  verificar(null, { 'solicitacao.ler': false });
  verificar(sessao('marcadora', { ativo: false }), { 'fila.operar': false });
  verificar(sessao('administrador', { ativo: false }), { 'coordenadora.provisionar': false });
  verificar(sessao('coordenadora'), { 'capacidade.desconhecida': false });
});

test('perfil desconhecido e setor ausente não habilitam operação', () => {
  verificar(sessao('perfil-inexistente'), {
    'fila.operar': false,
    'tecnica.acessar': false,
  });
  verificar(sessao('marcadora', { setorId: null }), { 'solicitacao.ler': false });
});

test('vínculo institucional técnico preserva configurações sem herdar o provisionamento sintético', () => {
  verificar(sessao('administrador', { setorId: null, modo: 'institucional' }), {
    'configuracao.institucional': true,
    'coordenadora.provisionar': false,
    'solicitacao.ler': false,
    'indicador.agregado': true,
  });
  verificar(sessao('administrador'), { 'configuracao.institucional': false });
});
