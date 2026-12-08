import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { setTimeout as aguardar } from 'node:timers/promises';

const { SIGEX_BASE_URL: base, SIGEX_F03_URL: f03, SIGEX_DEMO_URL: demo, SIGEX_AMBIENTE_ISOLADO_URL: isolado = base } = process.env;
assert.ok(base && f03 && demo && isolado, 'Informe SIGEX_BASE_URL, SIGEX_F03_URL e SIGEX_DEMO_URL.');
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
let browser;
before(async () => {
  browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM_PATH });
});
after(async () => browser?.close());

async function emContexto(run) {
  const context = await browser.newContext();
  try {
    await run(await context.newPage(), context);
  } finally {
    await context.close();
  }
}

for (const [nome, identidade, esperadas, tecnica, login] of [
  ['troca de identidade', { username: 'usuaria-ficticia', groups: [] }, 0, false, true],
  ['perda de grupos', { username: 'admin-ficticio', groups: [] }, 0, false, false],
  ['resposta incompleta', { username: 'admin-ficticio' }, 0, false, true],
  ['mesmo principal e grupo autorizado', { username: 'admin-ficticio', groups: ['GLO-SEC-HCPE-SETISD', 'GRUPO-SINTETICO'] }, 2, true, false],
]) test('R1: ' + nome, () => emContexto(async page => {
  let consultasRepetidas = 0;
  let renovacoes = 0;
  let identidadesRenovadas = 0;
  await page.addInitScript(() => localStorage.setItem('accessToken', 'sessao-a-ficticia'));
  await page.route('**/api/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const sessaoA = request.headers().authorization === 'Bearer sessao-a-ficticia';
    if (path === '/api/users/me') {
      if (!sessaoA) identidadesRenovadas++;
      return route.fulfill({ json: sessaoA
        ? { username: 'admin-ficticio', groups: ['GLO-SEC-HCPE-SETISD'] }
        : identidade });
    }
    if (path === '/api/token/refresh') {
      renovacoes++;
      await aguardar(180);
      return route.fulfill({ json: { access_token: 'sessao-b-ficticia' } });
    }
    if (path.startsWith('/api/admin/ad-user-search/')) {
      if (!sessaoA) consultasRepetidas++;
      return route.fulfill({ status: sessaoA ? 401 : 403, json: { detail: 'Resposta sintética de teste.' } });
    }
    return route.fulfill({ json: {} });
  });
  await page.goto(base + '/configuracoes');
  await page.getByRole('button', { name: 'Incluir Usuário', exact: true }).click();
  await page.getByPlaceholder('Ex: joao.silva').fill('identidade-de-teste');
  const campo = page.getByPlaceholder('Ex: joao.silva');
  await campo.evaluate(el => {
    for (let i = 0; i < 2; i++) el.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', bubbles: true }));
  });
  await page.waitForFunction(() =>
    location.pathname === '/login'
    || location.pathname === '/acesso-negado'
    || document.body.innerText.includes('Resposta sintética de teste.'),
  );

  assert.deepEqual({
    consultasRepetidas, renovacoes, identidadesRenovadas,
    login: new URL(page.url()).pathname === '/login',
    areaTecnicaVisivel: await page.locator('#app').getByRole('button', { name: 'Incluir Usuário', exact: true }).isVisible(),
  }, {
    consultasRepetidas: esperadas, renovacoes: 1, identidadesRenovadas: 1, login,
    areaTecnicaVisivel: tecnica,
  });
}));

test('R2: o login público apresenta uma interface recuperável com restauração de sessão pendente', () => emContexto(async page => {
  let terminou = false;
  await page.route('**/api/token/refresh', async route => {
    await aguardar(1800);
    await route.fulfill({ status: 401, json: { detail: 'Sem sessão lembrada no teste.' } });
    terminou = true;
  });
  await page.goto(base + '/login');
  await aguardar(1000);
  assert.equal(terminou, false, 'A resposta simulada deve continuar pendente durante a observação');
  assert.equal(await page.locator('#username').isVisible(), true, 'O formulário público deve ser apresentado enquanto a restauração aguarda');
}));

