/**
 * Validação de navegador com aplicação empacotada e banco temporário.
 * Execute a partir da raiz do framework depois de npm --prefix frontend run build.
 * SIGEX_PLAYWRIGHT_MODULE pode apontar para um Playwright instalado fora do projeto.
 */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { cp, mkdtemp, mkdir, readFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { delimiter, join, resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';

const { chromium } = await import(process.env.SIGEX_PLAYWRIGHT_MODULE || 'playwright');
const evidence = process.env.SIGEX_EVIDENCE || await mkdtemp(join(tmpdir(), 'sigex-browser-'));
await mkdir(evidence, { recursive: true });
const isolated = await mkdtemp(join(tmpdir(), 'sigex-browser-db-'));
await mkdir(join(isolated, 'src', 'static'), { recursive: true });
await cp('src/static/dist', join(isolated, 'src', 'static', 'dist'), { recursive: true });
const demoPasswords = { admin: 'admin', coordenadora: 'coordenadora', marcadora: 'marcadora' };
const env = {
  ...process.env,
  ENV: 'development',
  AD_URL: '',
  POSTGRES_DSN: '',
  PYTHONPATH: [resolve('.'), process.env.PYTHONPATH].filter(Boolean).join(delimiter),
  SIGEX_DEMO: '1',
  JWT_SECRET: randomBytes(32).toString('hex'),
  SQLITE_DSN: 'sqlite+aiosqlite:///' + join(isolated, 'test.db'),
};
const python = process.env.SIGEX_PYTHON || resolve('.venv/bin/python');
const probe = createServer();
await new Promise((resolve, reject) => probe.once('error', reject).listen(0, '127.0.0.1', resolve));
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const baseUrl = 'http://127.0.0.1:' + port;
const prefix = '/api/sigex';
const consoleErrors = [];
const networkErrors = [];
let server;
let browser;
let serverLog = '';

async function startApp() {
  server = spawn(python, ['-m', 'uvicorn', 'src.main:app', '--host', '127.0.0.1', '--port', String(port), '--no-access-log'], { cwd: isolated, env });
  server.stdout.on('data', chunk => { serverLog += chunk; });
  server.stderr.on('data', chunk => { serverLog += chunk; });
  for (let retry = 0; retry < 120; retry++) {
    if (server.exitCode !== null) throw Error('O servidor encerrou durante a inicialização.');
    try {
      if ((await fetch(baseUrl + '/api/health')).ok) return;
    } catch {
      // Uvicorn ainda está iniciando.
    }
    await delay(250);
  }
  throw Error('Servidor indisponível para o teste.');
}

async function stopApp() {
  if (!server || server.exitCode !== null) return;
  const stopped = new Promise(resolve => server.once('exit', resolve));
  server.kill('SIGTERM');
  await stopped;
}

async function loginApi(username) {
  const response = await fetch(baseUrl + '/api/login', {
    method: 'POST', body: new URLSearchParams({ username, password: demoPasswords[username] }),
  });
  assert.ok(response.ok, 'A autenticação demonstrativa deve responder.');
  return (await response.json()).access_token;
}

async function api(token, path, data, method = data === undefined ? 'GET' : 'POST') {
  const multipart = data instanceof FormData;
  const headers = { authorization: 'Bearer ' + token };
  if (data !== undefined && !multipart) headers['content-type'] = 'application/json';
  const response = await fetch(baseUrl + prefix + path, {
    method,
    headers,
    body: data === undefined || multipart ? data : JSON.stringify(data),
  });
  const body = await response.json();
  assert.ok(response.ok, `${method} ${path} retornou ${response.status} ${JSON.stringify(body)}`);
  return body;
}

async function action(token, id, actionName, extra = {}) {
  const { version } = await api(token, '/items/' + id);
  return api(token, '/items/' + id + '/actions', { version, action: actionName, ...extra });
}

async function waitForValue(token, path, pick, expected) {
  for (let i = 0; i < 25; i++) {
    const result = await api(token, path);
    if (pick(result) === expected) return result;
    await delay(160);
  }
  assert.fail(`O servidor não persistiu o valor ${expected} em ${path}.`);
}

async function loginPage(page, username) {
  await page.goto(baseUrl + '/login');
  try {
    await page.getByLabel('Usuário', { exact: true }).fill(username, { timeout: 10_000 });
  } catch (error) {
    await page.screenshot({ path: join(evidence, 'diagnostico-login.png') });
    throw new Error('Login indisponível em ' + page.url() + ' / ' + await page.locator('body').innerText(), { cause: error });
  }
  await page.getByLabel('Senha', { exact: true }).fill(demoPasswords[username]);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await page.waitForURL(url => !url.pathname.endsWith('/login'));
}

async function openItem(page, id) {
  await page.goto(baseUrl + '/solicitacoes/' + id);
  await page.getByRole('heading', { name: 'Detalhes da Solicitação' }).waitFor();
  await page.getByRole('heading', { name: /Paciente Sintético/ }).waitFor();
}

async function ensureClipboard(page, expected, label) {
  await page.getByRole('button', { name: label, exact: true }).click();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), expected);
}

