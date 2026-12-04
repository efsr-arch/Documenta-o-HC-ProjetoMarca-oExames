<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import api from '../services/api'
import DateRange from '../components/sigex/DateRange.vue'
import { base, dateText, feedback, statusLabel, type Page } from '../services/sigex'

type Series = { period: string; received: number; aghu: number; capacity: number }
type Event = {id: number; action: string; actor: string; resource: string; created_at: string; before: Record<string, unknown> | null; after: Record<string, unknown> | null}
type Report = {
  current: Record<string, number>; closing_stock: Record<string, number>; metrics: Record<string, number | null>
  series: Series[]; generated_at?: string; events?: Record<string, number>; by_exam?: Record<string, number>; by_unit?: Record<string, number>
  comparison?: { filters: { start?: string; end?: string }; metrics: Record<string, number | null>; series: Series[] }
}
const route = useRoute()
const history = computed(() => route.path === '/historico')
const overview = computed(() => route.path === '/visao-geral')
const start = ref('')
const end = ref('')
const compareStart = ref('')
const compareEnd = ref('')
const unit = ref('')
const exam = ref('')
const action = ref('')
const page = ref(1)
const result = ref<Report | null>(null)
const events = ref<Page<Event> | null>(null)
const error = ref('')
const busy = ref(false)
const filters = ref<Record<string, string | number | undefined>>({})
const metrics: Record<string, string> = {
  received_requests: 'Solicitações na origem', received_items: 'Itens solicitados', imported: 'Itens recebidos pelo SIGEx', confirmed: 'Aceites confirmados',
  aghu: 'Registros no AGHU', planned: 'Realizações previstas na agenda atual', attended: 'Comparecimentos',
  no_show: 'Ausências', canceled: 'Agendamentos cancelados', rescheduled: 'Reagendamentos', contacts: 'Contatos',
  prep_sent: 'Preparos enviados', attendance_rate: 'Comparecimento (%)', no_show_rate: 'Ausência (%)',
  mean_wait: 'Espera média (dias)', median_wait: 'Espera mediana (dias)',
  mean_registration: 'Tempo até registro (dias)', capacity: 'Capacidade local', occupied: 'Vagas preenchidas',
  available: 'Capacidade livre', occupancy: 'Ocupação histórica no período (%)', reused: 'Vagas reaproveitadas',
}
const primary = ['received_requests', 'aghu', 'attended', 'no_show', 'capacity', 'occupancy']
const comparisonRows = computed(() => primary.map(key => {
  const current = result.value?.metrics[key] ?? null
  const previous = result.value?.comparison?.metrics[key] ?? null
  return { key, current, previous, difference: current === null || previous === null ? null : Math.round((current - previous) * 10) / 10 }
}))
const overviewLabels = ['marcacao', 'espera', 'conferencia', 'confirmada', 'agendada']
const max = computed(() => Math.max(1, ...(result.value?.series.map(row => row.received) || [])))
let requestId = 0

