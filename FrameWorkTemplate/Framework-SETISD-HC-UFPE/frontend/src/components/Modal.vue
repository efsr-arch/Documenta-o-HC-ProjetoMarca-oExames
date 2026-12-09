<template>
  <teleport to="body">
    <dialog ref="dialog" :aria-labelledby="tituloId" class="sigex-dialog" @keydown.tab="conterFoco" @cancel.prevent="close" @click="fecharFora">
      <div class="sigex-dialog-content">
        <header class="flex items-center justify-between gap-4 border-b border-[#dfd2c5] px-6 py-4">
          <h2 :id="tituloId" class="text-xl font-bold text-[#482225]"><slot name="header">Título do Modal</slot></h2>
          <button type="button" aria-label="Fechar janela" @click="close" class="rounded-lg p-2 text-stone-600 hover:bg-stone-100"><XMarkIcon class="h-6 w-6" /></button>
        </header>
        <div class="px-6 py-6 text-stone-700 leading-relaxed"><slot /></div>
        <footer v-if="$slots.footer" class="flex flex-wrap justify-end gap-3 border-t border-[#dfd2c5] px-6 py-4"><slot name="footer" /></footer>
      </div>
    </dialog>
  </teleport>
</template>
<script setup lang="ts">
import { onMounted, onUnmounted, ref, useId, watch } from 'vue';
import { XMarkIcon } from '@heroicons/vue/24/outline';
const props = defineProps({ show: { type: Boolean, default: false } });
const emit = defineEmits(['close']);
const dialog = ref<HTMLDialogElement | null>(null);
const tituloId = useId();
const close = () => emit('close');
function conterFoco(event: KeyboardEvent) {
  const elementos = Array.from(dialog.value?.querySelectorAll<HTMLElement>('button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex="0"]') || []).filter(el => el.getClientRects().length);
  const primeiro = elementos[0];
  const ultimo = elementos[elementos.length - 1];
  if (!primeiro) return;
  if (event.shiftKey && document.activeElement === primeiro) { event.preventDefault(); ultimo.focus(); }
  else if (!event.shiftKey && document.activeElement === ultimo) { event.preventDefault(); primeiro.focus(); }
}
function sincronizar() {
  if (props.show && !dialog.value?.open) dialog.value?.showModal();
  if (!props.show && dialog.value?.open) dialog.value.close();
}
function fecharFora(event: MouseEvent) {
  if (!dialog.value || event.target !== dialog.value) return;
  const area = dialog.value.getBoundingClientRect();
  if (event.clientX < area.left || event.clientX > area.right || event.clientY < area.top || event.clientY > area.bottom) close();
}
watch(() => props.show, sincronizar, { flush: 'post' });
onMounted(sincronizar);
onUnmounted(() => dialog.value?.close());
</script>
<style scoped>
.sigex-dialog { margin: auto; width: min(32rem, calc(100vw - 2rem)); max-height: calc(100dvh - 2rem); padding: 0; border: 1px solid var(--sigex-border); border-radius: 16px; background: var(--sigex-surface); color: var(--color-paper-text); overflow-y: auto; }
.sigex-dialog::backdrop { background: rgb(48 29 30 / .55); }
.sigex-dialog-content { min-width: 0; }
</style>
