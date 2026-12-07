import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import type { Router } from 'vue-router';
import axios from 'axios';
import { pode as avaliar, type Capacidade, type RecursoSetorial, type SessaoSigex } from '../domain/acessoSigex';
import { useAcessoSigexDemo } from './acessoSigexDemo';

interface User {
  username: string;
  groups: string[];
  displayName?: string[];
  email?: string[];
  givenName?: string[];
  userPrincipalName?: string[];
  title?: string[];
  department?: string[];
  employeeNumber?: string[];
}

const transporte = axios.create({ baseURL: '/', timeout: 5000 });
const LIMITE_RESTAURACAO_MS = 5000;

function tokenValido(data: { access_token?: unknown } | null): string {
  if (typeof data?.access_token !== 'string' || !data.access_token.trim()) {
    throw new Error('Resposta de autenticação inválida.');
  }
  return data.access_token;
}

async function identificar(token: string, signal: AbortSignal): Promise<User> {
  const { data } = await transporte.get<User>('/api/users/me', {
    signal, headers: { Authorization: 'Bearer ' + token },
  });
  if (typeof data?.username !== 'string' || !data.username.trim()
      || !Array.isArray(data.groups) || !data.groups.every(grupo => typeof grupo === 'string')) {
    throw new Error('Identidade institucional inválida.');
  }
  return data;
}

const ADMIN_GROUP = 'GLO-SEC-HCPE-SETISD';

export const useAuthStore = defineStore('auth', () => {
  const demo = useAcessoSigexDemo();
  const accessToken = ref(localStorage.getItem('accessToken') || null);
  const user = ref<User | null>(null);
  const institucionalAutenticada = computed(() => Boolean(accessToken.value && user.value));
  const isAdmin = computed(() =>
    institucionalAutenticada.value && (user.value?.groups?.includes(ADMIN_GROUP) ?? false),
  );
  const sessaoSigex = computed<SessaoSigex | null>(() => {
    if (demo.sessao) return demo.sessao;
    if (isAdmin.value && user.value) {
      return {
        identidadeId: user.value.username, perfil: 'administrador', setorId: null,
        modo: 'institucional', ativo: true,
      };
    }
    return null;
  });
  const isAuthenticated = computed(() => institucionalAutenticada.value || Boolean(demo.sessao?.ativo));
  const identidadeDaSessao = computed(() => demo.identidade?.id ?? user.value?.username ?? null);
  const avisoRestauracao = ref('');
  let inicializacao: Promise<void> | undefined;
  let contexto = new AbortController();
  let encerramento: Promise<void> | undefined;

  function sinalDaSessao(): AbortSignal {
    return contexto.signal;
  }

  function invalidarContexto(): AbortController {
    contexto.abort();
    contexto = new AbortController();
    return contexto;
  }

  function exigirContexto(atual: AbortController): void {
    if (atual !== contexto || atual.signal.aborted) throw new axios.CanceledError('Sessão alterada.');
  }

  /** Consulta a política compartilhada usando a sessão atual. */
  function pode(capacidade: Capacidade, recurso?: RecursoSetorial): boolean {
    return avaliar(sessaoSigex.value, capacidade, recurso);
  }

  function publicar(token: string, identidade: User, atual: AbortController): void {
    exigirContexto(atual);
    accessToken.value = token;
    user.value = identidade;
    localStorage.setItem('accessToken', token);
  }

  function limpar(): void {
    accessToken.value = null;
    user.value = null;
    localStorage.removeItem('accessToken');
  }

  /** Renova e confirma o principal antes de publicar o novo token. */
  async function renovarSessao(): Promise<void> {
    const atual = contexto;
    const principal = user.value?.username;
    if (!principal || !institucionalAutenticada.value) throw new Error('Sessão institucional ausente.');
    const { data } = await transporte.post('/api/token/refresh', undefined, { signal: atual.signal });
    const token = tokenValido(data);
    const identidade = await identificar(token, atual.signal);
    if (identidade.username !== principal) throw new Error('A identidade institucional foi alterada.');
    publicar(token, identidade, atual);
  }

  async function login(username: string, password: string, rememberMe: boolean): Promise<void> {
    if (demo.sessao) throw new Error('Encerre a sessão demonstrativa antes de entrar na sessão institucional.');
    const atual = invalidarContexto();
    limpar();
    avisoRestauracao.value = '';
    await encerramento;
    exigirContexto(atual);

    const params = new URLSearchParams({ username, password });
    if (rememberMe) params.append('remember_me', 'true');
    const { data } = await transporte.post('/api/login', params, { signal: atual.signal });
    const token = tokenValido(data);
    publicar(token, await identificar(token, atual.signal), atual);
  }

  function entrarNaDemonstracao(identidadeId: string): void {
    if (institucionalAutenticada.value || encerramento) {
      throw new Error('Encerre a sessão institucional antes de entrar na demonstração.');
    }
    demo.entrar(identidadeId);
    invalidarContexto();
    limpar();
    avisoRestauracao.value = '';
  }

  async function logout(router?: Router): Promise<void> {
    const demonstrativa = Boolean(demo.sessao);
    const atual = invalidarContexto();
    demo.sair();
    limpar();
    if (!demonstrativa) {
      encerramento ??= transporte.post('/api/logout').then(() => {}, () => {})
        .finally(() => { encerramento = undefined; });
      if (router) await router.replace({ name: 'Login', query: { aviso: 'sessao' } });
      await encerramento;
      return;
    }
    if (router && atual === contexto) await router.push({ name: 'Login' });
  }

  async function restaurarIdentidade(tokenSalvo: string | null, atual: AbortController): Promise<void> {
    if (tokenSalvo) {
      try {
        publicar(tokenSalvo, await identificar(tokenSalvo, atual.signal), atual);
        return;
      } catch (error) {
        if (!axios.isAxiosError(error) || error.response?.status !== 401) throw error;
        exigirContexto(atual);
      }
    }
    const { data } = await transporte.post('/api/token/refresh', undefined, { signal: atual.signal });
    const token = tokenValido(data);
    publicar(token, await identificar(token, atual.signal), atual);
  }

  /** Compartilha a restauração inicial, com orçamento único para as duas requisições. */
  function initializeAuth(): Promise<void> {
    inicializacao ??= (async () => {
      const atual = contexto;
      const timeout = setTimeout(() => atual.abort(), LIMITE_RESTAURACAO_MS);
      const tokenSalvo = accessToken.value;
      try {
        await restaurarIdentidade(tokenSalvo, atual);
      } catch (error) {
        if (atual !== contexto) return;
        invalidarContexto();
        limpar();
        if (tokenSalvo || !axios.isAxiosError(error) || error.response?.status !== 401) {
          avisoRestauracao.value = 'Não foi possível restaurar a sessão. Entre novamente.';
        }
      } finally {
        clearTimeout(timeout);
      }
    })();
    return inicializacao;
  }

  return {
    accessToken, user, isAuthenticated, institucionalAutenticada, isAdmin,
    sessaoSigex, identidadeDaSessao, pode, login, entrarNaDemonstracao, logout,
    sinalDaSessao, renovarSessao, avisoRestauracao, initializeAuth,
  };
});
