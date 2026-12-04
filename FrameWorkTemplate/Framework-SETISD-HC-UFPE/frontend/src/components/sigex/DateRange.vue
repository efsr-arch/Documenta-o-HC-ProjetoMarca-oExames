<script setup lang="ts">
import { computed } from 'vue'

const start = defineModel<string>('start', { required: true })
const end = defineModel<string>('end', { required: true })
defineProps<{ dimension: string }>()
const emit = defineEmits<{ apply: [] }>()
const invalid = computed(() => Boolean(start.value && end.value && start.value > end.value))
const recife = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Recife', dateStyle: 'short' })

function shortcut(event: Event) {
  const node = event.target as HTMLSelectElement
  const today = recife.format(new Date())
  const date = new Date(`${today}T12:00:00Z`)
  const [year, month] = today.split('-').map(Number)
  if (node.value === 'clear') {
    start.value = ''
    end.value = ''
  } else if (node.value === 'last-month') {
    start.value = new Date(Date.UTC(year, month - 2, 1, 12)).toISOString().slice(0, 10)
    end.value = new Date(Date.UTC(year, month - 1, 0, 12)).toISOString().slice(0, 10)
  } else if (node.value === 'month' || node.value === 'year') {
    start.value = node.value === 'month' ? `${today.slice(0, 7)}-01` : `${year}-01-01`
    end.value = today
  } else if (node.value) {
    date.setUTCDate(date.getUTCDate() - Number(node.value) + 1)
    start.value = date.toISOString().slice(0, 10)
    end.value = today
  }
  node.value = ''
  if (!invalid.value) emit('apply')
}
</script>

<template>
  <fieldset class="sigex-date">
    <legend>{{ dimension }}</legend>
    <div class="sigex-controls">
      <label>Data inicial<input v-model="start" type="date" :aria-invalid="invalid"></label>
      <label>Data final<input v-model="end" type="date" :aria-invalid="invalid"></label>
      <label>Atalho<select @change="shortcut">
        <option value="">Personalizado</option>
        <option value="1">Hoje</option><option value="7">Últimos 7 dias</option>
        <option value="30">Últimos 30 dias</option><option value="90">Últimos 90 dias</option>
        <option value="month">Este mês</option><option value="last-month">Mês anterior</option>
        <option value="year">Este ano</option><option value="clear">Limpar datas</option>
      </select></label>
    </div>
    <p v-if="invalid" class="sigex-error" role="alert">A data inicial deve anteceder a data final.</p>
  </fieldset>
</template>
