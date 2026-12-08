import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo, SIGEX_F043_BASE_URL: f043, SIGEX_EVIDENCIAS: evidencias } = process.env;
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
const rota = '/coordenacao/equipe';
assert.ok(base && demo && f043, 'Informe SIGEX_BASE_URL, SIGEX_DEMO_URL e SIGEX_F043_BASE_URL.');
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM_PATH }); });
after(async () => browser?.close());

async function comPagina(width, executar) {
  const contexto = await browser.newContext({ viewport: { width, height: 900 } });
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
async function entrar(page, usuario, senha, aceita = true) {
  await page.locator('#username').fill(usuario);
  await page.locator('#password').fill(senha);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  if (aceita) {
    await page.waitForURL('**/visao-geral');
  } else {
    await page.getByRole('alert').filter({ hasText: /não foi possível autenticar/i }).waitFor();
    assert.equal(new URL(page.url()).pathname, '/login');
  }
}
async function sair(page) {
  await page.evaluate(async () => {
    const { $pinia, $router } = document.querySelector('#app').__vue_app__.config.globalProperties;
    await $pinia._s.get('auth').logout($router);
  });
  await page.locator('#username').waitFor();
}
async function equipe(page, peloLink = false) {
  await navegar(page, peloLink ? '/coordenacao' : rota);
  if (peloLink) await page.getByRole('link', { name: 'Equipe', exact: true }).click({ timeout: 4000 });
  await page.getByRole('heading', { name: 'Equipe', exact: true }).waitFor();
}
async function solicitar(page, nome, id) {
  await page.getByRole('link', { name: 'Solicitar acesso', exact: true }).click();
  await page.getByLabel('Nome completo').fill(nome);
  await page.getByLabel('E-mail institucional').fill(id + '@hc.example');
  await page.getByLabel('Identificação funcional').fill(id);
  await page.getByLabel('Setor', { exact: true }).selectOption('setor-demo-a');
  await page.getByRole('button', { name: 'Enviar solicitação' }).click();
  await page.getByRole('status').filter({ hasText: 'Solicitação recebida' }).waitFor();
  await page.getByRole('link', { name: 'Voltar ao login' }).click();
}

for (const width of [1280, 390]) test('F04.4: ciclo de vida, redistribuição e autoria em ' + width + ' px', () => comPagina(width, async page => {
  await page.goto(demo + '/login');
  await solicitar(page, 'Profissional sintética aprovada', 'demo-sem-vinculo');
  await solicitar(page, 'Profissional sintética recusada', 'demo-acesso-recusado');
  await entrar(page, 'coordenadora', 'coord123');
  await equipe(page, true);
  await page.getByRole('article', { name: 'Marcadora A', exact: true }).waitFor();
  await page.getByRole('article', { name: 'Marcadora B', exact: true }).waitFor();
  await page.getByRole('article', { name: 'Marcadora inativa', exact: true }).waitFor();
  assert.equal(await page.getByRole('article', { name: 'Marcadora C', exact: true }).count(), 0);
  await navegar(page, '/coordenacao/solicitacoes-de-acesso');
  const aprovada = page.getByRole('article', { name: 'Profissional sintética aprovada' });
  await aprovada.getByRole('button', { name: 'Revisar solicitação' }).click();
  await page.getByRole('button', { name: 'Confirmar aprovação' }).click();
  const recusada = page.getByRole('article', { name: 'Profissional sintética recusada' });
  await recusada.getByRole('button', { name: 'Revisar solicitação' }).click();
  await page.getByLabel('Motivo da decisão').fill('Recusa sintética');
  await page.getByRole('button', { name: 'Confirmar recusa' }).click();
  await equipe(page);
  const busca = page.getByLabel('Buscar por nome, usuário, e-mail ou identificação');
  await busca.fill('recusa-demo');
  await page.getByText('Nenhuma marcadora corresponde aos filtros.').waitFor();
  await busca.fill('SEM-VINCULO');
  const nova = page.getByRole('article', { name: 'Coordenadora convidada', exact: true });
  await nova.getByText('Ingresso', { exact: true }).waitFor();
  await nova.getByRole('button', { name: 'Desativar vínculo' }).click();
  await page.getByLabel('Motivo da alteração').fill('Afastamento sintético');
  await page.getByRole('button', { name: 'Confirmar desativação' }).click();
  await page.getByRole('status').filter({ hasText: 'Vínculo desativado' }).waitFor({ timeout: 5000 });
  await sair(page);
  await entrar(page, 'sem-vinculo', 'senha-demo', false);
  await entrar(page, 'coordenadora', 'coord123');
  await equipe(page);
  const filtro = page.getByLabel('Situação', { exact: true });
  await filtro.selectOption('inativa');
  await nova.getByRole('button', { name: 'Reativar vínculo' }).click();
  await page.getByLabel('Motivo da alteração').fill('Retorno sintético');
  await page.getByRole('button', { name: 'Confirmar reativação' }).click();
  await page.getByRole('status').filter({ hasText: 'Vínculo reativado' }).waitFor();
  await filtro.selectOption('');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  if (evidencias) await page.screenshot({ path: evidencias + '/equipe-' + width + '.png', fullPage: true });

  const antiga = page.getByRole('article', { name: 'Marcadora A', exact: true });
  await antiga.getByRole('button', { name: 'Desativar vínculo' }).click();
  await antiga.getByText(/000134.*Tomografia/).waitFor();
  if (evidencias) await page.screenshot({ path: evidencias + '/desativacao-' + width + '.png', fullPage: true });
  await page.getByLabel('Motivo da alteração').fill('Saída sintética do setor');
  await page.getByRole('button', { name: 'Confirmar desativação' }).click();
  await antiga.getByRole('button', { name: 'Redistribuir 000134' }).click();
  const destino = page.getByLabel('Nova responsável');
  assert.deepEqual(await destino.locator('option').evaluateAll(opcoes => opcoes.map(opcao => opcao.value)),
    ['', 'vinculo-demo-marcadora-b', 'vinculo-demo-sem-vinculo']);
  await destino.selectOption('vinculo-demo-marcadora-b');
  await page.getByLabel('Motivo da redistribuição').fill('Continuidade do atendimento sintético');
  await page.getByRole('button', { name: 'Confirmar redistribuição' }).click();
  await page.getByRole('status').filter({ hasText: 'Solicitação redistribuída' }).waitFor();
  await page.getByText('Histórico de redistribuições', { exact: true }).click();
  await page.getByText('Continuidade do atendimento sintético', { exact: true }).waitFor();
  if (evidencias) await page.screenshot({ path: evidencias + '/redistribuicao-' + width + '.png', fullPage: true });
  await navegar(page, '/solicitacoes/000134');
  await page.getByText('Marcadora B', { exact: true }).waitFor();
  await navegar(page, '/historico');
  const eventoHistorico = page.getByRole('row').filter({ hasText: '#000134' }).filter({ hasText: 'Status → Em análise' });
  await eventoHistorico.getByRole('cell', { name: 'Marcadora A', exact: true }).waitFor();
  assert.equal(await page.getByText('Coordenadora convidada', { exact: true }).count(), 0);
  await sair(page);
  await entrar(page, 'marcadora01', 'marcadora123', false);
  await entrar(page, 'sem-vinculo', 'senha-demo');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
}));

test('F04.4: acesso direto exige sessão, bloqueia SETISD demo e indica indisponibilidade institucional', () => comPagina(1280, async page => {
  await page.goto(demo + rota);
  await page.waitForURL(url => url.pathname === '/login');
  await entrar(page, 'admin', 'admin');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await page.goto(base + '/login');
  await entrar(page, 'admin', 'admin');
  await equipe(page);
  await page.getByRole('status').filter({ hasText: /gestão institucional da equipe está indisponível/i }).waitFor();
  assert.equal(await page.getByRole('article').count(), 0);
}));

test('F04.4: sessão institucional lembrada fica fora do escopo da demo e da homologação anterior', () => comPagina(1280, async page => {
  await page.goto(base + '/login');
  await page.getByText('Lembrar de mim', { exact: true }).click();
  await entrar(page, 'admin', 'admin');
  const temRefresh = async origem => (await page.context().cookies(origem)).some(cookie => cookie.name === 'refresh_token');
  assert.equal(await temRefresh(base), true);
  assert.equal(await temRefresh(demo), false);
  assert.equal(await temRefresh(f043), false);
}));
