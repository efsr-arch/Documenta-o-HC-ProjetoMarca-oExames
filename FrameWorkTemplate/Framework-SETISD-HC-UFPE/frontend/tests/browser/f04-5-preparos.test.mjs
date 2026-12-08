import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo, SIGEX_F044_BASE_URL: anterior, SIGEX_EVIDENCIAS: evidencias } = process.env;
assert.ok(base && demo && anterior);
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
const rota = '/coordenacao/preparos';
const texto = '  Linha sintética com acentuação.\n\n<b>Conteúdo literal</b>  ';
const mensagem = 'CONTEÚDO DEMONSTRATIVO — IMPRÓPRIO PARA ENCAMINHAMENTO REAL\n\nPreparo do exame — Tomografia\n\n' + texto;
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

async function entrar(page, usuario, senha) {
  await page.locator('#username').fill(usuario);
  await page.locator('#password').fill(senha);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForURL('**/visao-geral');
}

async function sair(page) {
  await page.evaluate(async () => {
    const { $pinia, $router } = document.querySelector('#app').__vue_app__.config.globalProperties;
    await $pinia._s.get('auth').logout($router);
  });
  await page.locator('#username').waitFor();
}

async function acao(page, rotulo) {
  await page.getByRole('button', { name: rotulo, exact: true }).click();
  await page.getByLabel('Motivo da operação').fill('Decisão sintética');
  await page.getByRole('button', { name: 'Confirmar operação', exact: true }).click();
}

