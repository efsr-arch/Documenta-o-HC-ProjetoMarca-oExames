import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo, SIGEX_PLAYWRIGHT_MODULE, SIGEX_CHROMIUM_PATH } = process.env;
assert.ok(base && demo, 'Informe SIGEX_BASE_URL e SIGEX_DEMO_URL');
const { chromium } = await import(SIGEX_PLAYWRIGHT_MODULE || 'playwright');

let browser;
before(async () => {
  browser = await chromium.launch({ executablePath: SIGEX_CHROMIUM_PATH });
});
after(async () => browser?.close());

async function withPage(run) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  try {
    await run(await context.newPage());
  } finally {
    await context.close();
  }
}

async function open(page, origin, path) {
  const response = await page.goto(new URL(path, origin).href);
  assert.equal(response?.status(), 200, 'A SPA precisa responder à navegação');
}

async function loginInstitucionalMock(page) {
  await open(page, base, '/login');
  await page.locator('#username').fill('admin');
  await page.locator('#password').fill('admin');
  const autenticacao = page.waitForResponse(response =>
    new URL(response.url()).pathname === '/api/login' && response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  assert.equal((await autenticacao).status(), 200, 'O login do framework deve continuar funcionando');
  await page.waitForURL(url => url.pathname !== '/login');
}

const credenciaisDemo = {
  'demo-marcadora': ['marcadora01', 'marcadora123'],
  'demo-coordenadora': ['coordenadora', 'coord123'],
  'demo-setisd': ['admin', 'admin'],
  'demo-marcadora-b': ['marcadora02', 'marcadora123'],
  'demo-marcadora-c': ['marcadora03', 'marcadora123'],
  'demo-inativa': ['inativa', 'senha-demo'],
  'demo-sem-vinculo': ['sem-vinculo', 'senha-demo'],
};

async function escolherIdentidadeNaTela(page, id) {
  const [usuario, senha] = credenciaisDemo[id];
  await page.locator('#username').fill(usuario);
  await page.locator('#password').fill(senha);
  await page.locator('form button[type=submit]').click();
}

async function loginDemo(page, identidadeId) {
  await open(page, demo, '/login');
  await page.locator('#username').waitFor();
  assert.equal(await page.getByLabel('Identidade demonstrativa', { exact: true }).count(), 0,
    'A pessoa não deve escolher uma identidade ou perfil');
  await escolherIdentidadeNaTela(page, identidadeId);
  await page.getByRole('navigation').first().waitFor();
  const esperada = {
    'demo-marcadora': ['marcadora', 'setor-demo-a'],
    'demo-marcadora-b': ['marcadora', 'setor-demo-a'],
    'demo-marcadora-c': ['marcadora', 'setor-demo-b'],
    'demo-coordenadora': ['coordenadora', 'setor-demo-a'],
    'demo-setisd': ['administrador', null],
  }[identidadeId];
  if (esperada) {
    assert.deepEqual(await page.evaluate(() => {
      const pinia = document.getElementById('app').__vue_app__.config.globalProperties.$pinia;
      const sessao = pinia._s.get('auth').sessaoSigex;
      return [sessao.perfil, sessao.setorId];
    }), esperada, 'O perfil e o setor devem decorrer do vínculo da identidade autenticada.');
  }
}

async function menuPrincipal(page) {
  return page.locator('aside nav a[href]').evaluateAll(links => links.map(link => link.pathname));
}

const rotasOperacionais = ['/fila-marcacao', '/fila-espera', '/entradas', '/historico'];

test('sessão ausente segue redirecionando o acesso direto da fila para o login', () => withPage(async page => {
  await open(page, base, '/fila-marcacao');
  await page.locator('#username').waitFor();
  assert.equal(new URL(page.url()).pathname, '/login');
}));

test('a entrada de demonstração está ausente no login institucional', () => withPage(async page => {
  await open(page, base, '/login');
  await page.locator('#username').waitFor();
  assert.equal(await page.getByLabel('Identidade demonstrativa', { exact: true }).count(), 0);
}));

test('a entrada demonstrativa usa os campos originais de usuário e senha', () => withPage(async page => {
  await open(page, demo, '/login');
  await page.locator('#username').waitFor();
  assert.equal(await page.locator('#username').count(), 1);
  assert.equal(await page.locator('#password').count(), 1);
  assert.equal(await page.getByLabel('Identidade demonstrativa', { exact: true }).count(), 0);
  assert.equal(await page.getByRole('link', { name: 'Solicitar acesso', exact: true }).count(), 1);
  if (process.env.SIGEX_EVIDENCIAS) {
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 844 });
      await page.screenshot({ path: process.env.SIGEX_EVIDENCIAS + '/login-' + width + '.png' });
    }
  }
}));

