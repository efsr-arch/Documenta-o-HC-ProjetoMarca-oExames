<script setup lang="ts">
defineProps<{ valor: number | null; textoAusente?: string }>();

const numero = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
</script>

<template>
  <div v-if="valor !== null" class="min-w-24 space-y-1">
    <strong class="block text-sm text-paper-primary">{{ numero.format(valor) }}/100</strong>
    <div class="h-2 overflow-hidden rounded-full bg-[#efe2d8]" aria-hidden="true">
      <div class="h-full rounded-full bg-gradient-to-r from-[#eab66f] via-[#d35137] to-[#a71f2a]" :style="{ width: valor + '%' }"></div>
    </div>
    <div class="flex justify-between gap-1 text-[10px] text-stone-600" aria-hidden="true">
      <span v-for="marca in [0, 20, 40, 60, 80, 100]" :key="marca">{{ marca }}</span>
    </div>
  </div>
  <p v-else class="text-sm font-semibold text-stone-700">{{ textoAusente ?? 'Incompleta · conferir' }}</p>
</template>
