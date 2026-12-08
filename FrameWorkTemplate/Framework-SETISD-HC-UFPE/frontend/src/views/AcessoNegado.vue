<script setup lang="ts">
import Card from '../components/Card.vue';
import { useAuthStore } from '../stores/auth';

const auth = useAuthStore();
</script>

<template>
  <Card>
    <h1 class="text-2xl font-bold text-paper-text">Acesso negado</h1>
    <p class="mt-2 text-sm text-stone-600" role="alert">Sua sessão não tem permissão para acessar esta área.</p>
    <RouterLink
      v-if="auth.pode('visao.operacional') || auth.pode('indicador.agregado')"
      to="/visao-geral"
      class="mt-4 inline-flex rounded-lg border border-paper-primary px-4 py-2 text-sm font-semibold text-paper-primary"
    >
      Voltar à Visão Geral
    </RouterLink>
  </Card>
</template>