async function load(reset = true) {
  if (start.value && end.value && start.value > end.value) return
  if (reset) page.value = 1
  const operation = ++requestId
  error.value = ''
  busy.value = true
  const params = {
    start: start.value || undefined, end: end.value || undefined,
    compare_start: compareStart.value || undefined, compare_end: compareEnd.value || undefined,
  }
  try {
    if (history.value) {
      const { data } = await api.get<Page<Event>>(`${base}/events`, { params: { ...params, action: action.value || undefined, page: page.value } })
      if (operation === requestId) events.value = data
    } else {
      const applied = overview.value ? params : { ...params, unit: unit.value || undefined, exam: exam.value || undefined }
      const { data } = await api.get<Report>(`${base}/${overview.value ? 'overview' : 'reports'}`, { params: applied })
      if (operation === requestId) {
        filters.value = applied
        result.value = data
      }
    }
  } catch (cause) {
    if (operation === requestId) error.value = feedback(cause)
  } finally {
    if (operation === requestId) busy.value = false
  }
}
function clear() {
  start.value = end.value = compareStart.value = compareEnd.value = unit.value = exam.value = action.value = ''
  result.value = events.value = null
  void load()
}
async function download(format: 'csv' | 'pdf') {
  try {
    const { data } = await api.get<Blob>(`${base}/reports`, {params: { ...filters.value, export: format }, responseType: 'blob'})
    const url = URL.createObjectURL(data)
    const link = document.createElement('a')
    link.href = url
    link.download = `sigex-relatorio.${format}`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch { error.value = 'Não foi possível exportar o relatório.' }
}
watch(() => route.path, clear, { immediate: true })
</script>

<template>
  <section class="sigex-page">
    <div class="sigex-head">
      <h1>{{ history ? 'Histórico e auditoria' : overview ? 'Visão Geral' : 'Relatórios' }}</h1>
      <p class="sigex-description">{{ history ? 'Consulte as operações registradas no SIGEx-HC.' : overview ? 'Acompanhe as filas e a atividade da marcação.' : 'Analise demanda, comparecimento e aproveitamento da capacidade local.' }}</p>
    </div>
    <form class="sigex-panel sigex-no-print" @submit.prevent="load()">
      <DateRange v-model:start="start" v-model:end="end" :dimension="history ? 'Data da operação' : 'Período dos indicadores'" @apply="load()" />
      <DateRange v-if="!overview && !history" v-model:start="compareStart" v-model:end="compareEnd" dimension="Período comparativo" @apply="load()" />
      <div class="sigex-controls">
        <label v-if="history">Operação<input v-model="action" maxlength="80"></label>
        <template v-if="!overview && !history">
          <label>Unidade solicitante<input v-model="unit" maxlength="250"></label><label>Código do exame<input v-model="exam" maxlength="100"></label>
        </template>
        <button type="submit" class="sigex-primary" :disabled="busy">Aplicar filtros</button>
        <button type="button" @click="clear">Limpar filtros</button>
      </div>
    </form>
    <p v-if="error" class="sigex-error" role="alert">{{ error }}</p>
    <p v-if="busy" role="status">Carregando dados…</p>
    <section v-if="history && events" class="sigex-panel">
      <h2>Operações registradas</h2>
      <p v-if="!events.items.length">Nenhum evento corresponde aos filtros.</p>
      <table v-else class="sigex-table sigex-list">
        <thead><tr><th>Data e hora</th><th>Operação</th><th>Responsável</th><th>Registro</th></tr></thead>
        <tbody><tr v-for="event in events.items" :key="event.id">
          <td>{{ dateText(event.created_at) }}</td><td>{{ event.action.toLowerCase().replaceAll('_', ' ') }}</td>
          <td>{{ event.actor }}</td><td>
            <RouterLink v-if="event.resource.startsWith('item:')" :to="`/solicitacoes/${event.resource.slice(5)}`">Item {{ event.resource.slice(5) }}</RouterLink>
            <span v-else>{{ event.resource }}</span>
            <details v-if="event.before?.status || event.after?.status"><summary>Estados</summary>
              {{ statusLabel[String(event.before?.status)] || '—' }} → {{ statusLabel[String(event.after?.status)] || '—' }}
            </details>
          </td>
        </tr></tbody>
      </table>
      <div class="sigex-pager" v-if="events.total > events.page_size">
        <button :disabled="page <= 1" @click="page--; load(false)">Anterior</button><span>Página {{ page }}</span>
        <button :disabled="page * events.page_size >= events.total" @click="page++; load(false)">Próxima</button>
      </div>
    </section>
    <template v-if="!history && result">
      <section v-if="overview" class="sigex-panel">
        <h2>Situação atual</h2>
        <dl class="sigex-metrics">
          <div v-for="key in overviewLabels" :key="key"><dt>{{ statusLabel[key] }}</dt><dd>{{ result.current[key] ?? 0 }}</dd></div>
        </dl>
      </section>
      <section class="sigex-panel">
        <div class="sigex-pager">
          <div><h2>Indicadores do período</h2>
            <p class="sigex-description">{{ filters.start || 'Desde o início' }} até {{ filters.end || 'sem data final' }}<span v-if="filters.unit"> · Unidade {{ filters.unit }}</span><span v-if="filters.exam"> · Exame {{ filters.exam }}</span></p>
            <p v-if="result.generated_at" class="sigex-muted">Gerado em {{ dateText(result.generated_at) }}</p>
          </div>
          <div v-if="!overview" class="sigex-controls sigex-no-print">
            <button @click="download('csv')">Baixar CSV</button><button @click="download('pdf')">Baixar PDF</button>
          </div>
        </div>
        <dl class="sigex-metrics mt-4">
          <div v-for="key in primary" :key="key"><dt>{{ metrics[key] }}</dt><dd>{{ result.metrics[key] ?? '—' }}</dd></div>
        </dl>
      </section>
      <section v-if="!overview && result.comparison" class="sigex-panel">
        <h2>Comparação entre períodos</h2>
        <p class="sigex-description">{{ result.comparison.filters.start || 'Desde o início' }} até {{ result.comparison.filters.end || 'sem data final' }}</p>
        <table class="sigex-table sigex-list">
          <thead><tr><th>Indicador</th><th>Período atual</th><th>Comparativo</th><th>Variação</th></tr></thead>
          <tbody><tr v-for="row in comparisonRows" :key="row.key">
            <th scope="row">{{ metrics[row.key] }}</th><td>{{ row.current ?? '—' }}</td>
            <td>{{ row.previous ?? '—' }}</td><td>{{ row.difference ?? '—' }}</td>
          </tr></tbody>
        </table>
      </section>
      <section class="sigex-panel" v-if="!overview">
        <h2>Indicadores detalhados</h2>
        <dl class="sigex-metrics">
          <div v-for="key in Object.keys(metrics).filter(key => !primary.includes(key))" :key="key"><dt>{{ metrics[key] }}</dt><dd>{{ result.metrics[key] ?? '—' }}</dd></div>
        </dl>
      </section>
      <div class="sigex-subsections">
        <section class="sigex-panel">
          <h2>Evolução de itens solicitados</h2>
          <p v-if="!result.series.length">Sem observações no período selecionado.</p>
          <div v-else class="sigex-chart">
            <div v-for="row in result.series" :key="row.period" class="sigex-chart-row">
              <span>{{ row.period }}</span><meter :value="row.received" :max="max" :aria-label="`Itens no período ${row.period}`" :title="`${row.received} itens`"></meter><strong>{{ row.received }}</strong>
            </div>
          </div>
          <details v-if="result.series.length" open>
            <summary>Série completa</summary>
            <table class="sigex-table sigex-list">
              <thead><tr><th>Período</th><th>Itens</th><th>AGHU</th><th>Capacidade</th></tr></thead>
              <tbody><tr v-for="row in result.series" :key="row.period">
                <td>{{ row.period }}</td><td data-label="Itens">{{ row.received }}</td><td data-label="AGHU">{{ row.aghu }}</td><td data-label="Capacidade">{{ row.capacity }}</td>
              </tr></tbody>
            </table>
          </details>
        </section>
        <section class="sigex-panel">
          <h2>Estoque ao fim do período</h2>
          <dl class="sigex-metrics">
            <div v-for="key in ['conferencia','marcacao','espera','confirmada']" :key="key">
              <dt>{{ statusLabel[key] }}</dt><dd>{{ result.closing_stock[key] ?? 0 }}</dd>
            </div>
          </dl>
          <template v-if="!overview">
            <h2 class="mt-4">Itens por unidade solicitante</h2>
            <p v-if="!Object.keys(result.by_unit || {}).length">Sem solicitações no período.</p>
            <ul v-else><li v-for="(count, label) in result.by_unit" :key="label">{{ label }} · {{ count }}</li></ul>
            <h2 class="mt-4">Itens por exame</h2>
            <ul><li v-for="(count, label) in result.by_exam" :key="label">{{ label }} · {{ count }}</li></ul>
          </template>
        </section>
      </div>
    </template>
  </section>
</template>