test('R3: os ambientes de homologação isolam a sessão lembrada', () => emContexto(async (page, context) => {
  await page.goto(f03 + '/login');
  await page.locator('#username').fill('admin');
  await page.locator('#password').fill('admin');
  await page.getByText('Lembrar de mim', { exact: true }).click();
  await page.locator('form button[type=submit]').click();
  await page.waitForURL(url => url.pathname === '/visao-geral');
  const temCookieLembrado = async url => (await context.cookies(url)).some(cookie => cookie.name === 'refresh_token');
  assert.equal(await temCookieLembrado(f03), true, 'O login mock deve estabelecer o cookie lembrado');
  assert.equal(await temCookieLembrado(isolado), false, 'O cookie da F03 não entra no escopo institucional');
  if (demo) assert.equal(await temCookieLembrado(demo), false, 'O cookie da F03 não entra no escopo demonstrativo');
}));

for (const modo of ['sucesso', 'falha', 'sem resposta', 'resposta obsoleta']) {
  test('R2: restauração com ' + modo, () => emContexto(async page => {
    let liberar;
    const pendente = new Promise(resolve => { liberar = resolve; });
    await page.route('**/api/token/refresh', async route => {
      if (modo === 'falha') return route.abort();
      if (modo !== 'sucesso') await pendente;
      await route.fulfill({ json: { access_token: 'restaurado-ficticio' } }).catch(() => {});
    });
    await page.route('**/api/users/me', route => route.fulfill({ json: {
      username: 'admin-ficticio', groups: ['GLO-SEC-HCPE-SETISD'],
    } }));
    await page.route('**/api/login', route => route.fulfill({ json: { access_token: 'novo-ficticio' } }));
    try {
      await page.goto(base + (modo === 'resposta obsoleta' ? '/login' : '/configuracoes'));
      if (modo === 'sucesso') {
        await page.getByRole('button', { name: 'Incluir Usuário', exact: true }).waitFor({ timeout: 3000 });
        return;
      }
      const limite = modo === 'sem resposta' ? 6500 : 1800;
      await page.locator('#username').waitFor({ timeout: limite });
      assert.equal(await page.getByRole('button', { name: 'Incluir Usuário', exact: true }).count(), 0);
      if (modo !== 'resposta obsoleta') await page.getByRole('status').filter({hasText: /restaurar/}).waitFor();
      await page.locator('#username').fill('admin-ficticio');
      await page.locator('#password').fill('senha-ficticia');
      await page.locator('form button[type=submit]').click();
      await page.waitForURL(url => url.pathname === '/visao-geral');
      liberar();
      await aguardar(150);
      assert.equal(await page.evaluate(() => localStorage.getItem('accessToken')), 'novo-ficticio');
    } finally {
      liberar();
    }
  }));
}

test('R2: token salvo expirado usa a sessão lembrada dentro do mesmo prazo', () => emContexto(async page => {
  let renovacoes = 0;
  await page.addInitScript(() => localStorage.setItem('accessToken', 'expirado-ficticio'));
  await page.route('**/api/users/me', route => route.request().headers().authorization === 'Bearer expirado-ficticio'
    ? route.fulfill({ status: 401, json: { detail: 'Expirado no teste.' } })
    : route.fulfill({ json: { username: 'admin-ficticio', groups: ['GLO-SEC-HCPE-SETISD'] } }));
  await page.route('**/api/token/refresh', route => {
    renovacoes++;
    return route.fulfill({ json: { access_token: 'restaurado-ficticio' } });
  });
  await page.goto(base + '/configuracoes');
  await page.getByRole('button', { name: 'Incluir Usuário', exact: true }).waitFor({ timeout: 3000 });
  assert.equal(renovacoes, 1);
}));

test('a sessão demonstrativa ignora token institucional e não consulta endpoints de autenticação', () => emContexto(async page => {
  const consultas = [];
  await page.addInitScript(() => localStorage.setItem('accessToken', 'token-institucional-sintetico'));
  await page.route('**/api/**', async route => {
    const caminho = new URL(route.request().url()).pathname;
    if (['/api/login', '/api/logout', '/api/token/refresh', '/api/users/me'].includes(caminho)) {
      consultas.push(caminho);
    }
    await route.fulfill({ status: 401, json: {} });
  });
  await page.goto(demo + '/login');
  await page.locator('#username').fill('marcadora01');
  await page.locator('#password').fill('marcadora123');
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForURL('**/visao-geral');
  await page.evaluate(async () => {
    const { $pinia, $router } = document.getElementById('app').__vue_app__.config.globalProperties;
    const auth = $pinia._s.get('auth');
    await auth.logout($router);
    await auth.logout($router);
  });
  await page.waitForURL(url => url.pathname === '/login');
  assert.deepEqual(consultas, []);
}));
