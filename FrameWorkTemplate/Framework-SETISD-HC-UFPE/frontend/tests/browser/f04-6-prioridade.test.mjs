import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo, SIGEX_F045_BASE_URL: anterior, SIGEX_EVIDENCIAS: evidencias } = process.env;
assert.ok(base && demo && anterior);
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
const rota = '/coordenacao/prioridade';
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM_PATH }); });
after(async () => browser?.close());

async function comPagina(width, executar) {
  const contexto = await browser.newContext({ viewport: { width, height: 900 } });
  await contexto.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', { value: {
      writeText: async texto => { window.textoCopiadoTeste = texto; },
    } });
  });
  try {
    await executar(await contexto.newPage());
  } finally {
    await contexto.close();
  }
}
async function navegar(page, caminho) {
  await page.evaluate(caminho => document.querySelector('#app').__vue_app__
    .config.globalProperties.$router.push(caminho), caminho);
}
async function entrar(page, usuario, senha, permitido = true) {
  await page.locator('#username').fill(usuario);
  await page.locator('#password').fill(senha);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  if (permitido) await page.waitForURL('**/visao-geral');
  else await page.getByRole('alert').filter({ hasText: /não foi possível autenticar/i }).waitFor();
}
async function sair(page) {
  await page.evaluate(async () => {
    const { $pinia, $router } = document.querySelector('#app').__vue_app__.config.globalProperties;
    await $pinia._s.get('auth').logout($router);
  });
  await page.locator('#username').waitFor();
}
async function abrirPrioridade(page) {
  await navegar(page, '/coordenacao');
  await page.getByRole('link', { name: 'Configuração de prioridade', exact: true }).click({ timeout: 4000 });
  await page.waitForURL('**' + rota);
}
async function simularSID(page) {
  await page.getByLabel('Peso SID').fill('100');
  await page.getByLabel('Peso Localização').fill('0');
  await page.getByLabel('Peso Especialidade').fill('0');
  await page.getByRole('button', { name: 'Simular configuração' }).click();
  await page.getByRole('heading', { name: 'Impacto na ordenação' }).waitFor();
}
async function publicar(page) {
  await page.getByRole('button', { name: 'Revisar publicação' }).click();
  await page.getByLabel('Motivo da publicação').fill('Ensaio sintético de ordenação');
  await page.getByLabel('Confirmo a publicação desta configuração').check();
  await page.getByRole('button', { name: 'Publicar configuração', exact: true }).click();
  await page.getByRole('status').filter({ hasText: 'Versão 2 publicada.' }).waitFor();
}
const verPrimeiraMarcacao = page => page.evaluate(() =>
  document.querySelector('#app').__vue_app__.config.globalProperties.$pinia._s.get('filasAutorizadas').marcacao[0].id);

for (const width of [1280, 390]) test('F04.6: simulação isolada, publicação e ordem para marcadora em ' + width + ' px', () => comPagina(width, async page => {
  await page.goto(demo + '/login');
  await entrar(page, 'coordenadora', 'coord123');
  await abrirPrioridade(page);
  assert.equal(await verPrimeiraMarcacao(page), '000135');
  await page.getByLabel('Peso SID').fill('100');
  assert.equal(await page.getByRole('button', { name: 'Simular configuração' }).isDisabled(), true);
  await simularSID(page);
  const linha = page.getByRole('row').filter({ hasText: '#000134' });
  await linha.getByText('2 → 1', { exact: true }).waitFor();
  assert.equal(await verPrimeiraMarcacao(page), '000135');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  if (evidencias) await page.screenshot({ path: evidencias + '/f046-simulacao-' + width + '.png', fullPage: true });
  await publicar(page);
  await page.getByText('Histórico de configurações', { exact: true }).click();
  await page.getByText('Ensaio sintético de ordenação', { exact: true }).waitFor();
  if (evidencias) await page.screenshot({ path: evidencias + '/f046-historico-' + width + '.png', fullPage: true });
  await sair(page);
  await entrar(page, 'marcadora01', 'marcadora123');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await navegar(page, '/fila-marcacao');
  const linhas = page.getByRole('row').filter({ has: page.getByRole('link', { name: /Ver detalhes do protocolo/ }) });
  await linhas.first().getByText('#000134', { exact: true }).waitFor();
  await linhas.first().getByText('100/100', { exact: true }).waitFor();
  if (evidencias) await page.screenshot({ path: evidencias + '/f046-fila-' + width + '.png', fullPage: true });
}));