test('a variante institucional não publica credenciais sintéticas nos ativos web', () => withPage(async page => {
  const response = await page.goto(new URL('/login', base).href);
  assert.ok(response);
  const html = await response.text();
  const ativos = [...html.matchAll(/(?:src|href)="(\/assets\/[^\"]+\.js)"/g)].map(item => item[1]);
  const conteudos = await Promise.all(ativos.map(async ativo => {
    const recurso = await page.request.get(new URL(ativo, base).href);
    assert.equal(recurso.status(), 200);
    return recurso.text();
  }));
  const bundle = conteudos.join('\n');
  assert.equal(bundle.includes('marcadora123'), false);
  assert.equal(bundle.includes('coord123'), false);
}));

test('credenciais inválidas recebem resposta neutra e não criam sessão', () => withPage(async page => {
  await open(page, demo, '/login');
  await page.locator('#username').fill('marcadora01');
  await page.locator('#password').fill('senha-incorreta');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.getByRole('alert').filter({ hasText: 'Não foi possível autenticar com os dados informados.' }).waitFor();
  assert.equal(new URL(page.url()).pathname, '/login');
  assert.equal(await page.getByRole('navigation').count(), 0);
  assert.equal(await page.evaluate(() => document.getElementById('app').__vue_app__
    .config.globalProperties.$pinia._s.get('auth').isAuthenticated), false);
}));

test('login institucional identifica a usuária mock e preserva a sessão do framework', () => withPage(async page => {
  await loginInstitucionalMock(page);
  const resposta = await page.evaluate(async () => {
    const token = localStorage.getItem('accessToken') || sessionStorage.getItem('accessToken');
    const response = await fetch('/api/users/me', { headers: { Authorization: 'Bearer ' + token } });
    return { status: response.status, usuario: (await response.json()).username };
  });
  assert.deepEqual(resposta, { status: 200, usuario: 'admin' });
}));

test('grupo técnico institucional não expõe links de operação ou gestão clínica no menu', () => withPage(async page => {
  await loginInstitucionalMock(page);
  const menu = await menuPrincipal(page);
  assert.deepEqual(menu.filter(path => [...rotasOperacionais, '/coordenacao', '/relatorios'].includes(path)), []);
}));

test('grupo técnico institucional não abre diretamente fila ou detalhe de paciente sintético', () => withPage(async page => {
  await loginInstitucionalMock(page);
  const acessosIndevidos = [];
  for (const path of ['/fila-marcacao', '/solicitacoes/000134']) {
    await open(page, base, path);
    await page.locator('#app').waitFor();
    const painel = page.getByText('Acompanhamento do exame', { exact: true });
    try {
      await painel.waitFor({ state: 'visible', timeout: 1200 });
      acessosIndevidos.push(path);
    } catch (error) {
      if (error.name !== 'TimeoutError') throw error;
    }
    // A fila pode conter dados identificáveis mesmo sem um detalhe selecionado.
    if ((await page.getByText('Paciente 001', { exact: true }).count()) > 0 && !acessosIndevidos.includes(path)) {
      acessosIndevidos.push(path);
    }
  }
  assert.deepEqual(acessosIndevidos, [], 'O vínculo técnico não deve expor a fila ou o prontuário');
}));

