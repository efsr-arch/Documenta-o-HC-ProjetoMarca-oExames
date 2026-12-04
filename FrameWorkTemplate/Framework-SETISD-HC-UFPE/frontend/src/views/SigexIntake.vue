<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import api from '../services/api'
import DateRange from '../components/sigex/DateRange.vue'
import { base, dateText, feedback, type Page } from '../services/sigex'

type Counts = { total: number; validas: number; conferencia: number; rejeitadas: number; repetidas: number }
type Line = { linha: number; resultado: string; request_code: string | null; exam_code: string | null; motivos: string[] }
type Preview = { digest: string; totais: Counts; linhas: Line[] }
type Batch = { id: number; fonte: string; criada_em: string; usuario: string; totais: Counts; linhas?: Line[] }
const source = ref('aghu')
const mapping = ref<Record<string, string>>({})
const fields = [
  ['request_code','Código da solicitação'], ['patient_name','Nome do paciente'], ['exam_code','Código do exame'],
  ['exam_name','Nome do exame'], ['requested_at','Data da solicitação'], ['prontuario','Prontuário'],
  ['unit','Unidade'], ['professional_name','Profissional'], ['professional_id','Código do profissional'],
  ['phone','Telefone declarado'], ['city','Cidade declarada'], ['state','UF declarada'],
]
const file = ref<File | null>(null)
const input = ref<HTMLInputElement>()
const preview = ref<Preview | null>(null)
const batchDetails = ref<Batch | null>(null)
const history = ref<Page<Batch> | null>(null)
const pending = ref<Page<{id: number; request_code: string; exam_name: string; issues: string[]}> | null>(null)
const start = ref('')
const end = ref('')
const page = ref(1)
const busy = ref(false)
const message = ref('')
const error = ref('')
const previewLimit = ref(30)
const manual = reactive({
  request_code: '', patient_name: '', exam_code: '', exam_name: '', requested_at: '',
  prontuario: '', unit: '', professional_id: '', professional_name: '',
})
const manualKey = ref('')
const manualLinks = ref<number | null>(null)

async function saveManual() {
  if (busy.value) return
  if (!manualKey.value) manualKey.value = crypto.randomUUID()
  busy.value = true
  error.value = message.value = ''
  try {
    const values = Object.fromEntries(Object.entries(manual).map(([key, value]) => [key, value.trim() || null]))
    const { data } = await api.post(`${base}/importacoes/manual`, {request_key: manualKey.value, ...values})
    manualLinks.value = data.item_id
    message.value = 'Entrada manual registrada para conferência.'
    for (const key of Object.keys(manual) as (keyof typeof manual)[]) manual[key] = ''
    manualKey.value = ''
    await Promise.all([loadHistory(), loadPending()])
  } catch (cause) { error.value = feedback(cause) }
  finally { busy.value = false }
}

function choose(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0] || null
  preview.value = null
}
function cancel() {
  preview.value = null
  file.value = null
  if (input.value) input.value.value = ''
}
async function loadHistory(reset = true) {
  if (start.value && end.value && start.value > end.value) return
  if (reset) page.value = 1
  try {
    const { data } = await api.get<Page<Batch>>(`${base}/importacoes`, { params: {
      page: page.value, data_inicial: start.value || undefined, data_final: end.value || undefined,
    } })
    history.value = data
  } catch (cause) { error.value = feedback(cause) }
}
async function loadPending() {
  try {
    pending.value = (await api.post(`${base}/items/search?page_size=15`, {status: 'conferencia'})).data
  } catch (cause) { error.value = feedback(cause) }
}
async function showBatch(id: number) {
  try { batchDetails.value = (await api.get<Batch>(`${base}/importacoes/${id}`)).data }
  catch (cause) { error.value = feedback(cause) }
}
async function importFile(confirm: boolean) {
  if (!file.value || busy.value || (confirm && !preview.value)) return
  const form = new FormData()
  form.set('arquivo', file.value)
  form.set('fonte', source.value)
  if (source.value === 'captacao') {
    form.set('mapeamento', JSON.stringify(Object.fromEntries(Object.entries(mapping.value).filter(([, heading]) => heading.trim()))))
  }
  if (confirm) form.set('digest', preview.value!.digest)
  busy.value = true
  error.value = message.value = ''
  try {
    const { data } = await api.post(confirm ? `${base}/importacoes` : `${base}/importacoes/previa`, form,
      { headers: { 'Content-Type': 'multipart/form-data' } })
    if (confirm) {
      message.value = data.repeticao ? `Lote ${data.id} já registrado.` : `Lote ${data.id} registrado.`
      cancel()
      await Promise.all([loadHistory(), loadPending()])
    } else {
      previewLimit.value = 30
      preview.value = data
    }
  } catch (cause) { error.value = feedback(cause) }
  finally { busy.value = false }
}
onMounted(() => Promise.all([loadHistory(), loadPending()]))
</script>