for (const width of [1280, 390]) test('F04.5: edição, validação, cópia na F03, histórico e desativação em ' + width + ' px', () => comPagina(width, async page => {
  await page.goto(demo + '/login');
  await entrar(page, 'coordenadora', 'coord123');
  await navegar(page, '/coordenacao');
  await page.getByRole('link', { name: 'Preparos dos exames', exact: true }).click({ timeout: 4000 });
  await page.waitForURL('**' + rota);
  await page.getByLabel('Situação do preparo', { exact: true }).selectOption('sem_preparo');
  await page.getByText('DEMC3', { exact: false }).first().waitFor();
  assert.equal(await page.getByRole('button', { name: 'Configurar demo-tomografia' }).count(), 0);
  await page.getByLabel('Situação do preparo', { exact: true }).selectOption('');
  await page.getByLabel('Buscar por código ou nome').fill('tomografia');
  await page.getByRole('button', { name: 'Configurar demo-tomografia' }).click();
  await page.getByLabel('Mensagem de preparo').fill(texto);
  await page.getByLabel('Fonte da orientação').fill('Teste sintético da F04.5');
  await page.getByLabel('Motivo da alteração').fill('Verificar conteúdo literal');
  const previa = page.getByLabel('Prévia da mensagem');
  assert.equal(await previa.textContent(), mensagem);
  assert.equal(await previa.locator('b').count(), 0);
  await page.getByRole('button', { name: 'Testar cópia' }).click();
  assert.equal(await page.evaluate(() => window.textoCopiadoTeste), mensagem);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  if (evidencias) await page.screenshot({ path: evidencias + '/f045-editor-' + width + '.png', fullPage: true });
  await page.getByRole('button', { name: 'Salvar rascunho' }).click();
  await page.getByRole('status').filter({ hasText: 'Rascunho salvo.' }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Publicar versão', exact: true }).count(), 0);

  await navegar(page, '/solicitacoes/000134');
  await page.getByText('Exemplo local para verificar a cópia.', { exact: false }).waitFor();
  await navegar(page, rota);
  await page.getByRole('button', { name: 'Configurar demo-tomografia' }).click();
  await acao(page, 'Enviar para validação');
  await acao(page, 'Aplicar autorização sintética');
  await acao(page, 'Publicar versão');
  await page.getByRole('status').filter({ hasText: 'Versão publicada.' }).waitFor();
  await sair(page);
  await entrar(page, 'marcadora01', 'marcadora123');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await navegar(page, '/solicitacoes/000134');
  await page.getByRole('button', { name: 'Copiar preparo de Tomografia' }).click();
  await page.getByRole('status').filter({ hasText: 'Preparo copiado!' }).waitFor();
  assert.equal(await page.evaluate(() => window.textoCopiadoTeste), mensagem);
  const textoPublicado = page.getByText('<b>Conteúdo literal</b>', { exact: false });
  assert.equal(await textoPublicado.locator('b').count(), 0);
  if (evidencias) await page.screenshot({ path: evidencias + '/f045-f03-' + width + '.png', fullPage: true });
  await sair(page);
  await entrar(page, 'coordenadora', 'coord123');
  await navegar(page, rota);
  await page.getByRole('button', { name: 'Configurar demo-tomografia' }).click();
  await page.getByText('Histórico de versões', { exact: true }).click();
  await page.getByText('Versão 1 · Anterior', { exact: true }).waitFor();
  if (evidencias) await page.screenshot({ path: evidencias + '/f045-historico-' + width + '.png', fullPage: true });
  await acao(page, 'Desativar preparo');
  await navegar(page, '/solicitacoes/000134');
  await page.getByText('Nenhum preparo cadastrado para este exame.', { exact: true }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Copiar preparo de Tomografia' }).count(), 0);
}));

test('F04: importa um exame confirmado, cadastra outro manualmente e publica preparo para cópia', () => comPagina(1280, async page => {
  await page.goto(demo + '/login');
  await entrar(page, 'coordenadora', 'coord123');
  await navegar(page, '/entradas');
  const cabecalho = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
  const registro = '00123,Paciente sintético,,,,NOVO-EXAME,2026-10-23 09:00:00.000,Unidade teste,NEWAGHU,Exame inédito,,';
  await page.locator('input[type=file]').setInputFiles({ name: 'exame-confirmado.csv', mimeType: 'text/csv', buffer: Buffer.from(cabecalho + '\n' + registro) });
  await page.getByRole('button', { name: 'Confirmar importação' }).click();
  await page.getByRole('status').filter({ hasText: '1 solicitação' }).waitFor();
  await navegar(page, rota);
  await page.getByLabel('Buscar por código ou nome').fill('NEWAGHU');
  await page.getByText('Identificado em importação confirmada', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Configurar NEWAGHU' }).click();
  await page.getByLabel('Mensagem de preparo').fill('Mensagem literal informada pela equipe autorizada.');
  await page.getByLabel('Fonte da orientação').fill('Profissionais autorizadas do hospital');
  await page.getByLabel('Motivo da alteração').fill('Cadastro sintético de homologação');
  await page.getByRole('button', { name: 'Salvar rascunho' }).click();
  await acao(page, 'Enviar para validação');
  await acao(page, 'Aplicar autorização sintética');
  await acao(page, 'Publicar versão');
  await sair(page);
  await entrar(page, 'marcadora01', 'marcadora123');
  await navegar(page, '/solicitacoes/aghu-NOVO-EXAME');
  await page.getByRole('button', { name: 'Copiar preparo de Exame inédito' }).click();
  assert.match(await page.evaluate(() => window.textoCopiadoTeste), /Mensagem literal informada pela equipe autorizada/);
}));

test('F04.5: rota direta e variante institucional com cookie isolado do checkpoint anterior', () => comPagina(1280, async page => {
  await page.goto(demo + rota);
  await page.waitForURL(url => url.pathname === '/login');
  await entrar(page, 'admin', 'admin');
  await navegar(page, rota);
  await page.waitForURL('**/acesso-negado');
  await page.goto(base + '/login');
  await page.getByText('Lembrar de mim', { exact: true }).click();
  await entrar(page, 'admin', 'admin');
  await navegar(page, rota);
  await page.getByRole('status').filter({ hasText: 'A configuração institucional de preparos está indisponível' }).waitFor();
  assert.equal(await page.getByRole('button', { name: 'Salvar rascunho' }).count(), 0);
  const temRefresh = async origem => (await page.context().cookies(origem)).some(cookie => cookie.name === 'refresh_token');
  assert.equal(await temRefresh(base), true);
  assert.equal(await temRefresh(demo), false);
  assert.equal(await temRefresh(anterior), false);
}));
