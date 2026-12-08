import { createRouter, createWebHistory, type RouteMeta } from 'vue-router';
import type { Capacidade } from '../domain/acessoSigex';
import { useAuthStore } from '../stores/auth';

declare module 'vue-router' {
  interface RouteMeta {
    layout?: 'LoginLayout';
    requiresAuth?: boolean;
    capacidades?: readonly Capacidade[];
    exemploInstitucional?: boolean;
    avisoInstitucional?: boolean;
  }
}

const privada = (...capacidades: Capacidade[]) => ({ requiresAuth: true, capacidades });

const router = createRouter({
  history: createWebHistory(),
  linkActiveClass: 'bg-paper-active-link',
  linkExactActiveClass: 'bg-paper-active-link',
  routes: [
    { path: '/', redirect: '/visao-geral' },
    {
      path: '/login', name: 'Login', component: () => import('../views/Login.vue'),
      meta: { layout: 'LoginLayout' },
    },
    {
      path: '/solicitar-acesso', name: 'Solicitar acesso', component: () => import('../views/SolicitarAcesso.vue'),
      meta: { layout: 'LoginLayout' },
    },
    {
      path: '/visao-geral', name: 'Visão Geral', component: () => import('../views/VisaoGeralAcesso.vue'),
      meta: privada('visao.operacional', 'indicador.agregado'),
    },
    {
      path: '/fila-marcacao', name: 'Fila de Marcação', component: () => import('../views/FilaMarcacao.vue'),
      meta: privada('fila.operar'),
    },
    {
      path: '/fila-espera', name: 'Fila de Espera', component: () => import('../views/FilaEspera.vue'),
      meta: privada('fila.operar'),
    },
    {
      path: '/solicitacoes/:id', name: 'Detalhes da Solicitação', component: () => import('../views/DetalhesSolicitacao.vue'),
      meta: privada('solicitacao.ler'),
    },
    {
      path: '/entradas', name: 'Entradas de Solicitações', component: () => import('../views/EntradasSolicitacoes.vue'),
      meta: privada('solicitacao.importar'),
    },
    {
      path: '/historico', name: 'Histórico', component: () => import('../views/Historico.vue'),
      meta: privada('historico.operacional'),
    },
    {
      path: '/relatorios', name: 'Relatórios', component: () => import('../views/Relatorios.vue'),
      meta: privada('relatorio.gerencial'),
    },
    {
      path: '/coordenacao', name: 'Coordenação', component: () => import('../views/Coordenacao.vue'),
      meta: privada('coordenacao.acessar'),
    },
    {
      path: '/coordenacao/solicitacoes-de-acesso', name: 'Solicitações de acesso',
      component: () => import('../views/SolicitacoesAcesso.vue'),
      meta: privada('acesso.decidir'),
    },
    {
      path: '/coordenacao/equipe', name: 'Equipe', component: () => import('../views/Equipe.vue'),
      meta: { ...privada('equipe.gerenciar'), avisoInstitucional: true },
    },
    {
      path: '/coordenacao/preparos', name: 'Preparos dos exames', component: () => import('../views/PreparosExames.vue'),
      meta: { ...privada('preparo.configurar'), avisoInstitucional: true },
    },
    {
      path: '/coordenacao/prioridade', name: 'Configuração de prioridade',
      component: () => import('../views/ConfigurarPrioridade.vue'),
      meta: { ...privada('prioridade.configurar'), avisoInstitucional: true },
    },
    {
      path: '/administracao', name: 'Administração', component: () => import('../views/AdministracaoSetisd.vue'),
      meta: privada('tecnica.acessar'),
    },
    {
      path: '/configuracoes', name: 'Configurações', component: () => import('../views/Configuracoes.vue'),
      meta: privada('configuracao.institucional'),
    },
    { path: '/componentes', name: 'Componentes', component: () => import('../views/Exemplos.vue') },
    {
      path: '/exemplo', name: 'Exemplo', component: () => import('../views/Pacientes.vue'),
      meta: { requiresAuth: true, exemploInstitucional: true },
    },
    {
      path: '/acesso-negado', name: 'Acesso negado', component: () => import('../views/AcessoNegado.vue'),
      meta: { requiresAuth: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/acesso-negado' },
  ],
});

type DecisaoDeNavegacao = 'permitida' | 'sessao_ausente' | 'acesso_negado';

/** Decide o acesso com os metadados da rota, sem resolver o caminho novamente. */
function decidirAcesso(auth: ReturnType<typeof useAuthStore>, meta: RouteMeta): DecisaoDeNavegacao {
  if (meta.requiresAuth && !auth.isAuthenticated) return 'sessao_ausente';

  if (meta.exemploInstitucional && (!auth.institucionalAutenticada || auth.pode('tecnica.acessar'))) {
    return 'acesso_negado';
  }
  if (meta.avisoInstitucional && auth.institucionalAutenticada) return 'permitida';
  if (meta.capacidades && !meta.capacidades.some(capacidade => auth.pode(capacidade))) {
    return 'acesso_negado';
  }
  return 'permitida';
}

/** Aplica aos links do layout a mesma decisão que será usada na navegação. */
export function permiteRota(auth: ReturnType<typeof useAuthStore>, path: string): boolean {
  return decidirAcesso(auth, router.resolve(path).meta) === 'permitida';
}

router.beforeEach(async to => {
  const auth = useAuthStore();
  const restauracao = auth.initializeAuth();
  if (to.meta.requiresAuth && !auth.isAuthenticated) await restauracao;

  switch (decidirAcesso(auth, to.meta)) {
    case 'sessao_ausente': return { name: 'Login', query: { aviso: 'sessao' } };
    case 'acesso_negado': return { name: 'Acesso negado' };
    case 'permitida': return true;
  }
});

export default router;
