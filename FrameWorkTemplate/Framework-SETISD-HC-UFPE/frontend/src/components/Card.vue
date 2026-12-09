<template>
  <div class="sigex-card">
    <div v-if="$slots.header" class="sigex-card-header"><slot name="header" /></div>
    <div class="p-6"><slot /></div>
    <div v-if="$slots.footer" class="sigex-card-footer"><slot name="footer" /></div>
  </div>
</template>