test('F04.6: acesso direto, SETISD demo e isolamento institucional', () => comPagina(1280, async page => {
  await page.goto(demo + rota);
  await page.waitForURL(url => url.pathname === '/login');
  await entrar(page, 'admin', 'admin');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await page.goto(base + '/login');
  await page.getByText('Lembrar de mim', { exact: true }).click();
  await entrar(page, 'admin', 'admin');
  await navegar(page, rota);
  await page.getByRole('status').filter({ hasText: 'A configuração institucional de prioridade está indisponível' }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Simular configuração' }).count(), 0);
  const temRefresh = async origem => (await page.context().cookies(origem)).some(cookie => cookie.name === 'refresh_token');
  assert.equal(await temRefresh(base), true);
  assert.equal(await temRefresh(demo), false);
  assert.equal(await temRefresh(anterior), false);
}));

test('F04 integrada: solicitação, equipe, redistribuição, preparo e prioridade na mesma aba', () => comPagina(1280, async page => {
  await page.goto(demo + '/login');
  for (const [nome, id] of [['Candidata aprovada sintética', 'demo-sem-vinculo'], ['Candidata recusada sintética', 'demo-acesso-recusado']]) {
    await page.getByRole('link', { name: 'Solicitar acesso', exact: true }).click();
    await page.getByLabel('Nome completo').fill(nome);
    await page.getByLabel('E-mail institucional').fill(id + '@hc.example');
    await page.getByLabel('Identificação funcional').fill(id);
    await page.getByLabel('Setor', { exact: true }).selectOption('setor-demo-a');
    await page.getByRole('button', { name: 'Enviar solicitação' }).click();
    await page.getByRole('status').filter({ hasText: 'Solicitação recebida' }).waitFor();
    await page.getByRole('link', { name: 'Voltar ao login' }).click();
  }
  await entrar(page, 'sem-vinculo', 'senha-demo', false);
  await entrar(page, 'coordenadora', 'coord123');
  await navegar(page, '/coordenacao/solicitacoes-de-acesso');
  const pedidoA = page.getByRole('article', { name: 'Candidata aprovada sintética' });
  await pedidoA.getByRole('button', { name: 'Revisar solicitação' }).click();
  await page.getByRole('button', { name: 'Confirmar aprovação' }).click();
  await page.getByRole('status').filter({ hasText: 'Solicitação aprovada.' }).waitFor();
  const pedidoB = page.getByRole('article', { name: 'Candidata recusada sintética' });
  await pedidoB.getByRole('button', { name: 'Revisar solicitação' }).click();
  await page.getByLabel('Motivo da decisão').fill('Recusa sintética para validação da jornada');
  await page.getByRole('button', { name: 'Confirmar recusa' }).click();
  await page.getByRole('status').filter({ hasText: 'Solicitação recusada.' }).waitFor();

  await navegar(page, '/coordenacao/equipe');
  const nova = page.getByRole('article', { name: 'Coordenadora convidada', exact: true });
  await nova.getByRole('button', { name: 'Desativar vínculo' }).click();
  await page.getByLabel('Motivo da alteração').fill('Afastamento sintético');
  await page.getByRole('button', { name: 'Confirmar desativação' }).click();
  await page.getByRole('status').filter({ hasText: 'Vínculo desativado.' }).waitFor();
  await sair(page);
  await entrar(page, 'sem-vinculo', 'senha-demo', false);
  await entrar(page, 'coordenadora', 'coord123');
  await navegar(page, '/coordenacao/equipe');
  await nova.getByRole('button', { name: 'Reativar vínculo' }).click();
  await page.getByLabel('Motivo da alteração').fill('Retorno sintético');
  await page.getByRole('button', { name: 'Confirmar reativação' }).click();
  await page.getByRole('status').filter({ hasText: 'Vínculo reativado.' }).waitFor();
  const antiga = page.getByRole('article', { name: 'Marcadora A', exact: true });
  await antiga.getByRole('button', { name: 'Desativar vínculo' }).click();
  await page.getByLabel('Motivo da alteração').fill('Redistribuição sintética');
  await page.getByRole('button', { name: 'Confirmar desativação' }).click();
  await antiga.getByRole('button', { name: 'Redistribuir 000134' }).click();
  await page.getByLabel('Nova responsável').selectOption('vinculo-demo-sem-vinculo');
  await page.getByLabel('Motivo da redistribuição').fill('Cobertura sintética');
  await page.getByRole('button', { name: 'Confirmar redistribuição' }).click();
  await page.getByRole('status').filter({ hasText: 'Solicitação redistribuída.' }).waitFor();

  const texto = 'Mensagem sintética da jornada integrada.\n\nSegunda linha de ensaio.';
  await navegar(page, '/coordenacao/preparos');
  await page.getByRole('button', { name: 'Configurar demo-tomografia' }).click();
  await page.getByLabel('Mensagem de preparo').fill(texto);
  await page.getByLabel('Fonte da orientação').fill('Exemplo sintético da revisão integrada');
  await page.getByLabel('Motivo da alteração').fill('Conferência integrada');
  await page.getByRole('button', { name: 'Salvar rascunho' }).click();
  for (const acao of ['Enviar para validação', 'Aplicar autorização sintética', 'Publicar versão']) {
    await page.getByRole('button', { name: acao, exact: true }).click();
    await page.getByLabel('Motivo da operação').fill('Confirmação sintética');
    await page.getByRole('button', { name: 'Confirmar operação', exact: true }).click();
  }
  await page.getByRole('status').filter({ hasText: 'Versão publicada.' }).waitFor();
  await abrirPrioridade(page);
  await simularSID(page);
  await publicar(page);

  await sair(page);
  await entrar(page, 'recusa-demo', 'recusa123', false);
  await entrar(page, 'marcadora01', 'marcadora123', false);
  await entrar(page, 'sem-vinculo', 'senha-demo');
  for (const caminho of ['/coordenacao/equipe', '/coordenacao/preparos', rota]) {
    await navegar(page, caminho);
    await page.waitForURL('**/acesso-negado');
  }
  await navegar(page, '/fila-marcacao');
  const linha = page.getByRole('row').filter({ has: page.getByRole('link', { name: /Ver detalhes do protocolo/ }) }).first();
  await linha.getByText('#000134', { exact: true }).waitFor();
  await linha.getByText('100/100', { exact: true }).waitFor();
  await linha.getByText('Coordenadora convidada', { exact: true }).waitFor();
  await linha.getByRole('link', { name: 'Ver detalhes do protocolo 000134' }).click();
  await page.getByRole('button', { name: 'Copiar preparo de Tomografia' }).click();
  assert.equal(await page.evaluate(() => window.textoCopiadoTeste),
    'CONTEÚDO DEMONSTRATIVO — IMPRÓPRIO PARA ENCAMINHAMENTO REAL\n\nPreparo do exame — Tomografia\n\n' + texto);
  await navegar(page, '/historico');
  await page.getByRole('row').filter({ hasText: '#000134' }).filter({ hasText: 'Status → Em análise' })
    .getByRole('cell', { name: 'Marcadora A', exact: true }).waitFor();
  await sair(page);
  await entrar(page, 'admin', 'admin');
  for (const caminho of ['/fila-marcacao', '/coordenacao/solicitacoes-de-acesso', '/coordenacao/equipe', '/coordenacao/preparos', rota]) {
    await navegar(page, caminho);
    await page.waitForURL('**/acesso-negado');
  }
}));
