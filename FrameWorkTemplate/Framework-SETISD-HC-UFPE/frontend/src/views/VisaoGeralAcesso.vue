<script setup lang="ts">
import { defineAsyncComponent } from 'vue';
import { useAuthStore } from '../stores/auth';
import Card from '../components/Card.vue';
import { indicadoresAgregadosDemo } from '../services/visaoGeralService';

const auth = useAuthStore();
const VisaoOperacional = defineAsyncComponent(() => import('./VisaoGeral.vue'));
</script>

<template>
  <VisaoOperacional v-if="auth.pode('visao.operacional')" />
  <section v-else-if="auth.pode('indicador.agregado')" class="space-y-5" aria-labelledby="titulo-indicadores">
    <h1 id="titulo-indicadores" class="text-2xl font-bold text-paper-text">Indicadores agregados</h1>
    <template v-if="auth.sessaoSigex?.modo === 'demonstracao'">
      <p class="text-sm text-stone-600">Totais da base sintética por situação.</p>
      <dl class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card v-for="item in indicadoresAgregadosDemo" :key="item.id">
          <dt class="text-sm font-semibold text-paper-text">{{ item.titulo }}</dt>
          <dd class="mt-2 text-2xl font-bold text-paper-primary">{{ item.valor }}</dd>
        </Card>
      </dl>
    </template>
    <Card v-else>
      <p class="text-sm text-stone-600">Ainda não há indicadores institucionais disponíveis para esta sessão.</p>
    </Card>
  </section>
</template>
