import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo, SIGEX_EVIDENCIAS: evidencias } = process.env;
assert.ok(base && demo, 'Informe SIGEX_BASE_URL e SIGEX_DEMO_URL.');
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
const rota = '/coordenacao/solicitacoes-de-acesso';
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM_PATH }); });
after(async () => browser?.close());

async function emPagina(width, executar) {
  const contexto = await browser.newContext({ viewport: { width, height: 900 }, timezoneId: 'UTC' });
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

async function autenticar(page, usuario, senha) {
  await page.locator('#username').fill(usuario);
  await page.locator('#password').fill(senha);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
}

async function negarLogin(page, usuario, senha) {
  await autenticar(page, usuario, senha);
  await page.getByRole('alert').filter({ hasText: /não foi possível autenticar/i }).waitFor();
  assert.equal(new URL(page.url()).pathname, '/login');
}

async function sair(page) {
  await page.evaluate(async () => {
    const { $pinia, $router } = document.querySelector('#app').__vue_app__.config.globalProperties;
    await $pinia._s.get('auth').logout($router);
  });
  await page.locator('#username').waitFor();
}

async function solicitar(page, nome, id, setor) {
  await page.getByRole('link', { name: 'Solicitar acesso', exact: true }).click();
  await page.getByLabel('Nome completo').fill(nome);
  await page.getByLabel('E-mail institucional').fill(id + '@hc.example');
  await page.getByLabel('Identificação funcional').fill(id);
  await page.getByLabel('Setor', { exact: true }).selectOption(setor);
  await page.getByRole('button', { name: 'Enviar solicitação' }).click();
  const confirmacao = page.getByRole('status').filter({ hasText: /solicitação recebida/i });
  await confirmacao.waitFor();
  const mensagem = await confirmacao.innerText();
  await page.getByRole('link', { name: 'Voltar ao login' }).click();
  return mensagem;
}

for (const width of [1280, 390]) {
  test('F04.3: fluxo de decisão e autenticação na mesma SPA em ' + width + ' px', () => emPagina(width, async page => {
    await page.goto(demo + '/login');
    const setorA = 'setor-demo-a';
    const nome = 'Profissional Sintética A';
    const nomeRecusa = 'Profissional Sintética Recusa';
    await negarLogin(page, 'sem-vinculo', 'senha-demo');
    const confirmacao = await solicitar(page, nome, 'demo-sem-vinculo', setorA);
    assert.equal(await solicitar(page, nome, 'demo-sem-vinculo', setorA), confirmacao);
    assert.equal(await solicitar(page, 'Identidade vinculada', 'demo-marcadora', setorA), confirmacao);
    await solicitar(page, nomeRecusa, 'demo-acesso-recusado', setorA);
    await solicitar(page, 'Solicitante de outro setor', 'outra-sintetica', 'setor-demo-b');
    await negarLogin(page, 'sem-vinculo', 'senha-demo');

    await autenticar(page, 'coordenadora', 'coord123');
    await page.waitForURL('**/visao-geral');
    await navegar(page, '/coordenacao');
    await page.getByRole('link', { name: 'Solicitações de acesso' }).click({ timeout: 4000 });
    await page.waitForURL(url => url.pathname === rota);
    const contagem = page.getByRole('status').filter({ hasText: '2 solicitações pendentes' });
    await contagem.waitFor();
    assert.equal(await page.getByText('Solicitante de outro setor').count(), 0);
    assert.equal(await page.getByText('Identidade vinculada').count(), 0);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (evidencias) await page.screenshot({ path: evidencias + '/f043-lista-' + width + '.png', fullPage: true });

    const busca = page.getByLabel('Buscar por nome, identificação ou e-mail');
    await busca.fill('inexistente');
    await page.getByText('Nenhuma solicitação corresponde aos filtros.').waitFor();
    await busca.fill('DEMO-SEM-VINCULO@HC.EXAMPLE');
    const solicitacao = page.getByRole('article', { name: nome, exact: true });
    const quando = solicitacao.locator('time');
    const esperado = new Intl.DateTimeFormat('pt-BR', {
      dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife',
    }).format(new Date(await quando.getAttribute('datetime')));
    assert.equal(await quando.innerText(), esperado);
    await solicitacao.getByRole('button', { name: 'Revisar solicitação' }).click();
    await page.getByRole('heading', { name: 'Conferir solicitação' }).waitFor();
    if (evidencias) await page.screenshot({ path: evidencias + '/f043-confirmacao-' + width + '.png', fullPage: true });
    await page.getByRole('button', { name: 'Confirmar aprovação' }).click();
    await page.getByRole('status').filter({ hasText: 'Solicitação aprovada.' }).waitFor();
    await page.getByLabel('Situação', { exact: true }).selectOption('aprovado');
    await solicitacao.getByText('Aprovada', { exact: true }).waitFor();
    assert.equal(await solicitacao.getByRole('button', { name: 'Revisar solicitação' }).count(), 0);

    await busca.fill('');
    await page.getByLabel('Situação', { exact: true }).selectOption('pendente');
    await page.getByRole('article', { name: nomeRecusa }).getByRole('button', { name: 'Revisar solicitação' }).click();
    await page.getByRole('button', { name: 'Confirmar recusa' }).click();
    await page.getByRole('alert').filter({ hasText: 'Informe o motivo da recusa.' }).waitFor();
    await page.getByLabel('Motivo da decisão').fill('Recusa sintética de homologação.');
    await page.getByRole('button', { name: 'Confirmar recusa' }).click();
    await page.getByRole('status').filter({ hasText: 'Solicitação recusada.' }).waitFor();
    await page.getByLabel('Situação', { exact: true }).selectOption('recusado');
    await page.getByText('Recusa sintética de homologação.', { exact: true }).waitFor();
    await page.getByText('Coordenadora A', { exact: true }).last().waitFor();
    await page.getByRole('status').filter({ hasText: '0 solicitações pendentes' }).waitFor();
    assert.equal(await page.getByRole('button', { name: 'Revisar solicitação' }).count(), 0);
    if (evidencias) await page.screenshot({ path: evidencias + '/f043-recusa-' + width + '.png', fullPage: true });

    await sair(page);
    assert.equal(await solicitar(page, nome, 'demo-sem-vinculo', setorA), confirmacao);
    await negarLogin(page, 'recusa-demo', 'recusa123');
    await autenticar(page, 'sem-vinculo', 'senha-demo');
    await page.waitForURL('**/visao-geral');
    assert.deepEqual(await page.evaluate(() => document.querySelector('#app').__vue_app__
      .config.globalProperties.$pinia._s.get('auth').sessaoSigex), {
      identidadeId: 'demo-sem-vinculo', perfil: 'marcadora', setorId: setorA,
      ativo: true, modo: 'demonstracao',
    });
    await navegar(page, rota);
    await page.waitForURL('**/acesso-negado');
  }));
}

test('F04.3: rota direta exige sessão e capacidade demonstrativa de decisão', () => emPagina(1280, async page => {
  await page.goto(demo + rota);
  await page.waitForURL(url => url.pathname === '/login');
  await autenticar(page, 'admin', 'admin');
  await page.waitForURL('**/visao-geral');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await page.goto(base + rota);
  await page.waitForURL(url => url.pathname === '/login');
  await autenticar(page, 'admin', 'admin');
  await page.waitForURL('**/visao-geral');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  assert.equal(await page.getByRole('heading', { name: 'Solicitações de acesso' }).count(), 0);
}));
