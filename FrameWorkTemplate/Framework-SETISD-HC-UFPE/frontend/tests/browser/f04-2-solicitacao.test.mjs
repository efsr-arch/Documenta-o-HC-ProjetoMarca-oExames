import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';

const { SIGEX_BASE_URL: base, SIGEX_DEMO_URL: demo } = process.env;
assert.ok(base && demo);
const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
let browser;
before(async () => { browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM_PATH }); });
after(async () => browser?.close());

async function abrir(origin, width, executar) {
  const contexto = await browser.newContext({ viewport: { width, height: 844 } });
  try {
    const pagina = await contexto.newPage();
    await pagina.goto(origin + '/login');
    await pagina.locator('#username').waitFor();
    const link = pagina.getByRole('link', { name: 'Solicitar acesso', exact: true });
    assert.equal(await link.count(), 1, 'Deve oferecer Solicitar acesso no login');
    await link.focus();
    await pagina.keyboard.press('Enter');
    await pagina.getByRole('heading', { name: 'Solicitar acesso' }).waitFor();
    await executar(pagina);
  } finally {
    await contexto.close();
  }
}

for (const largura of [1280, 390]) test('solicitação sintética, validação e retorno em ' + largura + ' px', () => abrir(demo, largura, async p => {
  if (process.env.SIGEX_EVIDENCIAS) await p.screenshot({path: process.env.SIGEX_EVIDENCIAS + '/f042-formulario-' + largura + '.png'});
  const enviar = p.getByRole('button', {name: 'Enviar solicitação'});
  assert.equal(await p.locator('input[type=password], select[name=perfil]').count(), 0);
  assert.equal(await p.locator('select').count(), 1);
  await enviar.click();
  assert.equal(await p.locator('[aria-invalid=true]').count(), 4);
  const email = p.getByLabel('E-mail institucional');
  await p.getByLabel('Nome completo').fill('Pessoa Sintética');
  await email.fill('inválido');
  await p.getByLabel('Identificação funcional').fill('demo-sem-vinculo');
  await p.getByLabel('Setor', {exact:true}).selectOption('setor-demo-a');
  await enviar.click();
  assert.equal(await email.getAttribute('aria-invalid'), 'true');
  const solicitar = async () => {
    await email.fill('demo-sem-vinculo@hc.example');
    await enviar.click();
    const status = p.getByRole('status').filter({ hasText: 'aprovação da coordenação' });
    await status.waitFor();
    return status.innerText();
  };
  const mensagem = await solicitar();
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.equal(await p.evaluate(() => localStorage.getItem('accessToken')), null);
  if (process.env.SIGEX_EVIDENCIAS) await p.screenshot({path: process.env.SIGEX_EVIDENCIAS + '/f042-' + largura + '.png'});
  await p.getByRole('link', {name:'Voltar ao login'}).click();
  await p.locator('#username').waitFor();
  await p.getByRole('link', {name:'Solicitar acesso', exact:true}).click();
  await p.getByLabel('Nome completo').fill('Pessoa Sintética');
  await p.getByLabel('Identificação funcional').fill('demo-sem-vinculo');
  await p.getByLabel('Setor', {exact:true}).selectOption('setor-demo-a');
  assert.equal(await solicitar(), mensagem);
  const pendentes = () => p.evaluate(() => document.getElementById('app').__vue_app__
    .config.globalProperties.$pinia._s.get('solicitacoesAcesso').listarPendentes());
  assert.equal((await pendentes()).length, 0);
  await p.evaluate(() => document.getElementById('app').__vue_app__.config.globalProperties.$router.push('/coordenacao'));
  await p.locator('#username').waitFor();
  await p.locator('#username').fill('sem-vinculo');
  await p.locator('#password').fill('senha-demo');
  await p.locator('form button[type=submit]').click();
  await p.getByRole('alert').filter({hasText:/não foi possível autenticar/i}).waitFor();
  await p.locator('#username').fill('coordenadora');
  await p.locator('#password').fill('coord123');
  await p.locator('form button[type=submit]').click();
  await p.waitForURL('**/visao-geral');
  const lista = await pendentes();
  assert.equal(lista.length, 1);
  assert.equal(lista[0].situacao, 'pendente');
  assert.equal(lista[0].revisao, 1);
}));

test('modo institucional apresenta indisponibilidade e retorno, sem formulário fictício', () => abrir(base, 1280, async p => {
  await p.getByText(/solicitação institucional de acesso está indisponível/i).waitFor();
  assert.equal(await p.getByRole('button', {name:'Enviar solicitação'}).count(),0);
  await p.getByRole('link', {name:'Voltar ao login'}).click();
  await p.locator('#username').waitFor();
}));

test('falha no registro mantém o formulário com feedback recuperável', () => abrir(demo, 390, async p => {
  await p.evaluate(() => {
    Object.defineProperty(crypto, 'randomUUID', { value: () => { throw new Error('Falha sintética'); } });
  });
  await p.getByLabel('Nome completo').fill('Pessoa Sintética');
  await p.getByLabel('E-mail institucional').fill('falha@hc.example');
  await p.getByLabel('Identificação funcional').fill('FAILTEST');
  await p.getByLabel('Setor', { exact: true }).selectOption('setor-demo-a');
  await p.getByRole('button', { name: 'Enviar solicitação' }).click();
  await p.getByRole('alert').filter({ hasText: 'Não foi possível registrar' }).waitFor();
  assert.equal(await p.getByLabel('Nome completo').inputValue(), 'Pessoa Sintética');
}));
