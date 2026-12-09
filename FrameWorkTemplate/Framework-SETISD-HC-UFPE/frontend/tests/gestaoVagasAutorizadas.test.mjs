import test from 'node:test';
import assert from 'node:assert/strict';
import { createPinia, setActivePinia } from 'pinia';
import { createServer } from 'vite';

test('gestão de vagas respeita perfil, identidade e setor da sessão', async (t) => {
  const ambienteAnterior = process.env.VITE_SIGEX_DEMO;

  process.env.VITE_SIGEX_DEMO = '1';

  let servidor;

  t.after(async () => {
    try {
      await servidor?.close();
    } finally {
      if (ambienteAnterior === undefined) {
        delete process.env.VITE_SIGEX_DEMO;
      } else {
        process.env.VITE_SIGEX_DEMO = ambienteAnterior;
      }
    }
  });

  servidor = await createServer({
    configFile: false,
    server: {
      middlewareMode: true,
      hmr: false,
    },
    appType: 'custom',
    ssr: {
      external: ['vue', 'pinia'],
    },
  });

  const { useAuthStore } =
    await servidor.ssrLoadModule('/src/stores/auth.ts');

  const { useFilasAutorizadas } =
    await servidor.ssrLoadModule('/src/stores/filasAutorizadas.ts');

  const { useAcessoSigexDemo } =
    await servidor.ssrLoadModule('/src/stores/acessoSigexDemo.ts');

  const { setoresDemo } =
    await servidor.ssrLoadModule('/src/data/acessoSigexDemo.ts');

  const pinia = createPinia();
  setActivePinia(pinia);

  const auth = useAuthStore(pinia);
  const filas = useFilasAutorizadas(pinia);
  const demo = useAcessoSigexDemo(pinia);

  assert.equal(demo.modoDemoHabilitado, true);

  // 1. Usuário sem sessão não pode realizar operações.
  assert.equal(auth.sessaoSigex, null);
  assert.equal(filas.espera.length, 0);
  assert.equal(filas.marcacao.length, 0);

  assert.equal(
    filas.atualizarLimiteOcupacao(90).ok,
    false
  );

  assert.equal(
    filas.encaminharComGestao('000201').ok,
    false
  );

  // 2. Marcadora pode operar a fila, mas não configurar parâmetros.
  await auth.login('marcadora01', 'marcadora123', false);

  assert.equal(auth.sessaoSigex.perfil, 'marcadora');
  assert.equal(auth.pode('fila.operar'), true);
  assert.equal(auth.pode('coordenacao.acessar'), false);

  const limiteMarcadora =
    filas.gestaoVagas.parametros.alertaOcupacaoCriticaPct;

  assert.equal(
    filas.atualizarLimiteOcupacao(95).ok,
    false
  );

  assert.equal(
    filas.gestaoVagas.parametros.alertaOcupacaoCriticaPct,
    limiteMarcadora
  );

  await auth.logout();

  // 3. Coordenadora pode alterar parâmetros do próprio setor.
  await auth.login('coordenadora', 'coord123', false);

  assert.equal(auth.sessaoSigex.perfil, 'coordenadora');
  assert.equal(auth.pode('coordenacao.acessar'), true);

  const setorA = auth.sessaoSigex.setorId;
  const gestaoA = filas.gestaoVagas;

  const limiteA =
    gestaoA.parametros.alertaOcupacaoCriticaPct === 90
      ? 95
      : 90;

  assert.equal(
    filas.atualizarLimiteOcupacao(limiteA).ok,
    true
  );

  assert.equal(
    gestaoA.parametros.alertaOcupacaoCriticaPct,
    limiteA
  );

  assert.equal(
    gestaoA.movimentacoes[0].responsavel,
    auth.sessaoSigex.identidadeId
  );

  await auth.logout();

  // 4. Administrador SETISD não possui autorização operacional.
  await auth.login('admin', 'admin', false);

  assert.equal(auth.sessaoSigex.perfil, 'administrador');
  assert.equal(auth.pode('fila.operar'), false);

  assert.equal(filas.espera.length, 0);
  assert.equal(filas.marcacao.length, 0);
  assert.equal(filas.gestaoVagas.grades.length, 0);

  assert.equal(
    filas.atualizarLimiteOcupacao(80).ok,
    false
  );

  assert.equal(
    filas.encaminharComGestao('000201').ok,
    false
  );

  assert.equal(
    filas.devolverParaEspera('000201', 'Teste').ok,
    false
  );

  // 5. Provisiona uma coordenadora em outro setor fictício.
  const setorB = setoresDemo.find(s => s.id !== setorA);

  assert.ok(setorB);

  demo.provisionarCoordenadora(
    'demo-sem-vinculo',
    setorB.id
  );

  await auth.logout();

  // 6. Verifica o isolamento entre os dois setores.
  await auth.login('sem-vinculo', 'senha-demo', false);

  assert.equal(auth.sessaoSigex.perfil, 'coordenadora');
  assert.equal(auth.sessaoSigex.setorId, setorB.id);

  const gestaoB = filas.gestaoVagas;

  assert.notEqual(gestaoA, gestaoB);

  const limiteB = [70, 75, 80, 85].find(
    valor =>
      valor !== limiteA &&
      valor !== gestaoB.parametros.alertaOcupacaoCriticaPct
  );

  assert.equal(
    filas.atualizarLimiteOcupacao(limiteB).ok,
    true
  );

  assert.equal(
    gestaoB.parametros.alertaOcupacaoCriticaPct,
    limiteB
  );

  // A configuração do setor A não deve ter sido modificada.
  assert.equal(
    gestaoA.parametros.alertaOcupacaoCriticaPct,
    limiteA
  );

  await auth.logout();

  // 7. Retorna ao setor A e verifica se o estado foi preservado.
  await auth.login('coordenadora', 'coord123', false);

  assert.equal(auth.sessaoSigex.setorId, setorA);

  assert.equal(
    filas.gestaoVagas.parametros.alertaOcupacaoCriticaPct,
    limiteA
  );

  await auth.logout();

  assert.equal(auth.sessaoSigex, null);
  assert.equal(filas.espera.length, 0);
  assert.equal(filas.marcacao.length, 0);
});