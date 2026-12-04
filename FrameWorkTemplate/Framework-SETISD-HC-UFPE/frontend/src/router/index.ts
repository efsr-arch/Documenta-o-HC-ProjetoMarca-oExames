import { createRouter, createWebHistory, NavigationGuardNext } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import SigexQueue from '../views/SigexQueue.vue';
import SigexItem from '../views/SigexItem.vue';
import SigexIntake from '../views/SigexIntake.vue';
import SigexMonitor from '../views/SigexMonitor.vue';
import SigexAdmin from '../views/SigexAdmin.vue';
import Login from '../views/Login.vue';
import Configuracoes from '../views/Configuracoes.vue';

import Exemplos from '../views/Exemplos.vue';
import Pacientes from '../views/Pacientes.vue';

const routes = [
  {
    path: '/',
    redirect: '/visao-geral',
  },
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: { layout: 'LoginLayout' },
  },
  {
    path: '/visao-geral',
    name: 'Visão Geral',
    component: SigexMonitor,
    meta: { requiresAuth: true },
  },
  {
    path: '/fila-marcacao',
    name: 'Fila de Marcação',
    component: SigexQueue,
    meta: { requiresAuth: true },
  },
  {
    path: '/fila-espera',
    name: 'Fila de Espera',
    component: SigexQueue,
    meta: { requiresAuth: true },
  },
  {
    path: '/solicitacoes/:id',
    name: 'Detalhes da Solicitação',
    component: SigexItem,
    meta: { requiresAuth: true },
  },
  {
    path: '/entradas',
    name: 'Entradas de Solicitações',
    component: SigexIntake,
    meta: { requiresAuth: true },
  },
  {
    path: '/historico',
    name: 'Histórico',
    component: SigexMonitor,
    meta: { requiresAuth: true },
  },
  {
    path: '/relatorios',
    name: 'Relatórios',
    component: SigexMonitor,
    meta: { requiresAuth: true },
  },
  {
    path: '/administracao',
    name: 'Administração',
    component: SigexAdmin,
    meta: { requiresAuth: true },
  },

  // Rotas originais do framework, preservadas.
  {
    path: '/componentes',
    name: 'Componentes',
    component: Exemplos,
  },
  {
    path: '/exemplo',
    name: 'Exemplo',
    component: Pacientes,
    meta: { requiresAuth: true },
  },
  {
    path: '/configuracoes',
    name: 'Configurações',
    component: Configuracoes,
    meta: { requiresAuth: true },
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
  linkActiveClass: 'bg-paper-active-link',
  linkExactActiveClass: 'bg-paper-active-link',
});

router.beforeEach((to, _from, next: NavigationGuardNext) => {
  // Pinia store must be used inside a function to ensure it's initialized
  const authStore = useAuthStore();

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'Login' });
  } else {
    next();
  }
});

export default router;
