<script setup lang="ts">
import { computed } from 'vue';
import Card from '../components/Card.vue';
import { setoresDemo } from '../data/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';

const auth = useAuthStore();
const setor = computed(() => setoresDemo.find(item => item.id === auth.sessaoSigex?.setorId));
</script>

<template>
  <section class="space-y-5" aria-labelledby="titulo-coordenacao">
    <h1 id="titulo-coordenacao" class="text-2xl font-bold text-paper-text">Coordenação</h1>
    <Card>
      <h2 class="text-lg font-semibold text-paper-text">{{ setor?.nome }}</h2>
      <p class="mt-2 text-sm text-stone-600">A supervisão demonstrativa está limitada a este setor.</p>
      <RouterLink
        v-if="auth.pode('acesso.decidir')"
        :to="{ name: 'Solicitações de acesso' }"
        class="mt-4 mr-3 inline-flex rounded-lg bg-paper-primary px-4 py-2 text-sm font-semibold text-white"
      >
        Solicitações de acesso
      </RouterLink>
      <RouterLink
        v-if="auth.pode('equipe.gerenciar')"
        :to="{ name: 'Equipe' }"
        class="mt-4 mr-3 inline-flex rounded-lg bg-paper-primary px-4 py-2 text-sm font-semibold text-white"
      >
        Equipe
      </RouterLink>
      <RouterLink
        v-if="auth.pode('preparo.configurar')"
        :to="{ name: 'Preparos dos exames' }"
        class="mt-4 mr-3 inline-flex rounded-lg bg-paper-primary px-4 py-2 text-sm font-semibold text-white"
      >
        Preparos dos exames
      </RouterLink>
      <RouterLink
        v-if="auth.pode('prioridade.configurar')"
        :to="{ name: 'Configuração de prioridade' }"
        class="mt-4 mr-3 inline-flex rounded-lg bg-paper-primary px-4 py-2 text-sm font-semibold text-white"
      >
        Configuração de prioridade
      </RouterLink>
      <RouterLink
        v-if="auth.pode('relatorio.gerencial')"
        to="/relatorios"
        class="mt-4 inline-flex rounded-lg bg-paper-primary px-4 py-2 text-sm font-semibold text-white"
      >
        Consultar relatórios gerenciais
      </RouterLink>
    </Card>
  </section>
</template>
