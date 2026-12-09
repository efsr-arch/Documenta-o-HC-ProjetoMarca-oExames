<template>
  <button
    :class="[buttonClass, { 'cursor-not-allowed': loading }]"
    :disabled="loading || disabled"
    :aria-busy="loading || undefined"
    class="sigex-button inline-flex items-center justify-center font-bold py-2 px-4 transition-colors duration-150"
  >

    <span v-if="loading" aria-hidden="true" class="h-4 w-4 animate-spin rounded-full border-2 border-current border-r-transparent"></span>
    <span v-else-if="$slots.icon" aria-hidden="true">
      <slot name="icon"></slot>
    </span>
    <slot></slot>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps({
  variant: {
    type: String,
    default: 'primary',
  },
  disabled: {
    type: Boolean,
    default: false,
  },
  loading: {
    type: Boolean,
    default: false,
  },
});

const buttonClass = computed(() => {
  if (props.disabled || props.loading) {
    return 'bg-paper-disabled text-gray-500';
  }
  switch (props.variant) {
    case 'primary':
      return 'bg-paper-primary hover:bg-paper-primary-hover text-white';
    case 'info':
      return 'bg-[#e5edf7] hover:bg-[#d4e2f1] text-[#305875]';
    case 'success':
      return 'bg-[#e1f1e7] hover:bg-[#c9e6d5] text-[#205337]';
    case 'warning':
      return 'bg-[#fff0d9] hover:bg-[#f8e0b9] text-[#79501d]';
    case 'danger':
      return 'bg-[#a52d32] hover:bg-[#842329] text-white';
    default:
      return 'bg-paper-default hover:bg-paper-default-hover text-white';
  }
});


</script>