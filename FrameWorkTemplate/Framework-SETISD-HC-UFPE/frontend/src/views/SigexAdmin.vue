<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import DateRange from '../components/sigex/DateRange.vue'
import api from '../services/api'
import { base, dateText, feedback, statusLabel } from '../services/sigex'

type Criteria = 'sid' | 'location' | 'specialty'
type Settings = {weights: Record<Criteria, number>; categories: Record<Criteria, Record<string, number>>}
type Version = {id: number; settings: Settings; created_at: string; created_by: string; published_at: string | null}
type Result = {score: number | null; contributions: Record<Criteria, number | null>}
type Simulation = {current: Result | null; proposed: Result; impact: Record<string, number>}
type Entry = {id: number; code?: string; name?: string; exam_code?: string; unit?: string; starts_at?: string; ends_at?: string;
  capacity?: number; item_id?: number; request_code?: string; aghu_at?: string; prep_sent_at?: string; available?: number; reusable?: boolean; blocked?: boolean; source?: string; updated_at?: string; status?: string;
  version?: number; exam_a?: string; exam_b?: string; min_gap_minutes?: number; active?: boolean; reason?: string;
  instructions?: string; recommendations?: string; validation_reference?: string; duration_minutes?: number; area?: string}
type Candidate = {id?: number; item_id?: number; request_code: string; exam_name?: string; warnings?: string[]}
const criteria: Criteria[] = ['sid','location','specialty']
const labels: Record<Criteria,string> = {sid: 'SID', location: 'Proximidade', specialty: 'Correspondência de especialidade'}
const session = ref<{role: string; demo: boolean}>()
const sections = computed(() => session.value?.role === 'administrador' ? ['Perfis e permissões'] :
  session.value?.role === 'marcadora' ? ['Agendas e vagas', 'Agendamentos'] : ['Prioridade', 'Agendas e vagas', 'Agendamentos', 'Catálogo', 'Preparos', 'Incompatibilidades'])
const selected = ref('')
const error = ref('')
const message = ref('')
const busy = ref(false)
const versions = ref<Version[]>([])
const active = ref<number | null>(null)
const sim = ref<Simulation | null>(null)
const weights = reactive<Record<Criteria,number>>({sid: 0, location: 0, specialty: 0})
const values = reactive<Record<Criteria,string>>({sid: '', location: '', specialty: ''})
const categories = reactive<Record<Criteria,{name: string; value: number}[]>>({sid: [], location: [], specialty: []})
const weightSum = computed(() => criteria.reduce((n, key) => n + Number(weights[key]), 0))
const records = ref<Entry[]>([])
const exams = ref<Entry[]>([])
const candidates = ref<Candidate[] | null>(null)
const candidateSlot = ref<number | null>(null)
const prioritizeLocation = ref(false)
const start = ref('')
const end = ref('')
const slotExam = ref('')
const bookingStatus = ref('')
const offset = ref(0)
const membership = reactive({username: '', role: 'marcadora', active: true})
const members = ref<typeof membership[]>([])
const slot = reactive({exam_code: '', unit: '', resource: '', starts_at: '', ends_at: '', capacity: 1, source: ''})
const catalog = reactive({code: '', name: '', unit: '', area: '', duration_minutes: null as number | null, source: '', active: true})
const prep = reactive({exam_code: '', instructions: '', recommendations: '', source: '', validation_reference: ''})
const rule = reactive({exam_a: '', exam_b: '', min_gap_minutes: null as number | null, reason: '', source: '', mandatory: true})
const reason = ref('')
const editingSlot = ref<Entry | null>(null)
const publication = ref<Entry | null>(null)
const validation = ref('')
const isCoordinator = computed(() => session.value?.role === 'coordenadora')
const paths: Record<string,string> = {'Agendas e vagas':'slots', Agendamentos:'bookings', Catálogo:'exams', Preparos:'preparations', Incompatibilidades:'rules'}

