<template>
  <component :is="layout" />
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router';
const route = useRoute();

import { computed } from 'vue';
import DefaultLayout from './layouts/DefaultLayout.vue';
import LoginLayout from './layouts/LoginLayout.vue';

const layout = computed(() => {
  return route.meta.layout === 'LoginLayout' ? LoginLayout : DefaultLayout;
});

</script>
