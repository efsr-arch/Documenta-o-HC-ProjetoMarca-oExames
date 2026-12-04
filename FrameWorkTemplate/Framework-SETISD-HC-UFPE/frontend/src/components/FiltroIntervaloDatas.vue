<script setup lang="ts">
import { ref, watch } from 'vue';
import { CalendarDaysIcon } from '@heroicons/vue/24/outline';
import { dataCivilValida, formatarDataCivil, intervaloValido } from '../data/intervaloDatas';

const props = defineProps<{ dataInicial?: string; dataFinal?: string }>();
const emit = defineEmits<{
  'update:dataInicial': [valor: string];
  'update:dataFinal': [valor: string];
}>();
const campos = [
  { chave: 'dataInicial', rotulo: 'Data inicial' },
  { chave: 'dataFinal', rotulo: 'Data final' },
] as const;
const erro = ref('');
watch(() => [props.dataInicial, props.dataFinal], () => { erro.value = ''; });

function alterar(evento: Event, chave: 'dataInicial' | 'dataFinal'): void {
  const input = evento.target as HTMLInputElement;
  const calendario = input.type === 'date';
  const texto = input.value.trim();
  const valor = calendario ? texto : texto.split('/').reverse().join('-');
  if (valor && (!dataCivilValida(valor) || (!calendario && !/^\d{2}\/\d{2}\/\d{4}$/.test(texto)))) {
    erro.value = 'Informe uma data válida em DD/MM/AAAA.';
  } else if (!intervaloValido({ ...props, [chave]: valor })) {
    erro.value = 'A data final deve ser igual ou posterior à inicial.';
  } else {
    erro.value = '';
    if (chave === 'dataInicial') emit('update:dataInicial', valor);
    else emit('update:dataFinal', valor);
    return;
  }
  const anterior = props[chave] || '';
  input.value = calendario ? anterior : formatarDataCivil(anterior);
}
</script>

<template>
  <fieldset class="intervalo min-w-0" aria-label="Intervalo de datas">
    <div class="flex flex-wrap gap-3">
      <div v-for="campo in campos" :key="campo.chave" class="relative">
        <label class="grid gap-1 text-xs font-semibold text-[#5C534E]">
          {{ campo.rotulo }}
          <input type="text" placeholder="DD/MM/AAAA" maxlength="10" autocomplete="off"
            class="campo" :value="formatarDataCivil(props[campo.chave] || '')"
            @change="alterar($event, campo.chave)" />
        </label>
        <label class="calendario" :title="'Selecionar ' + campo.rotulo.toLowerCase()">
          <CalendarDaysIcon class="size-4" aria-hidden="true" />
          <input type="date" lang="pt-BR" :aria-label="'Selecionar ' + campo.rotulo.toLowerCase()"
            :value="props[campo.chave] || ''"
            :min="campo.chave === 'dataFinal' ? dataInicial : undefined"
            :max="campo.chave === 'dataInicial' ? dataFinal : undefined"
            @click="($event.target as HTMLInputElement).showPicker?.()"
            @change="alterar($event, campo.chave)" />
        </label>
      </div>
    </div>
    <p v-if="erro || !intervaloValido(props)" role="alert" class="mt-1 text-xs text-paper-primary">
      {{ erro || 'Corrija ou limpe o intervalo de datas.' }}
    </p>
  </fieldset>
</template>

<style scoped>
.intervalo { grid-column: 1 / -1; }
.campo { width: 8.5rem; height: var(--altura-filtro-data, 42px); border: 1px solid #decfc0; border-radius: 9px; background: white; padding: 0 2rem 0 .6rem; font-size: 12px; font-weight: 400; }
.calendario { position: absolute; right: .25rem; bottom: calc((var(--altura-filtro-data, 42px) - 2rem) / 2); display: grid; place-items: center; height: 2rem; width: 1.65rem; color: var(--color-paper-primary); }
.calendario input { position: absolute; inset: 0; width: 100%; opacity: 0; cursor: pointer; }
.campo:focus-visible, .calendario:focus-within { outline: 2px solid var(--color-paper-primary); }
</style>