function config(): Settings {
  const unique = criteria.every(key => {
    const seen = new Set(categories[key].map(row => row.name.trim()))
    return seen.size === categories[key].length
  })
  if (!unique) throw new Error('Use nomes de categoria distintos dentro de cada critério.')
  return {
    weights: { ...weights },
    categories: Object.fromEntries(criteria.map(key => [key, Object.fromEntries(categories[key].map(row => [row.name.trim(), row.value]))])) as Settings['categories'],
  }
}
function useVersion(version: Version) {
  for (const key of criteria) {
    weights[key] = version.settings.weights[key]
    categories[key] = Object.entries(version.settings.categories[key]).map(([name, value]) => ({name, value}))
  }
  sim.value = null
}
async function load() {
  if (start.value && end.value && start.value > end.value && ['Agendas e vagas', 'Agendamentos'].includes(selected.value)) return
  if (selected.value === 'Prioridade') {
    const {data} = await api.get(`${base}/priority`)
    versions.value = data.versions
    active.value = data.active
  } else if (selected.value === 'Perfis e permissões') {
    members.value = (await api.get(`${base}/memberships`)).data.items
  } else if (paths[selected.value]) {
    const params = selected.value === 'Agendas e vagas' ? {
      date_from: start.value || undefined, date_to: end.value || undefined, exam_code: slotExam.value || undefined,
      offset: offset.value, limit: 30,
    } : selected.value === 'Agendamentos' ? {
      start: start.value || undefined, end: end.value || undefined, exam: slotExam.value || undefined,
      status: bookingStatus.value || undefined, offset: offset.value, limit: 30,
    } : { offset: offset.value, limit: 30 }
    records.value = (await api.get<Entry[]>(`${base}/${paths[selected.value]}`, {params})).data
  }
}
async function execute(task: () => Promise<void>, success = '') {
  if (busy.value) return
  error.value = message.value = ''
  busy.value = true
  try { await task(); message.value = success }
  catch (cause) {
    error.value = cause instanceof Error && cause.message.startsWith('Use nomes') ? cause.message : feedback(cause)
  } finally { busy.value = false }
}
const refresh = () => execute(load)
const savePriority = () => execute(async () => { await api.post(`${base}/priority`, config()); await load() }, 'Rascunho salvo.')
const publish = (id: number) => execute(async () => { await api.post(`${base}/priority/${id}/publish`); await load() }, 'Configuração publicada.')
function recalculate() {
  void execute(async () => {
    const {data} = await api.post(`${base}/priority/recalculate`)
    await load()
    return data
  }, 'Recálculo das solicitações pendentes concluído.')
}
const simulate = () => execute(async () => {
  sim.value = (await api.post<Simulation>(`${base}/priority/simulate`, {settings: config(), values})).data
})
const store = (section: string, payload: object) => execute(async () => {
  await api.post(`${base}/${paths[section]}`, payload)
  if (section === 'Catálogo') exams.value = (await api.get(`${base}/exams?limit=200`)).data
  await load()
}, 'Registro salvo.')
const storeSlot = () => store('Agendas e vagas', {
  ...slot, resource: slot.resource || null, starts_at: `${slot.starts_at}-03:00`, ends_at: `${slot.ends_at}-03:00`,
})
const change = (id: number, payload: object) => execute(async () => {
  await api.patch(`${base}/${paths[selected.value]}/${id}`, payload)
  editingSlot.value = publication.value = null
  await load()
}, 'Registro atualizado.')
function suggest(id: number) {
  void execute(async () => { candidateSlot.value = id; candidates.value = (await api.get<Candidate[]>(`${base}/slots/${id}/candidates`, {params: {prioritize_location: prioritizeLocation.value}})).data })
}
function saveMembership() {
  void execute(async () => {
    await api.put(`${base}/memberships/${encodeURIComponent(membership.username.trim())}`, {role: membership.role, active: membership.active})
    await load()
  }, 'Perfil atualizado.')
}
watch(selected, () => {
  records.value = []
  candidates.value = null
  editingSlot.value = publication.value = null
  offset.value = 0
  void refresh()
})
onMounted(async () => {
  await execute(async () => {
    session.value = (await api.get(`${base}/session`)).data
    if (session.value?.role !== 'administrador') exams.value = (await api.get(`${base}/exams?limit=200`)).data
  })
  if (session.value) selected.value = sections.value[0]
})
</script>

