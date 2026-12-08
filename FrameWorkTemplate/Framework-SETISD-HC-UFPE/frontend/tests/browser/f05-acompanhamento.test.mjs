import assert from 'node:assert/strict';
import { test } from 'node:test';

const { SIGEX_DEMO_URL, SIGEX_PLAYWRIGHT_MODULE, SIGEX_CHROMIUM_PATH } = process.env;
const { chromium } = await import(SIGEX_PLAYWRIGHT_MODULE || 'playwright');

test('F05 registra o preparo vigente da F04 e recupera o acompanhamento no setor autorizado', async () => {
  const browser = await chromium.launch({ executablePath: SIGEX_CHROMIUM_PATH });
  try {
    const page = await browser.newPage();
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText: async texto => { window.textoCopiadoTeste = texto; } },
      });
    });
    const navegar = caminho => page.evaluate(destino => document.querySelector('#app').__vue_app__
      .config.globalProperties.$router.push(destino), caminho);
    const sair = () => page.evaluate(() => {
      const { $pinia, $router } = document.querySelector('#app').__vue_app__.config.globalProperties;
      return $pinia._s.get('auth').logout($router);
    });
    const entrar = async (usuario, senha) => {
      await page.locator('#username').fill(usuario);
      await page.locator('#password').fill(senha);
      await page.getByRole('button', { name: 'Entrar', exact: true }).click();
      await page.waitForURL('**/visao-geral');
    };

    await page.goto(SIGEX_DEMO_URL + '/login');
    await entrar('coordenadora', 'coord123');
    await navegar('/coordenacao/preparos');
    await page.getByRole('button', { name: 'Configurar demo-tomografia' }).click();
    const texto = 'Orientação sintética atualizada.\nSegunda linha de homologação.';
    await page.getByLabel('Mensagem de preparo').fill(texto);
    await page.getByLabel('Fonte da orientação').fill('Homologação sintética');
    await page.getByLabel('Motivo da alteração').fill('Conferir integração');
    const previa = await page.getByLabel('Prévia da mensagem').textContent();
    await page.getByRole('button', { name: 'Salvar rascunho' }).click();
    for (const rotulo of ['Enviar para validação', 'Aplicar autorização sintética', 'Publicar versão']) {
      await page.getByRole('button', { name: rotulo, exact: true }).click();
      await page.getByLabel('Motivo da operação').fill('Homologação sintética');
      await page.getByRole('button', { name: 'Confirmar operação', exact: true }).click();
    }

    await sair();
    await entrar('marcadora01', 'marcadora123');
    await navegar('/solicitacoes/000134');
    await page.getByRole('button', { name: 'Copiar preparo de Tomografia' }).click();
    assert.equal(await page.evaluate(() => window.textoCopiadoTeste), previa);
    assert.equal(await page.getByRole('tab', { name: 'Dados para o AGHU' }).count(), 0);
    await page.getByLabel('Data do exame').fill('2099-12-01');
    await page.getByLabel('Horário *', { exact: true }).fill('09:30');
    await page.getByLabel('Sala / Unidade executante').fill('Sala sintética');
    await page.getByRole('button', { name: 'Confirmar com o paciente' }).click();
    await page.getByLabel('Conferi a vaga e concluí o agendamento manualmente no AGHU.').check();
    await page.getByRole('button', { name: 'Marcação realizada no AGHU' }).click();
    await page.getByText('Marcação registrada no AGHU', { exact: true }).waitFor();
    await page.getByRole('tab', { name: /preparo do exame/i }).click();
    await page.getByRole('button', { name: 'Copiar preparo', exact: true }).click();
    assert.equal(await page.evaluate(() => window.textoCopiadoTeste), previa);
    await page.getByRole('button', { name: 'Preparo enviado ao paciente' }).click();
    const preparoEnviado = page.getByRole('tabpanel', { name: 'Preparo do exame' }).getByText(/versão 2/);
    await preparoEnviado.waitFor();

    await page.reload();
    await entrar('marcadora03', 'marcadora123');
    await navegar('/solicitacoes/000134');
    await page.getByRole('heading', { name: 'Solicitação não encontrada' }).waitFor();
    await sair();
    await entrar('marcadora02', 'marcadora123');
    await navegar('/solicitacoes/000134');
    await page.getByText('Marcação registrada no AGHU', { exact: true }).waitFor();
    await page.getByRole('tab', { name: /preparo do exame/i }).click();
    await preparoEnviado.waitFor();
  } finally {
    await browser.close();
  }
});
