<script setup lang="ts">
import { defineAsyncComponent, onMounted, ref, watch } from 'vue';
import { useAuthStore } from '../stores/auth';
import Card from '../components/Card.vue';
import { indicadoresAgregadosDemo } from '../services/visaoGeralService';
import { indicadoresService, type IndicadoresAgregados } from '../services/indicadoresService';

const auth = useAuthStore();
const VisaoOperacional = defineAsyncComponent(() => import('./VisaoGeral.vue'));
const agregados = ref<IndicadoresAgregados | null>(null);
const erro = ref('');

async function carregar() {
  agregados.value = null; erro.value = '';
  if (!auth.pode('indicador.agregado') || auth.sessaoSigex?.modo === 'demonstracao') return;
  try { agregados.value = await indicadoresService.agregados(); }
  catch { erro.value = 'Não foi possível carregar os indicadores institucionais.'; }
}
onMounted(carregar);
watch(() => auth.sessaoSigex, carregar);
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
    <template v-else>
      <p v-if="erro" role="status" class="text-sm text-red-700">{{ erro }}</p>
      <dl v-else-if="agregados" class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card>
          <dt class="text-sm font-semibold text-paper-text">Solicitações</dt>
          <dd class="mt-2 text-2xl font-bold text-paper-primary">{{ agregados.total_solicitacoes }}</dd>
        </Card>
        <Card>
          <dt class="text-sm font-semibold text-paper-text">Pendências abertas</dt>
          <dd class="mt-2 text-2xl font-bold text-paper-primary">{{ agregados.pendencias_abertas }}</dd>
        </Card>
        <Card v-for="(qtd, status) in agregados.por_status" :key="String(status)">
          <dt class="text-sm font-semibold text-paper-text">Status: {{ status }}</dt>
          <dd class="mt-2 text-2xl font-bold text-paper-primary">{{ qtd }}</dd>
        </Card>
      </dl>
      <Card v-else>
        <p class="text-sm text-stone-600">Carregando indicadores...</p>
      </Card>
    </template>
  </section>
</template>