<template>
  <section class="sigex-page">
    <div class="sigex-head"><h1>{{ session?.role === 'marcadora' ? 'Agendas e vagas' : 'Administração' }}</h1></div>
    <p v-if="session?.demo" class="sigex-notice">Ambiente de demonstração. Use somente registros sintéticos.</p>
    <nav v-if="sections.length > 1" class="sigex-tabs" aria-label="Módulos de gestão">
      <button v-for="section in sections" :key="section" type="button" :disabled="busy" :aria-pressed="selected === section" @click="selected = section">{{ section }}</button>
    </nav>
    <p v-if="busy" role="status">Processando…</p><p v-if="error" class="sigex-error" role="alert">{{ error }}</p>
    <p v-if="message" class="sigex-notice" role="status">{{ message }}</p>

    <template v-if="selected === 'Prioridade'">
      <section class="sigex-panel">
        <h2>Configuração de prioridade</h2>
        <p class="sigex-description mb-3">Pontuação = (SID × peso + proximidade × peso + especialidade × peso) ÷ 100.</p>
        <form @submit.prevent="savePriority">
          <div class="sigex-subsections">
            <fieldset v-for="key in criteria" :key="key">
              <legend class="font-semibold mb-2">{{ labels[key] }}</legend>
              <label>Peso (%)<input v-model.number="weights[key]" type="number" min="0" max="100" required></label>
              <div v-for="(row, index) in categories[key]" :key="index" class="sigex-controls mt-2">
                <label>Categoria<input v-model="row.name" required maxlength="80"></label>
                <label>Valor<input v-model.number="row.value" type="number" min="0" max="100" required></label>
                <button type="button" @click="categories[key].splice(index,1)">Remover</button>
              </div>
              <button type="button" class="mt-2" @click="categories[key].push({name:'',value:0})">Adicionar categoria</button>
            </fieldset>
          </div>
          <p class="mt-3">Total dos pesos <strong>{{ weightSum }}%</strong></p>
          <button class="sigex-primary mt-2" :disabled="busy || weightSum !== 100" type="submit">Salvar rascunho</button>
        </form>
      </section>
      <section class="sigex-panel">
        <h2>Simular pontuação</h2>
        <form @submit.prevent="simulate">
          <div class="sigex-controls">
            <label v-for="key in criteria" :key="key">{{ labels[key] }}
              <select v-model="values[key]"><option value="">Desconhecido</option><option v-for="row in categories[key]" :key="row.name" :value="row.name">{{ row.name }}</option></select>
            </label>
            <button :disabled="busy || weightSum !== 100">Simular</button>
          </div>
        </form>
        <div v-if="sim">
          <p>Atual <strong>{{ sim.current?.score ?? 'Indisponível' }}</strong> · Proposta <strong>{{ sim.proposed.score ?? 'Indisponível' }}</strong></p>
          <p>{{ sim.impact.higher }} sobem · {{ sim.impact.lower }} descem · {{ sim.impact.same }} mantêm a pontuação · {{ sim.impact.newly_scored }} passam a ter pontuação · {{ sim.impact.unknown }} continuam sem pontuação</p>
          <dl class="sigex-metrics mt-3"><div v-for="key in criteria" :key="key"><dt>{{ labels[key] }}</dt><dd>{{ sim.proposed.contributions[key] ?? '—' }}</dd></div></dl>
        </div>
      </section>
      <section class="sigex-panel">
        <h2>Versões</h2>
        <p v-if="!versions.length" class="sigex-description">Nenhuma configuração cadastrada.</p>
        <div v-for="row in versions" :key="row.id" class="sigex-pager">
          <span>Versão {{ row.id }} · {{ row.id === active ? 'Vigente' : row.published_at ? 'Publicada anteriormente' : 'Rascunho' }} · {{ row.created_by }} · {{ dateText(row.created_at) }}</span>
          <div class="sigex-controls"><button @click="useVersion(row)">Carregar valores</button><button v-if="!row.published_at" :disabled="busy" @click="publish(row.id)">Publicar versão {{ row.id }}</button></div>
        </div>
        <button v-if="active" class="mt-3" :disabled="busy" @click="recalculate">Recalcular itens pendentes</button>
      </section>
    </template>

    <section v-if="selected === 'Agendas e vagas'" class="sigex-panel">
      <h2>Disponibilidade operacional</h2>
      <p class="sigex-notice">Confira a disponibilidade oficial no AGHU antes de registrar a marcação.</p>
      <form @submit.prevent="offset = 0; refresh()">
        <DateRange v-model:start="start" v-model:end="end" dimension="Data prevista do exame" @apply="offset = 0; refresh()" />
        <div class="sigex-controls"><label>Exame<select v-model="slotExam"><option value="">Todos</option><option v-for="entry in exams" :key="entry.code" :value="entry.code">{{ entry.name }}</option></select></label><button :disabled="busy">Aplicar filtros</button></div>
      </form>
      <details v-if="isCoordinator" class="mb-4">
        <summary>Disponibilizar vaga</summary>
        <form @submit.prevent="storeSlot">
          <div class="sigex-form-grid">
            <label>Exame<select v-model="slot.exam_code" required>
              <option value="">Selecionar</option><option v-for="entry in exams.filter(row => row.active)" :key="entry.code" :value="entry.code">{{ entry.name }}</option>
            </select></label>
            <label>Unidade executante<input v-model="slot.unit" required></label><label>Sala ou recurso<input v-model="slot.resource"></label>
            <label>Início (Recife)<input v-model="slot.starts_at" type="datetime-local" required></label>
            <label>Fim (Recife)<input v-model="slot.ends_at" type="datetime-local" required></label>
            <label>Capacidade<input v-model.number="slot.capacity" type="number" min="1" max="1000" required></label>
            <label>Fonte da disponibilidade<input v-model="slot.source" required></label>
          </div><button class="sigex-primary" :disabled="busy">Cadastrar vaga</button>
        </form>
      </details>
      <label class="mb-3 flex items-center gap-2"><span><input v-model="prioritizeLocation" type="checkbox"> Considerar proximidade confirmada na reoferta</span></label>
      <p v-if="!records.length && !busy">Nenhuma vaga no recorte.</p>
      <table v-else class="sigex-table sigex-list">
        <thead><tr><th>Exame</th><th>Início e unidade</th><th>Capacidade</th><th>Origem</th><th>Ações</th></tr></thead>
        <tbody><tr v-for="row in records" :key="row.id">
          <td>{{ row.exam_code }}</td><td>{{ dateText(row.starts_at) }} <small>{{ row.unit }}</small></td>
          <td>{{ row.blocked ? 'Bloqueada' : `${row.available ?? '—'} livres de ${row.capacity}` }}</td><td>{{ row.source }}<small v-if="row.reusable">Reaproveitamento disponível</small><small>{{ dateText(row.updated_at) }}</small></td>
          <td><div class="sigex-controls">
            <button v-if="!row.blocked" :disabled="busy" @click="suggest(row.id)">Consultar candidatos</button>
            <button v-if="isCoordinator" :disabled="busy" @click="editingSlot = row; reason = ''">{{ row.blocked ? 'Reabrir' : 'Bloquear' }}</button>
          </div></td>
        </tr></tbody>
      </table>
      <form v-if="editingSlot" class="sigex-controls mt-4" @submit.prevent="change(editingSlot!.id, {blocked: !editingSlot!.blocked, reason})">
        <label>Motivo da alteração<input v-model="reason" required maxlength="500"></label><button :disabled="busy">Registrar alteração</button>
      </form>
      <div v-if="candidates" class="mt-4">
        <h2>Candidatos em espera</h2>
        <p v-if="!candidates.length">Nenhum candidato elegível à vaga local.</p>
        <ul v-else><li v-for="row in candidates" :key="row.item_id ?? row.id">
          <RouterLink :to="{path: `/solicitacoes/${row.item_id ?? row.id}`, query: {origem: 'espera', vaga: candidateSlot}}">Solicitação {{ row.request_code }} · {{ row.exam_name }}</RouterLink>
          <span v-if="row.warnings?.length" class="sigex-muted">{{ row.warnings.join(' · ') }}</span>
        </li></ul>
      </div>
    </section>

    <section v-if="selected === 'Agendamentos'" class="sigex-panel">
      <h2>Agendamentos</h2>
      <form @submit.prevent="offset = 0; refresh()">
        <DateRange v-model:start="start" v-model:end="end" dimension="Data prevista do exame" @apply="offset = 0; refresh()" />
        <div class="sigex-controls">
          <label>Exame<select v-model="slotExam"><option value="">Todos</option>
            <option v-for="entry in exams" :key="entry.code" :value="entry.code">{{ entry.name }}</option>
          </select></label>
          <label>Situação<select v-model="bookingStatus"><option value="">Todas</option>
            <option v-for="key in ['confirmada','agendada','realizada','ausencia','cancelada','reagendada']" :key="key" :value="key">{{ statusLabel[key] }}</option>
          </select></label>
          <button :disabled="busy">Aplicar filtros</button>
        </div>
      </form>
      <p v-if="!records.length && !busy">Nenhum agendamento no recorte.</p>
      <table v-else class="sigex-table sigex-list">
        <thead><tr><th>Solicitação</th><th>Exame</th><th>Previsão</th><th>Situação</th><th>Registro no AGHU</th><th>Envio do preparo</th></tr></thead>
        <tbody><tr v-for="row in records" :key="row.id">
          <td><RouterLink :to="`/solicitacoes/${row.item_id}`">{{ row.request_code }}</RouterLink></td>
          <td>{{ row.exam_code }}</td><td>{{ dateText(row.starts_at) }}<small>{{ row.unit }}</small></td>
          <td>{{ statusLabel[row.status || ''] }}</td><td>{{ dateText(row.aghu_at) }}</td><td>{{ dateText(row.prep_sent_at) }}</td>
        </tr></tbody>
      </table>
    </section>

    <section v-if="selected === 'Catálogo'" class="sigex-panel">
      <h2>Catálogo de exames</h2>
      <form @submit.prevent="store('Catálogo', {...catalog, area: catalog.area || null, duration_minutes: catalog.duration_minutes || null})">
        <div class="sigex-form-grid">
          <label>Código<input v-model="catalog.code" required maxlength="64"></label><label>Nome<input v-model="catalog.name" required></label>
          <label>Unidade<input v-model="catalog.unit" required></label><label>Área do exame<input v-model="catalog.area"></label>
          <label>Duração em minutos<input v-model.number="catalog.duration_minutes" type="number" min="1" max="1440"></label>
          <label>Fonte<input v-model="catalog.source" required></label>
          <label><input v-model="catalog.active" type="checkbox">Cadastro ativo</label>
        </div><button class="sigex-primary" :disabled="busy">Salvar exame</button>
      </form>
      <ul class="space-y-2"><li v-for="row in records" :key="row.code">
        {{ row.code }} · {{ row.name }} · {{ row.duration_minutes ?? 'Duração pendente' }}<button class="ml-3" @click="Object.assign(catalog, {code:row.code,name:row.name,unit:row.unit,area:row.area || '',duration_minutes:row.duration_minutes,source:row.source,active:row.active})">Editar</button>
      </li></ul>
    </section>

    <section v-if="selected === 'Preparos'" class="sigex-panel">
      <h2>Versões de preparo</h2>
      <form @submit.prevent="store('Preparos', {...prep, recommendations: prep.recommendations || null, validation_reference: null})">
        <div class="sigex-controls mb-3">
          <label>Exame<select v-model="prep.exam_code" required><option value="">Selecionar</option><option v-for="entry in exams" :key="entry.code" :value="entry.code">{{ entry.name }}</option></select></label>
          <label>Fonte das instruções<input v-model="prep.source" required></label>
        </div>
        <label>Instruções fornecidas pelo serviço<textarea v-model="prep.instructions" required maxlength="12000"></textarea></label>
        <label class="mt-2">Recomendações<textarea v-model="prep.recommendations" maxlength="12000"></textarea></label>
        <button class="sigex-primary mt-2" :disabled="busy">Salvar versão de preparo</button>
      </form>
      <details v-for="row in records" :key="row.id">
        <summary>{{ row.exam_code }} · v{{ row.version }} · {{ row.status }}</summary>
        <p class="whitespace-pre-line">{{ row.instructions }}</p><p v-if="row.recommendations" class="whitespace-pre-line">{{ row.recommendations }}</p><p>Origem {{ row.source }}</p>
        <button v-if="row.status === 'rascunho'" class="mt-2" @click="publication = row; validation = ''">Validar e publicar</button>
        <button v-if="row.status === 'vigente'" class="mt-2" :disabled="busy" @click="change(row.id, {active:false})">Arquivar versão</button>
      </details>
      <form v-if="publication" class="sigex-controls mt-4" @submit.prevent="change(publication!.id, {active:true, validation_reference: validation})">
        <label>Referência da validação institucional<input v-model="validation" required></label><button :disabled="busy">Publicar preparo</button>
      </form>
    </section>

    <section v-if="selected === 'Incompatibilidades'" class="sigex-panel">
      <h2>Regras operacionais</h2>
      <form @submit.prevent="store('Incompatibilidades', rule)">
        <div class="sigex-form-grid">
          <label>Primeiro exame<select v-model="rule.exam_a" required><option value="">Selecionar</option><option v-for="entry in exams" :key="entry.code" :value="entry.code">{{ entry.name }}</option></select></label>
          <label>Segundo exame<select v-model="rule.exam_b" required><option value="">Selecionar</option><option v-for="entry in exams" :key="entry.code" :value="entry.code">{{ entry.name }}</option></select></label>
          <label>Intervalo mínimo em minutos<input v-model.number="rule.min_gap_minutes" type="number" min="1" max="525600" required></label>
          <label>Motivo<input v-model="rule.reason" required maxlength="500"></label><label>Fonte autorizada<input v-model="rule.source" required></label>
          <label><input v-model="rule.mandatory" type="checkbox">Bloqueio obrigatório</label>
        </div><button class="sigex-primary" :disabled="busy">Cadastrar regra</button>
      </form>
      <div v-for="row in records" :key="row.id" class="sigex-pager">
        <span>{{ row.exam_a }} × {{ row.exam_b }} · {{ row.min_gap_minutes }} min · {{ row.reason }}<small class="sigex-muted">{{ row.source }}</small></span>
        <button :disabled="busy" @click="change(row.id, {active:!row.active})">{{ row.active ? 'Desativar' : 'Reativar' }}</button>
      </div>
    </section>

    <section v-if="selected === 'Perfis e permissões'" class="sigex-panel">
      <h2>Usuários institucionais</h2>
      <p v-if="session?.demo" class="sigex-description">Os perfis sintéticos são definidos pela configuração local.</p>
      <form v-else class="sigex-controls" @submit.prevent="saveMembership">
        <label>Login no diretório<input v-model="membership.username" required maxlength="150"></label>
        <label>Papel<select v-model="membership.role"><option>marcadora</option><option>coordenadora</option><option>administrador</option></select></label>
        <label><input v-model="membership.active" type="checkbox">Ativo</label>
        <button class="sigex-primary" :disabled="busy">Salvar perfil</button>
      </form>
      <ul><li v-for="row in members" :key="row.username"><button @click="Object.assign(membership,row)">{{ row.username }} · {{ row.role }} · {{ row.active ? 'Ativo' : 'Inativo' }}</button></li></ul>
    </section>
    <div v-if="paths[selected] && (offset > 0 || records.length >= 30)" class="sigex-pager">
      <button :disabled="busy || !offset" @click="offset -= 30; refresh()">Anterior</button>
      <button :disabled="busy || records.length < 30" @click="offset += 30; refresh()">Próxima</button>
    </div>
  </section>
</template>
