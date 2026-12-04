<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/vue/24/outline';
import { limitarPagina, paginasVisiveis } from '../data/paginacao';

const props = defineProps<{ pagina: number; total: number; rotulo: string }>();
const emit = defineEmits<{ 'update:pagina': [pagina: number] }>();
const ultima = computed(() => Math.max(1, props.total));
const atual = computed(() => limitarPagina(props.pagina, ultima.value));
const numeros = computed(() => paginasVisiveis(atual.value, ultima.value));
const destino = ref(String(atual.value));

watch([atual, ultima], () => { destino.value = String(atual.value); });

function navegar(pagina: number): void {
  const proxima = limitarPagina(pagina, ultima.value);
  destino.value = String(proxima);
  emit('update:pagina', proxima);
}
</script>

<template>
  <nav class="paginacao" :aria-label="rotulo">
    <div class="controles">
      <button type="button" class="pagina" aria-label="Página anterior" :disabled="atual === 1" @click="navegar(atual - 1)">
        <ChevronLeftIcon class="seta" aria-hidden="true" />
      </button>
      <template v-for="numero in numeros" :key="numero">
        <button v-if="typeof numero === 'number'" type="button" class="pagina"
          :aria-current="atual === numero ? 'page' : undefined"
          :aria-label="'Página ' + numero" @click="navegar(numero)">{{ numero }}</button>
        <span v-else class="reticencias" aria-hidden="true">…</span>
      </template>
      <button type="button" class="pagina" aria-label="Próxima página" :disabled="atual === ultima" @click="navegar(atual + 1)">
        <ChevronRightIcon class="seta" aria-hidden="true" />
      </button>
    </div>
    <div class="controles">
      <span role="status">Página {{ atual }} de {{ ultima }}</span>
      <form v-if="ultima > 1" class="destino" @submit.prevent="navegar(Number(destino))">
        <input v-model="destino" type="number" step="1" :min="1" :max="ultima" required aria-label="Ir para a página">
        <button type="submit" class="pagina">Ir</button>
      </form>
    </div>
  </nav>
</template>

<style scoped>
.paginacao, .controles {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}

.paginacao { column-gap: 12px; font-size: 11px; }
.pagina, .destino input {
  min-width: 28px;
  min-height: 30px;
  border: 1px solid #ded5ce;
  border-radius: 8px;
  background: #fffdfa;
  color: var(--color-paper-primary);
  font: inherit;
  padding: 3px 6px;
}

.pagina { display: inline-grid; place-items: center; font-weight: 700; cursor: pointer; }
.pagina:hover:not(:disabled) { background: #f7e8df; }
.pagina:disabled { opacity: .4; cursor: default; }
.pagina[aria-current='page'] { color: white; border-color: var(--color-paper-primary); background: var(--color-paper-primary); }
.pagina[aria-current='page']:hover { background: var(--color-paper-primary-hover); }
.pagina:focus-visible, .destino input:focus-visible { outline: 2px solid var(--color-paper-primary); outline-offset: 1px; }
.seta { width: 13px; height: 13px; }
.reticencias { padding-inline: 2px; }
.destino { display: inline-flex; gap: 4px; max-width: 100%; }
.destino input { width: 64px; color: #514843; }
</style>