test('marcadora demonstrativa recebe menu operacional e bloqueio de gestão por URL', () => withPage(async page => {
  await loginDemo(page, 'demo-marcadora');
  const menu = await menuPrincipal(page);
  assert.ok(rotasOperacionais.every(path => menu.includes(path)));
  assert.ok(!menu.includes('/coordenacao') && !menu.includes('/relatorios'));
  await navegarPelaSpa(page, '/coordenacao');
  assert.notEqual(new URL(page.url()).pathname, '/coordenacao');
}));

test('coordenadora demonstrativa recebe fila, área exclusiva e relatórios gerenciais', () => withPage(async page => {
  await loginDemo(page, 'demo-coordenadora');
  const menu = await menuPrincipal(page);
  assert.ok(menu.includes('/coordenacao') && menu.includes('/relatorios') && menu.includes('/fila-marcacao'));
  await page.locator('aside nav a[href="/coordenacao"]').click();
  await page.waitForURL(url => url.pathname === '/coordenacao');
}));

test('SETISD demonstrativo recebe administração e agregados sem visualizar pacientes', () => withPage(async page => {
  const requisicoesInstitucionais = [];
  page.on('request', request => {
    if (new URL(request.url()).pathname.startsWith('/api/')) requisicoesInstitucionais.push(request.headers().authorization);
  });
  await loginDemo(page, 'demo-setisd');
  const menu = await menuPrincipal(page);
  assert.ok(menu.includes('/administracao') && menu.includes('/visao-geral'));
  assert.ok(rotasOperacionais.every(path => !menu.includes(path)));
  assert.ok(!menu.includes('/coordenacao') && !menu.includes('/relatorios'));
  assert.equal(await page.getByText('Paciente 001', { exact: true }).count(), 0);
  assert.deepEqual(requisicoesInstitucionais.filter(Boolean), [], 'A sessão sintética não envia JWT');
}));

async function encerrarSessao(page) {
  await page.getByRole('button', { name: 'Menu do perfil de usuário' }).click();
  await page.getByRole('link', { name: 'Sair da Sessão' }).click();
  await page.waitForURL(url => url.pathname === '/login');
}

async function navegarPelaSpa(page, path) {
  await page.evaluate(async destino => {
    const app = document.getElementById('app').__vue_app__;
    await app.config.globalProperties.$router.push(destino);
  }, path);
}

test('vínculo inativo e identidade sem vínculo ficam no login com feedback', () => withPage(async page => {
  await open(page, demo, '/login');
  for (const id of ['demo-inativa', 'demo-sem-vinculo']) {
    await escolherIdentidadeNaTela(page, id);
    await page.getByRole('alert').filter({ hasText: /não foi possível autenticar/i }).waitFor();
    assert.equal(new URL(page.url()).pathname, '/login');
    assert.equal((await menuPrincipal(page)).length, 0);
  }
}));

test('setor B não recebe registros do setor A e o logout fecha o escopo anterior', () => withPage(async page => {
  await loginDemo(page, 'demo-marcadora');
  await navegarPelaSpa(page, '/solicitacoes/000134');
  await page.getByText('Paciente 001', { exact: true }).waitFor();
  await encerrarSessao(page);

  await navegarPelaSpa(page, '/solicitacoes/000134');
  assert.equal(new URL(page.url()).pathname, '/login');
  assert.equal(await page.getByText('Paciente 001', { exact: true }).count(), 0);

  await escolherIdentidadeNaTela(page, 'demo-marcadora-c');
  await page.getByRole('navigation').first().waitFor();
  await navegarPelaSpa(page, '/solicitacoes/000134');
  await page.getByRole('heading', { name: 'Solicitação não encontrada' }).waitFor();
  assert.equal(await page.getByText('Paciente 001', { exact: true }).count(), 0);
  await navegarPelaSpa(page, '/relatorios');
  await page.getByRole('heading', { name: 'Acesso negado' }).waitFor();
}));

