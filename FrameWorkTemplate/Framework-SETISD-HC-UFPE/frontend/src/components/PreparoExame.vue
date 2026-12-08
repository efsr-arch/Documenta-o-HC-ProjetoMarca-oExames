<script setup lang="ts">
import { nextTick, ref } from 'vue';
import { ClipboardDocumentIcon } from '@heroicons/vue/24/outline';
import Button from './Button.vue';
import { useAuthStore } from '../stores/auth';
import { AVISO_PREPARO_DEMONSTRATIVO, DECLARACAO_SEM_PREPARO, type PreparoExame } from '../data/catalogoPreparos';
import { copiarPreparo, formatarPreparo } from '../services/preparoExames';

const props = defineProps<{ nome: string; codigo?: string; preparo?: PreparoExame }>();
const auth = useAuthStore();
const estado = ref<'ocioso' | 'copiando' | 'copiado' | 'falhou'>('ocioso');
const textoManual = ref<HTMLTextAreaElement>();

async function copiar(): Promise<void> {
  if (!auth.pode('preparo.copiar') || !props.preparo || estado.value === 'copiando') return;
  estado.value = 'copiando';
  try {
    await copiarPreparo(props.preparo, navigator.clipboard);
    estado.value = 'copiado';
  } catch {
    estado.value = 'falhou';
    await nextTick();
    textoManual.value?.focus();
    textoManual.value?.select();
  }
}
</script>

<template>
  <article class="min-w-0 space-y-2 break-words rounded-lg border border-[#eee4db] bg-[#faf7f2] p-3 text-sm">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h4 class="min-w-0 font-bold">{{ codigo ? codigo + ' · ' + nome : nome }}</h4>
      <Button v-if="preparo" type="button" :loading="estado === 'copiando'" class="text-xs" :aria-label="'Copiar preparo de ' + nome" @click="copiar">
        <template #icon><ClipboardDocumentIcon class="size-4" aria-hidden="true" /></template>
        Copiar preparo
      </Button>
    </div>

    <template v-if="preparo">
      <p v-if="preparo.validacao === 'demonstrativo'" class="text-xs font-bold text-paper-primary">
        {{ AVISO_PREPARO_DEMONSTRATIVO }}
      </p>
      <p v-if="preparo.tipo === 'sem_preparo_explicito'" class="font-semibold">{{ DECLARACAO_SEM_PREPARO }}</p>
      <p class="whitespace-pre-wrap">{{ preparo.instrucoes }}</p>
      <div v-if="preparo.recomendacoes">
        <p class="font-semibold">Recomendações</p>
        <p class="whitespace-pre-wrap">{{ preparo.recomendacoes }}</p>
      </div>
      <p class="text-xs text-[#776b65]">Fonte · {{ preparo.fonte }}<span v-if="preparo.numero"> · Versão {{ preparo.numero }}</span></p>
      <p v-if="estado === 'copiado'" role="status" class="text-xs font-bold text-[#276547]">Preparo copiado!</p>
      <div v-else-if="estado === 'falhou'" class="space-y-2">
        <p role="alert" class="text-xs font-bold text-paper-primary">Não foi possível copiar. Selecione e copie o texto abaixo manualmente.</p>
        <textarea ref="textoManual" :value="formatarPreparo(preparo)" readonly rows="5"
          aria-label="Texto de preparo para copiar manualmente"
          class="w-full min-w-0 rounded border border-[#ded5ce] bg-white p-2 text-sm" />
      </div>
    </template>
    <p v-else>Nenhum preparo cadastrado para este exame.</p>
  </article>
</template>
