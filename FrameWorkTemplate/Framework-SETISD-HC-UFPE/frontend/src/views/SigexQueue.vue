<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import DateRange from '../components/sigex/DateRange.vue'
import api from '../services/api'
import { base, day, feedback, statusLabel, type Item, type Page } from '../services/sigex'

const route = useRoute()
const waiting = computed(() => route.path === '/fila-espera')
const title = computed(() => waiting.value ? 'Fila de Espera' : 'Fila de Marcação')
const query = ref('')
const unit = ref('')
const exam = ref('')
const sid = ref('')
const priority = ref('')
const status = ref('')
const sort = ref('priority')
const start = ref('')
const end = ref('')
const professional = ref('')
const minAge = ref<number | null>(null)
const maxAge = ref<number | null>(null)
const page = ref(1)
const result = ref<Page<Item> | null>(null)
const error = ref('')
const busy = ref(false)
let generation = 0

async function load(reset = true) {
  if (start.value && end.value && start.value > end.value) return
  const id = ++generation
  if (reset) page.value = 1
  error.value = ''
  busy.value = true
  try {
    const { data } = await api.post<Page<Item>>(`${base}/items/search`, {
      query: query.value || null, unit: unit.value || null, exam: exam.value || null, sid: sid.value || null,
      status: waiting.value ? 'espera' : status.value || 'marcacao',
      min_priority: priority.value === '' ? null : Number(priority.value),
      start: start.value || null, end: end.value || null, sort: sort.value,
      professional: professional.value || null, min_age: minAge.value === null || String(minAge.value) === '' ? null : minAge.value,
      max_age: maxAge.value === null || String(maxAge.value) === '' ? null : maxAge.value,
    }, { params: { page: page.value } })
    if (id === generation) result.value = data
  } catch (cause) {
    if (id === generation) {
      error.value = feedback(cause)
      result.value = null
    }
  } finally {
    if (id === generation) busy.value = false
  }
}

function navigate(delta: number) { page.value += delta; void load(false) }
function clear() {
  query.value = unit.value = exam.value = sid.value = start.value = end.value = status.value = priority.value = professional.value = ''
  minAge.value = maxAge.value = null
  sort.value = 'priority'
  void load()
}
watch(() => route.fullPath, () => {
  query.value = unit.value = exam.value = sid.value = start.value = end.value = priority.value = professional.value = ''
  status.value = route.query.conferencia ? 'conferencia' : ''
  void load()
}, { immediate: true })
</script>

<template>
  <section class="sigex-page">
    <div class="sigex-head">
      <h1>{{ title }}</h1>
      <p class="sigex-description">{{ waiting ? 'Consulte candidatos aguardando novas oportunidades de agendamento.' : 'Localize solicitações, acompanhe pendências e abra o exame para operar a marcação.' }}</p>
    </div>
    <form class="sigex-panel" @submit.prevent="load()">
      <DateRange v-model:start="start" v-model:end="end" dimension="Data original da solicitação" @apply="load()" />
      <div class="sigex-controls">
        <label>Buscar<input v-model="query" placeholder="Paciente, prontuário ou exame" maxlength="150"></label>
        <label>Unidade solicitante<input v-model="unit" maxlength="250"></label>
        <label>Código do exame<input v-model="exam" maxlength="100"></label>
        <label>SID<input v-model="sid" maxlength="80"></label>
        <label>Prioridade mínima<select v-model="priority">
          <option value="">Todas</option>
          <option v-for="point in [0,20,40,60,80,100]" :key="point" :value="String(point)">{{ point }}</option>
        </select></label>
        <label v-if="!waiting">Situação<select v-model="status">
          <option value="">Aguardando marcação</option>
          <option v-for="key in ['conferencia','confirmada','agendada','realizada','ausencia','cancelada']" :key="key" :value="key">{{ statusLabel[key] }}</option>
        </select></label>
        <label>Ordenar<select v-model="sort">
          <option value="priority">Maior prioridade</option><option value="oldest">Mais antigas</option><option value="newest">Mais recentes</option>
        </select></label>
      </div>
      <details class="mt-3">
        <summary>Mais filtros</summary>
        <div class="sigex-controls">
          <label>Profissional<input v-model="professional" maxlength="250"></label>
          <label>Idade mínima<input v-model.number="minAge" type="number" min="0" max="130"></label>
          <label>Idade máxima<input v-model.number="maxAge" type="number" min="0" max="130"></label>
        </div>
      </details>
      <div class="sigex-controls">
        <button class="sigex-primary" type="submit" :disabled="busy">Aplicar filtros</button>
        <button type="button" @click="clear">Limpar filtros</button>
      </div>
    </form>
    <div class="sigex-panel" :aria-busy="busy">
      <p v-if="error" role="alert" class="sigex-error">{{ error }}</p>
      <p v-else-if="busy && !result" role="status">Carregando solicitações…</p>
      <p v-else-if="!result?.items.length" role="status">Nenhum item corresponde aos filtros.</p>
      <template v-else>
        <div class="sigex-table-wrap">
          <table class="sigex-table sigex-list">
            <thead><tr><th>Paciente</th><th>Exame</th><th>Solicitação</th><th>Prioridade</th><th>Situação</th><th>Operação</th></tr></thead>
            <tbody><tr v-for="item in result.items" :key="item.id">
              <td><strong>{{ item.patient_name || 'Em conferência' }}</strong><small>{{ item.prontuario || 'Prontuário pendente' }}</small></td>
              <td data-label="Exame">{{ item.exam_name }}<small>{{ item.exam_code }} · {{ item.unit || 'Unidade pendente' }}</small></td>
              <td data-label="Solicitação">{{ item.request_code }}<small>{{ day.format(new Date(item.requested_at)) }} · {{ item.days_elapsed }} dias</small></td>
              <td data-label="Prioridade">
                <span v-if="item.priority.score !== null" class="sigex-pills">
                  <i v-for="point in [0,20,40,60,80,100]" :key="point" aria-hidden="true" :class="{ filled: item.priority.score >= point }"></i>
                  <strong>{{ item.priority.score }}</strong>
                </span><span v-else>Indisponível</span>
              </td>
              <td data-label="Situação">{{ statusLabel[item.status] || item.status }}<small v-if="item.issues.length">Conferir dados</small></td>
              <td><RouterLink :to="{path: `/solicitacoes/${item.id}`, query: {origem: waiting ? 'espera' : 'marcacao'}}" :aria-label="`Abrir exame ${item.exam_code} da solicitação ${item.request_code}`">Abrir exame</RouterLink></td>
            </tr></tbody>
          </table>
        </div>
        <div class="sigex-pager">
          <span>{{ result.total }} itens · Página {{ result.page }}</span>
          <div class="sigex-controls">
            <button type="button" :disabled="busy || result.page <= 1" @click="navigate(-1)">Anterior</button>
            <button type="button" :disabled="busy || result.page * result.page_size >= result.total" @click="navigate(1)">Próxima</button>
          </div>
        </div>
      </template>
    </div>
  </section>
</template>