test('Marcadora B autentica individualmente e integra a equipe do setor A', () => withPage(async page => {
  await open(page, demo, '/login');
  await escolherIdentidadeNaTela(page, 'demo-marcadora-b');
  await page.getByRole('navigation').first().waitFor();
  assert.deepEqual(await page.evaluate(() => {
    const pinia = document.getElementById('app').__vue_app__.config.globalProperties.$pinia;
    const sessao = pinia._s.get('auth').sessaoSigex;
    return [sessao.identidadeId, sessao.perfil, sessao.setorId];
  }), ['demo-marcadora-b', 'marcadora', 'setor-demo-a']);
  await navegarPelaSpa(page, '/solicitacoes/000134');
  await page.getByText('Paciente 001', { exact: true }).waitFor();
}));

test('o SETISD provisiona somente coordenadora no setor selecionado e não acessa detalhe de paciente', () => withPage(async page => {
  await loginDemo(page, 'demo-setisd');
  await page.getByRole('heading', { name: 'Indicadores agregados' }).waitFor();
  await navegarPelaSpa(page, '/solicitacoes/000134');
  await page.getByRole('heading', { name: 'Acesso negado' }).waitFor();
  await navegarPelaSpa(page, '/exemplo');
  await page.getByRole('heading', { name: 'Acesso negado' }).waitFor();
  await page.locator('aside nav a[href="/administracao"]').click();
  await page.getByLabel('Identidade sem vínculo').selectOption('demo-sem-vinculo');
  await page.getByLabel('Setor autorizado').selectOption('setor-demo-b');
  await page.getByRole('button', { name: 'Conceder vínculo' }).click();
  await page.getByRole('status').filter({ hasText: 'Vínculo demonstrativo de coordenadora concedido.' }).waitFor();
  assert.equal(await page.getByText('Paciente 001', { exact: true }).count(), 0);
  await encerrarSessao(page);

  await escolherIdentidadeNaTela(page, 'demo-sem-vinculo');
  await page.locator('aside nav a[href="/coordenacao"]').click();
  await page.getByRole('heading', { name: 'Setor sintético B' }).waitFor();
  await navegarPelaSpa(page, '/administracao');
  await page.getByRole('heading', { name: 'Acesso negado' }).waitFor();
}));

test('login institucional ignora parâmetros locais de demonstração e descarta token inválido', () => withPage(async page => {
  await page.addInitScript(() => {
    localStorage.setItem('accessToken', 'token-de-teste-invalido');
    localStorage.setItem('VITE_SIGEX_DEMO', '1');
    sessionStorage.setItem('VITE_SIGEX_DEMO', '1');
  });

  await open(page, base, '/fila-marcacao?VITE_SIGEX_DEMO=1#demo-setisd');
  await page.locator('#username').waitFor();
  assert.equal(new URL(page.url()).pathname, '/login');
  assert.equal(await page.getByLabel('Identidade demonstrativa', { exact: true }).count(), 0);
  assert.equal(await page.evaluate(() => localStorage.getItem('accessToken')), null);
  assert.equal(await page.getByText('Paciente 001', { exact: true }).count(), 0);
}));

test('logout descarta prévia pendente sem transferi-la ao próximo perfil', () => withPage(async page => {
  await loginDemo(page, 'demo-marcadora');
  await navegarPelaSpa(page, '/entradas');
  const cabecalho = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
  const registro = '00123,Paciente de teste,,,,TESTPREVIA,2026-10-23 09:00:00.000,Unidade teste,DEMA1,Exame teste,,';
  await page.locator('input[type=file]').setInputFiles({
    name: 'previa-sintetica.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(cabecalho + '\n' + registro),
  });
  await page.getByRole('heading', { name: 'Pré-visualização do CSV' }).waitFor();
  await encerrarSessao(page);
  await escolherIdentidadeNaTela(page, 'demo-coordenadora');
  await page.locator('aside nav a[href="/entradas"]').click();
  await page.locator('input[type=file]').waitFor({ state: 'attached' });
  assert.equal(await page.getByRole('heading', { name: 'Pré-visualização do CSV' }).count(), 0);
  assert.equal(await page.getByText('previa-sintetica.csv', { exact: true }).count(), 0);
}));