function intakeForm(csv, digest) {
  const data = new FormData();
  data.append('arquivo', new Blob([csv], { type: 'text/csv' }), 'sigex-sintetico.csv');
  data.append('fonte', 'aghu');
  if (digest) data.append('digest', digest);
  return data;
}

function watchPage(page) {
  page.on('pageerror', error => { consoleErrors.push(error.message); });
  page.on('console', message => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  page.on('requestfailed', request => {
    if (!request.failure()?.errorText.includes('ABORT')) networkErrors.push(request.url());
  });
  page.on('response', response => {
    if (response.status() >= 500) networkErrors.push(response.url() + ' ' + response.status());
  });
}

try {
  await startApp();
  const operator = await loginApi('marcadora');
  const coordinator = await loginApi('coordenadora');

  const timestamp = new Date(Date.now() - 48 * 60 * 60 * 1000).toISOString().replace('T', ' ').slice(0, -1);
  const header = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
  const csv = [
    header,
    `000100,Paciente Sintético Alfa,81999999999,Recife,PE,00071,${timestamp},Unidade de teste,SYN01,Exame Sintético Alpha,0009,Profissional Sintético`,
    `000100,Paciente Sintético Alfa,81999999999,Recife,PE,00071,${timestamp},Unidade de teste,SYN02,Exame Sintético Beta,0009,Profissional Sintético`,
    `,Paciente Sintético Gama,81999999999,Recife,PE,00072,${timestamp},Unidade de teste,SYN02,Exame Sintético Beta,0009,Profissional Sintético`,
    `000101,Paciente Sintético Delta,81999999999,Recife,PE,00073,${timestamp},Unidade de teste,SYN02,Exame Sintético Beta,0009,Profissional Sintético`,
    `000102,Paciente Sintético Desfecho,81999999999,Recife,PE,00074,${timestamp},Unidade de teste,SYN03,Exame Sintético Desfecho,0009,Profissional Sintético`,
  ].join('\n');
  browser = await chromium.launch({ executablePath: process.env.SIGEX_CHROMIUM || undefined, args: ['--no-sandbox'] });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 960 },
    permissions: ['clipboard-read', 'clipboard-write'],
  });
  const page = await context.newPage();
  await loginPage(page, 'marcadora');
  watchPage(page);
  await page.goto(baseUrl + '/entradas');
  const upload = page.getByLabel('Arquivo CSV');
  const buffer = Buffer.from(csv, 'utf-8');
  await upload.setInputFiles({ name: 'sigex-sintetico.csv', mimeType: 'text/csv', buffer });
  await page.getByRole('button', { name: 'Pré-visualizar', exact: true }).click();
  await page.getByRole('heading', { name: 'Prévia da importação' }).waitFor();
  await page.getByRole('button', { name: 'Cancelar prévia', exact: true }).click();
  await page.getByRole('heading', { name: 'Prévia da importação' }).waitFor({ state: 'hidden' });
  const preview = await api(operator, '/importacoes/previa', intakeForm(csv));
  assert.equal(preview.totais.total, 5);
  assert.equal(preview.totais.conferencia, 1);
  assert.equal((await api(operator, '/items/search', {})).total, 0);
  await upload.setInputFiles({ name: 'sigex-sintetico.csv', mimeType: 'text/csv', buffer });
  await page.getByRole('button', { name: 'Pré-visualizar', exact: true }).click();
  const confirming = page.waitForResponse(response => response.request().method() === 'POST' && new URL(response.url()).pathname === prefix + '/importacoes');
  await page.getByRole('button', { name: 'Confirmar importação', exact: true }).click();
  const batch = await (await confirming).json();
  assert.equal(batch.totais.validas, 4);
  assert.equal((await api(operator, '/importacoes', intakeForm(csv, preview.digest))).repeticao, true);
  const { items } = await api(operator, '/items/search', {});
  const alpha = items.find(row => row.exam_code === 'SYN01');
  const beta = items.find(row => row.exam_code === 'SYN02' && row.request_code === '00071');
  const review = items.find(row => row.request_code === '00072');
  const reuse = items.find(row => row.request_code === '00073');
  const attendance = items.find(row => row.request_code === '00074');
  assert.equal(alpha.phone, null);
  assert.equal(alpha.sid, null);
  assert.equal(review.prontuario, null);
  console.log('Importação persistente, conferência, múltiplos exames e idempotência verificados.');

  const settings = { weights: { sid: 100, location: 0, specialty: 0 }, categories: { sid: { sintético: 80 }, location: {}, specialty: {} } };
  const simulation = await api(coordinator, '/priority/simulate', { settings, values: { sid: 'sintético' } });
  assert.equal(simulation.proposed.score, 80);
  const draft = await api(coordinator, '/priority', settings);
  await api(coordinator, '/priority/' + draft.id + '/publish', {});
  await api(coordinator, '/items/' + beta.id + '/criteria', {
    version: beta.version, sid: 'sintético', verification: 'Evidência exclusivamente sintética',
  }, 'PUT');
  await api(coordinator, '/priority/recalculate', {});
  assert.equal((await api(operator, '/items/search', { sort: 'priority' })).items[0].id, beta.id);
  console.log('Prioridade simulada, publicada, recalculada e aplicada à ordem da fila.');

  const source = 'Fixture de teste · sem uso assistencial';
  for (const [code, name, duration] of [['SYN01', alpha.exam_name, 30], ['SYN02', beta.exam_name, 30], ['SYN03', attendance.exam_name, 1]]) {
    await api(coordinator, '/exams', { code, name, unit: 'Unidade de teste', duration_minutes: duration, source });
  }
  const prepText = 'Texto de teste de cópia. Sem orientação assistencial.';
  await api(coordinator, '/preparations', {
    exam_code: 'SYN02', instructions: prepText, source, validation_reference: 'Fixture sintética',
  });

  const start = new Date(Date.now() + 24 * 60 * 60 * 1000);
  function createSlot(examCode, starts, resource, duration = 30) {
    return api(coordinator, '/slots', {
      exam_code: examCode, unit: 'Unidade de teste', resource, starts_at: starts.toISOString(),
      ends_at: new Date(starts.getTime() + duration * 60 * 1000).toISOString(), capacity: 1, source,
    });
  }
  const alphaSlot = await createSlot('SYN01', start, 'Sala sintética 1');
  const conflict = await createSlot('SYN02', start, 'Sala sintética 2');
  const alternative = await createSlot('SYN02', new Date(start.getTime() + 90 * 60 * 1000), 'Sala sintética 2');
  await action(operator, alpha.id, 'contato', { outcome: 'aceitou', slot_id: alphaSlot.id });
  await action(operator, alpha.id, 'confirmar', { slot_id: alphaSlot.id });
  await action(operator, reuse.id, 'mover_espera', { reason: 'Fixture de reaproveitamento' });

  await openItem(page, review.id);
  await page.getByLabel('Prontuário conferido').fill('000103');
  await page.getByLabel('Justificativa da conferência').fill('Identidade verificada na fixture sintética.');
  await page.getByRole('button', { name: 'Concluir conferência', exact: true }).click();
  await waitForValue(operator, '/items/' + review.id, row => row.status, 'marcacao');

  await page.goto(baseUrl + '/fila-marcacao');
  const betaLink = page.getByRole('link', { name: 'Abrir exame SYN02 da solicitação 00071' });
  await betaLink.waitFor();
  assert.match(await page.locator('table tbody tr').first().innerText(), /Exame Sintético Beta/);
  await betaLink.click();
  await page.getByRole('heading', { name: 'Detalhes da Solicitação' }).waitFor();
  const criteria = page.getByText('Conferir critérios de prioridade', { exact: true });
  await criteria.click();
  await page.getByLabel('Categoria SID', { exact: true }).selectOption('sintético');
  await page.getByLabel('Referência da conferência').fill('Fonte autorizada fictícia');
  await page.getByRole('button', { name: 'Salvar critérios conferidos', exact: true }).click();
  await page.getByText('Critérios conferidos e prioridade atualizada.', { exact: true }).waitFor();
  await criteria.click();
  await page.getByRole('navigation', { name: 'Exames da solicitação' }).getByRole('link', { name: /Exame Sintético Alpha/ }).waitFor();
  await page.getByLabel('Vaga disponível').selectOption(String(conflict.id));
  await page.getByText('O paciente já possui um exame que coincide com este horário.').waitFor();
  await page.screenshot({ path: join(evidence, '01-conflito-de-agenda.png'), fullPage: true });
  await page.getByLabel('Vaga disponível').selectOption(String(alternative.id));
  await page.getByLabel('Resultado do contato').selectOption('sem_resposta');
  await page.getByRole('button', { name: 'Registrar contato', exact: true }).click();
  await page.getByText('Último resultado').getByText('Sem resposta').waitFor();
  await page.getByLabel('Resultado do contato').selectOption('aceitou');
  await page.getByRole('button', { name: 'Registrar contato', exact: true }).click();
  await page.getByRole('button', { name: 'Confirmar com o paciente', exact: true }).click();
  const finalHeading = page.getByRole('heading', { name: 'Finalização da marcação' });
  await finalHeading.waitFor();
  await page.locator('#final-heading:focus').waitFor();
  await ensureClipboard(page, '000100', 'Copiar prontuário');
  await ensureClipboard(page, '00071', 'Copiar código da solicitação');
  assert.equal((await api(operator, '/items/' + beta.id)).status, 'confirmada');
  assert.equal((await api(operator, '/items/' + beta.id + '/finalization')).booking.aghu_at, null);
  await page.screenshot({ path: join(evidence, '02-dados-aghu.png'), fullPage: true });

  const aghuTab = page.getByRole('tab', { name: 'Dados para o AGHU', exact: true });
  const prepTab = page.getByRole('tab', { name: 'Preparo do exame', exact: true });
  await aghuTab.focus();
  await page.keyboard.press('ArrowRight');
  assert.equal(await prepTab.getAttribute('aria-selected'), 'true');
  await ensureClipboard(page, prepText, 'Copiar preparo');
  const beforeSend = await api(operator, '/items/' + beta.id + '/finalization');
  assert.equal(beforeSend.preparation.exam_code, 'SYN02');
  assert.equal(beforeSend.booking.prep_sent_at, null);
  await page.screenshot({ path: join(evidence, '03-preparo.png'), fullPage: true });

  await aghuTab.click();
  await page.getByLabel('Identificador de agendamento no AGHU').fill('SYN-AGHU-0071');
  await page.getByLabel('Conferi a vaga e concluí o agendamento no AGHU.').check();
  await page.getByRole('button', { name: 'Marcação realizada no AGHU', exact: true }).click();
  await page.getByText(/Registro confirmado em/).waitFor();
  await prepTab.click();
  await page.getByRole('button', { name: 'Preparo enviado ao paciente', exact: true }).click();
  await page.getByText(/Envio registrado em/).waitFor();
  await waitForValue(operator, '/items/' + beta.id + '/finalization', row => Boolean(row.booking.prep_sent_at), true);
  console.log('Conflito e alternativa, confirmação, duas abas e cópia, AGHU e envio explícito verificados.');

  await page.getByText('Outras ações do item', { exact: true }).click();
  await page.getByLabel('Ação', { exact: true }).selectOption('cancelar');
  await page.getByLabel('Justificativa', { exact: true }).fill('Desistência sintética para teste de reaproveitamento.');
  await page.getByLabel('Confirmei o cancelamento ou a liberação da vaga no AGHU.').check();
  await page.getByRole('button', { name: 'Cancelar exame', exact: true }).click();
  await waitForValue(operator, '/items/' + beta.id, row => row.status, 'cancelada');
  const contenders = await api(operator, '/slots/' + alternative.id + '/candidates');
  assert.ok(contenders.some(candidate => candidate.id === reuse.id));

  await openItem(page, reuse.id);
  await page.getByLabel('Vaga disponível').selectOption(String(alternative.id));
  await page.getByLabel('Resultado do contato').locator('option[value="aceitou"]:not([disabled])').waitFor({ state: 'attached' });
  await page.getByLabel('Resultado do contato').selectOption('aceitou');
  await page.getByRole('button', { name: 'Registrar contato', exact: true }).click();
  await page.getByRole('button', { name: 'Confirmar com o paciente', exact: true }).click();
  await page.getByRole('heading', { name: 'Finalização da marcação', exact: true }).waitFor();
  await waitForValue(operator, '/items/' + reuse.id + '/finalization', row => row.booking.reused, true);

  const nearSlot = await createSlot('SYN03', new Date(Date.now() + 10_000), 'Sala sintética 3', 1);
  await action(operator, attendance.id, 'contato', { outcome: 'aceitou', slot_id: nearSlot.id });
  await action(operator, attendance.id, 'confirmar', { slot_id: nearSlot.id });
  await action(operator, attendance.id, 'registrar_aghu', { aghu_checked: true });
  console.log('Cancelamento preservou histórico e vaga reaproveitada pela Fila de Espera.');

  const mobile = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const mobilePage = await mobile.newPage();
  await loginPage(mobilePage, 'marcadora');
  watchPage(mobilePage);
  await openItem(mobilePage, reuse.id);
  await mobilePage.getByRole('tab', { name: 'Preparo do exame' }).click();
  const fits = await mobilePage.evaluate(() => {
    const content = document.querySelector('.item-page');
    return content.scrollWidth <= content.clientWidth && document.documentElement.scrollWidth <= window.innerWidth;
  });
  assert.equal(fits, true, 'Detalhes não devem ultrapassar horizontalmente o viewport de 390px.');
  await mobilePage.screenshot({ path: join(evidence, '04-preparo-mobile.png'), fullPage: true });
  await mobile.close();

  await stopApp();
  await startApp();
  await page.reload();
  await page.getByRole('heading', { name: 'Finalização da marcação', exact: true }).waitFor();
  assert.equal((await api(operator, '/items/' + reuse.id + '/finalization')).booking.reused, true);
  assert.equal((await api(operator, '/items/' + beta.id + '/bookings'))[0].status, 'cancelada');
  assert.equal((await api(operator, '/items/' + beta.id + '/bookings'))[0].aghu_reference, 'SYN-AGHU-0071');
  assert.ok((await api(operator, '/items/' + beta.id)).events.find(event => event.action.toLowerCase() === 'enviar_preparo'));
  console.log('Estado e histórico persistiram após reiniciar o servidor com o mesmo banco.');

  const reportPage = await context.newPage();
  await loginPage(reportPage, 'coordenadora');
  watchPage(reportPage);
  await reportPage.goto(baseUrl + '/administracao');
  await reportPage.getByRole('heading', { name: 'Configuração de prioridade' }).waitFor();
  await reportPage.getByRole('button', { name: 'Carregar valores', exact: true }).first().click();
  const simulatePanel = reportPage.getByRole('heading', { name: 'Simular pontuação' }).locator('..');
  await simulatePanel.getByRole('combobox').first().selectOption('sintético');
  const simulationRequest = reportPage.waitForResponse(response => new URL(response.url()).pathname === prefix + '/priority/simulate');
  await simulatePanel.getByRole('button', { name: 'Simular', exact: true }).click();
  assert.equal((await (await simulationRequest).json()).proposed.score, 80);
  await reportPage.goto(baseUrl + '/relatorios');
  await reportPage.getByRole('heading', { name: 'Relatórios', exact: true }).waitFor();
  await reportPage.locator('meter').first().waitFor();
  const reportRange = reportPage.getByRole('group', { name: 'Período dos indicadores' });
  const compareRange = reportPage.getByRole('group', { name: 'Período comparativo' });
  await reportRange.getByLabel('Data inicial').fill('2000-01-01');
  await reportRange.getByLabel('Data final').fill('2000-01-03');
  await reportPage.getByRole('button', { name: 'Aplicar filtros', exact: true }).click();
  await reportPage.getByText('Sem observações no período selecionado.', { exact: true }).waitFor();
  assert.equal(await reportPage.locator('meter').count(), 0);
  await compareRange.getByLabel('Data inicial').fill('1999-01-01');
  await compareRange.getByLabel('Data final').fill('1999-01-03');
  const comparisonRequest = reportPage.waitForResponse(response => new URL(response.url()).pathname === prefix + '/reports'
    && new URL(response.url()).searchParams.has('compare_start'));
  await reportPage.getByRole('button', { name: 'Aplicar filtros', exact: true }).click();
  const comparisonBody = await (await comparisonRequest).json();
  assert.equal(comparisonBody.comparison.metrics.received_items, 0);
  await reportPage.getByRole('heading', { name: 'Comparação entre períodos', exact: true }).waitFor();
  const downloading = reportPage.waitForEvent('download');
  await reportPage.getByRole('button', { name: 'Baixar CSV', exact: true }).click();
  const download = await downloading;
  const csvText = await readFile(await download.path(), 'utf8');
  assert.match(csvText, /Filtro;Data inicial;2000-01-01/);
  assert.match(csvText, /Filtro;Data final;2000-01-03/);
  assert.match(csvText, /Período comparativo;1999-01-01;1999-01-03/);
  assert.doesNotMatch(csvText, /Paciente Sintético/);
  await download.saveAs(join(evidence, '06-relatorio-filtrado.csv'));
  const downloadingPdf = reportPage.waitForEvent('download');
  await reportPage.getByRole('button', { name: 'Baixar PDF', exact: true }).click();
  const pdfDownload = await downloadingPdf;
  const pdf = await readFile(await pdfDownload.path());
  const pdfText = pdf.toString('latin1');
  assert.match(pdfText, /^%PDF/);
  assert.match(pdfText, /Data inicial.*2000-01-01/);
  assert.match(pdfText, /Data final.*2000-01-03/);
  assert.doesNotMatch(pdfText, /Paciente Sint/);
  await pdfDownload.saveAs(join(evidence, '06-relatorio-filtrado.pdf'));
  await reportPage.getByRole('button', { name: 'Limpar filtros', exact: true }).click();
  await reportPage.locator('meter').first().waitFor();
  await reportPage.screenshot({ path: join(evidence, '05-relatorios.png'), fullPage: true });
  console.log('Filtro temporal, gráfico conectado e exportações CSV e PDF filtradas verificados.');
  await reportPage.close();

  const wait = Math.max(0, new Date(nearSlot.ends_at).getTime() - Date.now() + 200);
  await delay(wait);
  await openItem(page, attendance.id);
  await page.getByText('Outras ações do item', { exact: true }).click();
  await page.getByLabel('Ação', { exact: true }).selectOption('compareceu');
  await page.getByRole('button', { name: 'Registrar comparecimento', exact: true }).click();
  await waitForValue(operator, '/items/' + attendance.id, row => row.status, 'realizada');
  console.log('Comparecimento registrado no navegador após o término do exame.');
  await page.goto(baseUrl + '/entradas');
  await page.getByText('Adicionar entrada manual', { exact: true }).click();
  const manual = page.getByText('Adicionar entrada manual', { exact: true }).locator('..');
  await manual.getByLabel('Código da solicitação').fill('SYN-MANUAL-01');
  await manual.getByLabel('Nome do paciente').fill('Paciente Sintético Manual');
  await manual.getByLabel('Prontuário').fill('000999');
  await manual.getByLabel('Código do exame').fill('SYN02');
  await manual.getByLabel('Nome do exame').fill('Exame Sintético Beta');
  await manual.getByLabel('Data original da solicitação').fill('2026-12-01T12:00');
  await manual.getByRole('button', { name: 'Encaminhar para conferência' }).click();
  await manual.getByRole('link', { name: 'Abrir entrada registrada' }).click();
  await page.getByText('Histórico de origem', { exact: true }).click();
  await page.getByText('Prontuário declarado · 000999', { exact: true }).waitFor();
  await page.screenshot({ path: join(evidence, '07-entrada-manual-origem.png'), fullPage: true });
  console.log('Entrada manual e consulta à evidência de origem verificadas.');

  const adminToken = await loginApi('admin');
  assert.ok((await api(adminToken, '/overview')).current);
  assert.equal((await fetch(baseUrl + prefix + '/items/search', {
    headers: { authorization: 'Bearer ' + adminToken, 'content-type': 'application/json' },
    method: 'POST', body: JSON.stringify({}),
  })).status, 403, 'Administrador técnico não deve receber acesso operacional às filas.');
  const adminPage = await context.newPage();
  await loginPage(adminPage, 'admin');
  await adminPage.goto(baseUrl + '/visao-geral');
  await adminPage.getByRole('heading', { name: 'Visão Geral', exact: true }).waitFor();
  await adminPage.getByRole('heading', { name: 'Situação atual' }).waitFor();
  let queueAccessDenied = false;
  adminPage.on('response', response => {
    if (new URL(response.url()).pathname === prefix + '/items/search' && response.status() === 403) {
      queueAccessDenied = true;
    }
  });
  await adminPage.goto(baseUrl + '/fila-marcacao');
  await adminPage.getByRole('alert').getByText('Seu perfil não permite esta operação.').waitFor();
  assert.equal(queueAccessDenied, true, 'A API deve rejeitar a fila para o administrador técnico.');
  await adminPage.close();

  const coordinatorPage = await context.newPage();
  await loginPage(coordinatorPage, 'coordenadora');
  await coordinatorPage.getByRole('heading', { name: 'Visão Geral', exact: true }).waitFor();
  await coordinatorPage.goto(baseUrl + '/administracao');
  await coordinatorPage.getByRole('heading', { name: 'Configuração de prioridade' }).waitFor();
  await coordinatorPage.goto(baseUrl + '/fila-marcacao');
  await coordinatorPage.getByRole('heading', { name: 'Fila de Marcação', exact: true }).waitFor();
  await coordinatorPage.close();
  console.log('Login visual dos três perfis, Visão Geral do administrador e restrições de acesso conferidos.');
  assert.deepEqual(consoleErrors, []);
  assert.deepEqual(networkErrors, []);
  console.log('Evidências sintéticas em ' + evidence);
} catch (error) {
  console.error(serverLog.slice(-18000));
  throw error;
} finally {
  await browser?.close();
  await stopApp();
}
