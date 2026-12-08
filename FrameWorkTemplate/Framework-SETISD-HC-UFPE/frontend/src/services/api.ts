import axios, { CanceledError } from 'axios';
import { useAuthStore } from '../stores/auth';
import router, { permiteRota } from '../router';

declare module 'axios' {
  interface AxiosRequestConfig {
    autorizar?: () => boolean;
    contextoSigex?: AbortSignal;
    tokenSigex?: string | null;
    repetidaSigex?: boolean;
  }
}

const api = axios.create({ baseURL: '/' });

/** Mantém uma chave opaca por setor na aba para recuperar o acompanhamento após reload. */
function escopoAcompanhamentoDemo(setorId: string): string {
  const chave = 'sigex.acompanhamento.' + setorId;
  const escopo = sessionStorage.getItem(chave);
  if (escopo && /^[0-9a-f]{32}$/.test(escopo)) return escopo;
  const novo = crypto.randomUUID().replaceAll('-', '');
  sessionStorage.setItem(chave, novo);
  return novo;
}

api.interceptors.request.use(config => {
  const auth = useAuthStore();
  const contexto = auth.sinalDaSessao();
  if (contexto.aborted || (config.contextoSigex && config.contextoSigex !== contexto)
      || config.autorizar?.() === false) {
    throw new CanceledError('Operação indisponível para a sessão atual.');
  }
  config.contextoSigex = contexto;
  config.signal ??= contexto;
  const sessao = auth.sessaoSigex;
  if (sessao?.modo === 'demonstracao') {
    const setorId = sessao.setorId;
    if (!setorId || !/^\/api\/acompanhamento(?:\/|$)/.test(config.url ?? '')
        || !auth.pode('fila.operar', { setorId })) {
      throw new CanceledError('Operação indisponível para a sessão atual.');
    }
    config.headers.set('X-Sigex-Demo-Escopo', escopoAcompanhamentoDemo(setorId));
    config.headers.set('X-Sigex-Demo-Identidade', sessao.identidadeId);
    config.autorizar = () => auth.pode('fila.operar', { setorId });
    return config;
  }
  config.tokenSigex = auth.accessToken;
  if (auth.accessToken) config.headers.set('Authorization', 'Bearer ' + auth.accessToken);
  return config;
});

let renovacao: { contexto: AbortSignal; conclusao: Promise<void> } | undefined;

api.interceptors.response.use(response => {
  if (response.config.contextoSigex?.aborted || response.config.autorizar?.() === false) {
    throw new CanceledError('Operação indisponível para a sessão atual.');
  }
  return response;
}, async (error: unknown) => {
  if (!axios.isAxiosError(error) || error.response?.status !== 401) throw error;
  const config = error.config;
  const contexto = config?.contextoSigex;
  const auth = useAuthStore();
  if (!config || config.repetidaSigex || !contexto || contexto.aborted
      || contexto !== auth.sinalDaSessao() || !config.tokenSigex || !auth.institucionalAutenticada) throw error;

  if (config.tokenSigex === auth.accessToken) {
    if (renovacao?.contexto !== contexto) {
      const conclusao = auth.renovarSessao().catch(falha => {
        if (auth.sinalDaSessao() === contexto) void auth.logout(router);
        throw falha;
      }).finally(() => {
        if (renovacao?.contexto === contexto) renovacao = undefined;
      });
      renovacao = { contexto, conclusao };
    }
    await renovacao.conclusao;
  }

  const rota = router.currentRoute.value;
  if (rota.meta.requiresAuth && !permiteRota(auth, rota.path)) {
    await router.replace({ name: 'Acesso negado' });
  }
  // O interceptor de envio verifica novamente tanto a sessão como a capacidade da operação.
  config.repetidaSigex = true;
  return api(config);
});

export default api;
