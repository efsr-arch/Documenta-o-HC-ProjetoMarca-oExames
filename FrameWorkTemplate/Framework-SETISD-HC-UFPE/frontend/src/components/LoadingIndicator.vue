<template>
  <div v-if="isLoading" role="status" aria-label="Carregando" class="fixed inset-0 bg-black/50 z-50 flex items-center justify-center">
    <span class="sr-only">Carregando, aguarde.</span><div aria-hidden="true" class="animate-spin rounded-full h-16 w-16 border-t-4 border-b-4 border-white"></div>
  </div>
</template>

<script setup lang="ts">
import { useUiStore } from '../stores/ui';
import { storeToRefs } from 'pinia';

const uiStore = useUiStore();
const { isLoading } = storeToRefs(uiStore);
</script>