<template>
  <section class="sigex-page">
    <div class="sigex-head"><h1>Entradas de Solicitações</h1><p class="sigex-description">Importe arquivos autorizados e encaminhe pendências para conferência.</p></div>
    <form class="sigex-panel" @submit.prevent="importFile(false)">
      <h2>Importar CSV</h2>
      <div class="sigex-controls">
        <label>Fonte<select v-model="source" :disabled="busy || !!preview">
          <option value="aghu">Exportação do AGHU</option><option value="captacao">Planilha de captação</option>
        </select></label>
        <label>Arquivo CSV<input ref="input" type="file" accept=".csv,text/csv" required :disabled="busy || !!preview" @change="choose"></label>
        <button class="sigex-primary" type="submit" :disabled="busy || !file || !!preview">Pré-visualizar</button>
      </div>
      <div v-if="source === 'captacao'" class="mt-4">
        <p class="sigex-description mb-3">Informe os nomes exatos das colunas da exportação autorizada.</p>
        <div class="sigex-form-grid">
          <label v-for="([key, label], index) in fields" :key="key">{{ label }}
            <input v-model="mapping[key]" :required="index < 5" :disabled="busy || !!preview">
          </label>
        </div>
      </div>
      <p v-if="busy" class="mt-3" role="status">Processando arquivo…</p>
      <p v-if="error" class="sigex-error" role="alert">{{ error }}</p>
      <p v-if="message" class="sigex-notice mt-3" role="status">{{ message }}</p>
    </form>
    <section v-if="preview" class="sigex-panel">
      <h2>Prévia da importação</h2>
      <p class="sigex-description mb-3">{{ preview.totais.total }} linhas · {{ preview.totais.validas }} válidas · {{ preview.totais.conferencia }} em conferência · {{ preview.totais.rejeitadas }} rejeitadas · {{ preview.totais.repetidas }} repetidas</p>
      <table class="sigex-table sigex-list">
        <thead><tr><th>Linha</th><th>Solicitação</th><th>Exame</th><th>Resultado</th><th>Motivos</th></tr></thead>
        <tbody><tr v-for="row in preview.linhas.slice(0, previewLimit)" :key="row.linha">
          <td data-label="Linha">{{ row.linha }}</td><td data-label="Solicitação">{{ row.request_code || '—' }}</td><td data-label="Exame">{{ row.exam_code || '—' }}</td>
          <td>{{ row.resultado }}</td><td>{{ row.motivos.join(' · ') || '—' }}</td>
        </tr></tbody>
      </table>
      <div class="sigex-controls mt-3">
        <button class="sigex-primary" :disabled="busy" @click="importFile(true)">Confirmar importação</button>
        <button :disabled="busy" @click="cancel">Cancelar prévia</button>
        <button v-if="previewLimit < preview.linhas.length" @click="previewLimit += 30">Mostrar mais linhas</button>
      </div>
    </section>
    <details class="sigex-panel">
      <summary>Adicionar entrada manual</summary>
      <p class="sigex-description mb-3">Use os dados da solicitação original. A entrada seguirá para conferência.</p>
      <form @submit.prevent="saveManual" @change="manualKey = ''">
        <div class="sigex-form-grid">
          <label>Código da solicitação<input v-model="manual.request_code" required maxlength="64"></label>
          <label>Nome do paciente<input v-model="manual.patient_name" required maxlength="250"></label>
          <label>Prontuário<input v-model="manual.prontuario" maxlength="64"></label>
          <label>Código do exame<input v-model="manual.exam_code" required maxlength="64"></label>
          <label>Nome do exame<input v-model="manual.exam_name" required maxlength="250"></label>
          <label>Data original da solicitação (Recife)<input v-model="manual.requested_at" type="datetime-local" required></label>
          <label>Unidade solicitante<input v-model="manual.unit" maxlength="250"></label>
          <label>Profissional solicitante<input v-model="manual.professional_name" maxlength="250"></label>
          <label>Código do profissional<input v-model="manual.professional_id" maxlength="64"></label>
        </div>
        <button class="sigex-primary" :disabled="busy">Encaminhar para conferência</button>
        <RouterLink v-if="manualLinks" class="ml-3" :to="{path: `/solicitacoes/${manualLinks}`, query:{origem:'entradas'}}">Abrir entrada registrada</RouterLink>
      </form>
    </details>
    <section class="sigex-panel">
      <h2>Pendências de conferência</h2>
      <p v-if="!pending?.items.length" class="sigex-description">Nenhum item pendente.</p>
      <ul v-else class="space-y-2">
        <li v-for="row in pending.items" :key="row.id">
          <RouterLink :to="{path: `/solicitacoes/${row.id}`, query:{origem:'entradas'}}">{{ row.request_code }} · {{ row.exam_name }}</RouterLink>
          <span class="sigex-muted">{{ row.issues.join(' · ') }}</span>
        </li>
      </ul>
      <RouterLink v-if="(pending?.total ?? 0) > 15" to="/fila-marcacao?conferencia=1">Consultar todos na fila</RouterLink>
    </section>
    <section class="sigex-panel">
      <h2>Histórico de importações</h2>
      <form @submit.prevent="loadHistory()">
        <DateRange v-model:start="start" v-model:end="end" dimension="Data da importação" @apply="loadHistory()" />
        <button type="submit">Aplicar período</button>
      </form>
      <p v-if="!history?.items.length" class="sigex-description">Nenhuma importação no período.</p>
      <table v-else class="sigex-table sigex-list">
        <thead><tr><th>Lote</th><th>Origem</th><th>Data</th><th>Linhas</th><th></th></tr></thead>
        <tbody><tr v-for="row in history.items" :key="row.id">
          <td data-label="Lote">{{ row.id }}</td><td>{{ row.fonte }}</td><td>{{ dateText(row.criada_em) }}</td><td>{{ row.totais.total }}</td>
          <td><button @click="showBatch(row.id)">Ver lote {{ row.id }}</button></td>
        </tr></tbody>
      </table>
      <div v-if="history && history.total > history.page_size" class="sigex-pager">
        <button :disabled="page <= 1" @click="page--; loadHistory(false)">Anterior</button>
        <span>Página {{ page }}</span>
        <button :disabled="page * history.page_size >= history.total" @click="page++; loadHistory(false)">Próxima</button>
      </div>
      <div v-if="batchDetails" class="mt-4">
        <h2>Lote {{ batchDetails.id }}</h2>
        <p class="sigex-description">{{ batchDetails.usuario }} · {{ batchDetails.totais.conferencia }} em conferência · {{ batchDetails.totais.rejeitadas }} rejeitadas</p>
        <ol class="mt-2 space-y-2">
          <li v-for="row in batchDetails.linhas?.filter(line => line.resultado !== 'valida')" :key="row.linha">
            Linha {{ row.linha }} · {{ row.resultado }} · {{ row.motivos.join(' · ') }}
          </li>
        </ol>
        <button class="mt-3" @click="batchDetails = null">Fechar lote</button>
      </div>
    </section>
  </section>
</template>
