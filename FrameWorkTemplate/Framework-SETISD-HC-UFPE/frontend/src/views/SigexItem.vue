<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { ArrowLeftIcon, CalendarDaysIcon, ClipboardDocumentIcon } from '@heroicons/vue/24/outline';
import Button from '../components/Button.vue';
import api from '../services/api';
import {
  copyOperationalText, formatExamSlot, preparationInstructions, preparationMessage,
} from '../services/sigexItemClipboard';
import type { PreparationText } from '../services/sigexItemClipboard';

const outcomes = {
  aceitou: 'Aceitou a vaga',
  recusou: 'Recusou',
  outra_data: 'Solicitou outra data',
  indisponivel: 'Indisponível',
  sem_resposta: 'Sem resposta',
} as const;
type Outcome = keyof typeof outcomes;

const statuses: Record<string, string> = {
  recebida: 'Recebida', conferencia: 'Em conferência', marcacao: 'Aguardando marcação',
  espera: 'Em espera', confirmada: 'Aguardando registro no AGHU', agendada: 'Agendada',
  realizada: 'Realizada', ausencia: 'Não compareceu', cancelada: 'Cancelada',
};
const actionNames: Record<string, string> = {
  importar: 'Entrada por importação',
  CRITERIOS_CONFERIDOS: 'Critérios de prioridade conferidos',
  PRIORIDADE_RECALCULADA: 'Prioridade recalculada',
  IMPORTAR_ITEM: 'Entrada por importação',
  BLOQUEIO_VAGA: 'Conflito de agenda detectado',
  concluir_conferencia: 'Conferência concluída',
  contato: 'Resultado do contato registrado',
  confirmar: 'Paciente confirmou a vaga',
  registrar_aghu: 'Marcação registrada no AGHU',
  enviar_preparo: 'Envio do preparo registrado',
  reagendar: 'Reagendamento iniciado',
  cancelar: 'Exame cancelado',
  compareceu: 'Comparecimento registrado',
  faltou: 'Ausência registrada',
  mover_espera: 'Item movido para espera',
  voltar_marcacao: 'Item devolvido à fila de marcação',
};
const successLabels: Record<string, string> = {
  ...actionNames,
  confirmar: 'Paciente confirmou a vaga. Os dados para o AGHU estão disponíveis abaixo.',
};

interface RelatedItem {
  id: number;
  exam_code: string;
  exam_name: string;
  status: string;
}
interface EventEntry {
  id: number;
  action: string;
  actor: string;
  created_at: string;
  before: { status?: string } | null;
  after: { status?: string; reason?: string; contact_outcome?: Outcome } | null;
  reason?: string | null;
}
interface Item extends RelatedItem {
  version: number;
  request_code: string;
  requested_at: string;
  unit: string | null;
  patient_name: string | null;
  prontuario: string | null;
  professional_name: string | null;
  professional_id: string | null;
  source: string;
  phone: string | null;
  issues: string[];
  days_elapsed: number;
  sid: string | null;
  location_category: string | null;
  specialty_category: string | null;
  priority: { score: number | null; version: number | null; contributions: Record<string, number | null> };
  contact_outcome: Outcome | null;
  contact_slot_id: number | null;
  siblings: RelatedItem[];
  events: EventEntry[];
}
interface SourceEvidence {
  lote: number;
  linha: number;
  fonte: string;
  criada_em: string;
  resultado: string;
  motivos: string[];
  declarado: Record<string, string>;
  candidatos: number[];
}

interface Slot {
  id: number;
  unit: string;
  resource: string | null;
  starts_at: string;
  ends_at: string;
  available: number;
  source: string;
  updated_at: string;
  reusable?: boolean;
}
interface Booking {
  id: number;
  slot_id: number;
  status: string;
  starts_at: string;
  ends_at: string;
  unit: string;
  resource: string | null;
  aghu_reference: string | null;
  aghu_at: string | null;
  prep_sent_at: string | null;
}
interface Preparation extends PreparationText {
  id: number;
  exam_code: string;
  version: number;
  source: string;
  validated_at: string;
}
interface Finalization {
  booking: Booking;
  preparation: Preparation | null;
  preparation_changed?: boolean;
  preparation_copyable: boolean;
}
interface Check {
  blockers: string[];
  warnings: string[];
}
type CriteriaKey = 'sid' | 'location' | 'specialty';
type PriorityCategories = Partial<Record<CriteriaKey, Record<string, number>>>;
type Tab = 'aghu' | 'preparo';
type SecondaryAction = 'cancelar' | 'reagendar' | 'mover_espera' | 'voltar_marcacao' | 'compareceu' | 'faltou';

const route = useRoute();
const itemId = computed(() => String(route.params.id));
const item = ref<Item | null>(null);
const slots = ref<Slot[]>([]);
const selectedSlot = ref<number | ''>('');
const check = ref<Check | null>(null);
const bookings = ref<Booking[]>([]);
const finalization = ref<Finalization | null>(null);
const busy = ref(false);
const checking = ref(false);
const loading = ref(true);
const supportLoading = ref(false);
const priorityBusy = ref(false);
const priorityError = ref('');
const categories = ref<PriorityCategories | null>(null);
const verifiedCriteria = reactive({ sid: '', location: '', specialty: '', verification: '' });
const criteriaFields: { key: CriteriaKey; label: string }[] = [
  { key: 'sid', label: 'Categoria SID' },
  { key: 'location', label: 'Categoria de proximidade' },
  { key: 'specialty', label: 'Correspondência de especialidade' },
];
const loadError = ref('');
const origins = ref<SourceEvidence[] | null>(null);
const originsLoading = ref(false);
const originsError = ref('');
const declarationLabels: Record<string, string> = {
  prontuario_declared: 'Prontuário declarado', phone_declared: 'Contato declarado',
  city_declared: 'Cidade declarada', state_declared: 'UF declarada',
};
const supportError = ref('');
const actionError = ref('');
const statusFeedback = ref('');
const copyFeedback = ref('');
const contactOutcome = ref<Outcome | ''>('');
const prontuario = ref('');
const patientName = ref('');
const reviewReason = ref('');
const note = ref('');
const secondAction = ref<SecondaryAction | ''>('');
const confirmOfficial = ref(false);
const confirmedRelease = ref(false);
const reference = ref('');
const tab = ref<Tab>('aghu');
const finalHeading = ref<HTMLElement | null>(null);
const aghuTab = ref<HTMLButtonElement | null>(null);
const prepTab = ref<HTMLButtonElement | null>(null);
let pendingRequest: { body: string; key: string } | null = null;

const endpoint = computed(() => '/api/sigex/items/' + encodeURIComponent(itemId.value));
const canSelect = computed(() => ['marcacao', 'espera'].includes(item.value?.status ?? ''));
const selected = computed(() => slots.value.find(slot => slot.id === selectedSlot.value));
const canVerifyCriteria = computed(() => item.value?.status === 'conferencia' || canSelect.value);
const anyCategory = computed(() => Object.values(categories.value ?? {}).some(options => Object.keys(options).length));
const validCriteria = computed(() => criteriaFields.every(({ key }) =>
  !verifiedCriteria[key] || Object.hasOwn(categories.value?.[key] ?? {}, verifiedCriteria[key]),
));
const currentBooking = computed(() => finalization.value?.booking);
const prep = computed(() => finalization.value?.preparation?.exam_code === item.value?.exam_code
  ? finalization.value?.preparation ?? null
  : null);
const hasAcceptedSlot = computed(() => item.value?.contact_outcome === 'aceitou'
  && item.value?.contact_slot_id === selectedSlot.value);
const canConfirmSlot = computed(() => hasAcceptedSlot.value && !!check.value && !check.value.blockers.length);
const isFinalizationStatus = computed(() => ['confirmada', 'agendada', 'realizada', 'ausencia'].includes(item.value?.status ?? ''));
const secondaryOptions = computed<SecondaryAction[]>(() => {
  switch (item.value?.status) {
    case 'conferencia': return ['cancelar'];
    case 'marcacao': return ['mover_espera', 'cancelar'];
    case 'espera': return ['voltar_marcacao', 'cancelar'];
    case 'confirmada': return ['reagendar', 'cancelar'];
    case 'agendada': {
      const end = currentBooking.value?.ends_at;
      const occurred = end ? new Date(end).getTime() <= Date.now() : false;
      return occurred ? ['compareceu', 'faltou', 'reagendar', 'cancelar'] : ['reagendar', 'cancelar'];
    }
    default: return [];
  }
});
const requiresRelease = computed(() => item.value?.status === 'agendada' && ['cancelar', 'reagendar'].includes(secondAction.value));
const secondaryNames: Record<SecondaryAction, string> = {
  cancelar: 'Cancelar exame', reagendar: 'Reagendar exame', mover_espera: 'Mover para a Fila de Espera',
  voltar_marcacao: 'Voltar à Fila de Marcação', compareceu: 'Registrar comparecimento', faltou: 'Registrar ausência',
};
const contributionNames: Record<string, string> = {
  sid: 'SID', local: 'Localização', location: 'Localização', specialty: 'Especialidade',
  especialidade: 'Especialidade', proximidade: 'Proximidade',
};
const aghuFields = computed(() => {
  if (!item.value || !currentBooking.value) return [];
  const row = item.value;
  const booking = currentBooking.value;
  const { date, time } = formatExamSlot(booking.starts_at);
  return [
    { label: 'Paciente', value: row.patient_name },
    { label: 'Prontuário', copy: true, value: row.prontuario },
    { label: 'Código da solicitação', copy: true, value: row.request_code },
    { label: 'Código do exame', copy: true, value: row.exam_code },
    { label: 'Exame', value: row.exam_name },
    { label: 'Unidade solicitante', value: row.unit },
    { label: 'Profissional solicitante', value: row.professional_name },
    { label: 'Identificação do profissional', copy: true, value: row.professional_id },
    { label: 'Data acordada', copy: true, value: date },
    { label: 'Horário acordado', copy: true, value: time },
    { label: 'Local do exame', value: slotPlace(booking) },
  ];
});

function slotPlace(slot: Pick<Slot, 'unit' | 'resource'>): string {
  return [slot.unit, slot.resource].filter(Boolean).join(' · ');
}

function stamp(iso: string): string {
  const { date, time } = formatExamSlot(iso);
  return `${date} às ${time}`;
}

function statusLabel(status?: string): string {
  return status ? statuses[status] ?? status : '—';
}

function sourceLabel(source: string): string {
  switch (source.toLowerCase()) {
    case 'aghu': return 'Exportação AGHU';
    case 'captacao': return 'Planilha de captação';
    case 'manual': return 'Complementação manual';
    default: return source;
  }
}

function describeError(error: unknown, fallback: string): string {
  const response = (error as { response?: { status?: number; data?: { detail?: unknown } } })?.response;
  if (!response || (response.status ?? 500) >= 500) return fallback;
  const detail = response.data?.detail;
  return typeof detail === 'string' ? detail : fallback;
}

async function loadSupport(generation: string): Promise<void> {
  supportLoading.value = true;
  supportError.value = '';
  const base = endpoint.value;
  const options = canSelect.value
    ? api.get<Slot[]>('/api/sigex/slots', { params: { exam_code: item.value?.exam_code, available: true } })
    : Promise.resolve({ data: [] });
  const closing = isFinalizationStatus.value
    ? api.get<Finalization>(base + '/finalization')
    : Promise.resolve({ data: null });
  const [optionsResult, closingResult, historyResult] = await Promise.allSettled([
    options, closing, api.get<Booking[]>(base + '/bookings'),
  ]);
  if (itemId.value !== generation) return;
  if (optionsResult.status === 'fulfilled') slots.value = optionsResult.value.data;
  if (closingResult.status === 'fulfilled') finalization.value = closingResult.value.data;
  if (historyResult.status === 'fulfilled') bookings.value = historyResult.value.data;
  supportLoading.value = false;
  if ([optionsResult, closingResult, historyResult].some(result => result.status === 'rejected')) {
    supportError.value = 'Parte dos dados da agenda ou do acompanhamento está indisponível.';
  }
}

async function loadItem(initial = false): Promise<void> {
  const generation = itemId.value;
  if (initial) {
    item.value = null;
    slots.value = [];
    bookings.value = [];
    finalization.value = null;
    selectedSlot.value = '';
    check.value = null;
    contactOutcome.value = '';
    statusFeedback.value = '';
    copyFeedback.value = '';
    actionError.value = '';
    secondAction.value = '';
    note.value = '';
    reviewReason.value = '';
    reference.value = '';
    confirmOfficial.value = false;
    confirmedRelease.value = false;
    pendingRequest = null;
    categories.value = null;
    origins.value = null;
    originsLoading.value = false;
    originsError.value = '';
    priorityError.value = '';
    verifiedCriteria.verification = '';
    tab.value = 'aghu';
    loading.value = true;
  }
  loadError.value = '';
  try {
    const { data } = await api.get<Item>(endpoint.value);
    if (generation !== itemId.value) return;
    item.value = data;
    if (initial) {
      prontuario.value = data.prontuario ?? '';
      patientName.value = data.patient_name ?? '';
      selectedSlot.value = data.contact_slot_id || Number(route.query.vaga ?? route.query.slot) || '';
    }
    if (!canSelect.value) check.value = null;
    loading.value = false;
    await loadSupport(generation);
    if (generation !== itemId.value) return;
    if (initial && selected.value) await checkSlot();
  } catch (error) {
    if (generation !== itemId.value) return;
    loadError.value = describeError(error, 'Não foi possível consultar a solicitação. Tente novamente.');
    loading.value = false;
  }
}

watch(itemId, () => { void loadItem(true); }, { immediate: true });

async function loadOrigins(event?: Event): Promise<void> {
  if ((event && !(event.currentTarget as HTMLDetailsElement).open) || origins.value || originsLoading.value) return;
  const id = itemId.value;
  originsLoading.value = true;
  originsError.value = '';
  try {
    const { data } = await api.get<{items: SourceEvidence[]}>(`/api/sigex/importacoes/item/${encodeURIComponent(id)}/origens`);
    if (id === itemId.value) origins.value = data.items;
  } catch (error) {
    if (id === itemId.value) originsError.value = describeError(error, 'Não foi possível consultar as origens.');
  } finally {
    if (id === itemId.value) originsLoading.value = false;
  }
}


async function checkSlot(clearError = true): Promise<void> {
  const generation = itemId.value;
  const slotId = selectedSlot.value;
  check.value = null;
  if (clearError) actionError.value = '';
  if (!slotId) return;
  checking.value = true;
  try {
    const { data } = await api.post<Check>(endpoint.value + '/check-slot', { slot_id: slotId });
    if (generation === itemId.value && slotId === selectedSlot.value) check.value = data;
  } catch (error) {
    if (generation === itemId.value && clearError) {
      actionError.value = describeError(error, 'Não foi possível verificar a vaga.');
    }
  } finally {
    checking.value = false;
  }
}

async function loadCriteria(event?: Event): Promise<void> {
  if (event && !(event.currentTarget as HTMLDetailsElement).open) return;
  if (!item.value || priorityBusy.value) return;
  const generation = itemId.value;
  const current = item.value;
  Object.assign(verifiedCriteria, {
    sid: current.sid ?? '',
    location: current.location_category ?? '',
    specialty: current.specialty_category ?? '',
  });
  priorityError.value = '';
  priorityBusy.value = true;
  try {
    const { data } = await api.get<PriorityCategories>('/api/sigex/priority/categories');
    if (generation === itemId.value) categories.value = data;
  } catch (error) {
    if (generation === itemId.value) {
      priorityError.value = describeError(error, 'Não foi possível consultar a configuração vigente.');
    }
  } finally {
    priorityBusy.value = false;
  }
}

async function saveCriteria(): Promise<void> {
  if (!item.value || busy.value || priorityBusy.value) return;
  const generation = itemId.value;
  priorityError.value = '';
  statusFeedback.value = '';
  priorityBusy.value = true;
  try {
    await api.put(endpoint.value + '/criteria', {
      version: item.value.version,
      sid: verifiedCriteria.sid || null,
      location: verifiedCriteria.location || null,
      specialty: verifiedCriteria.specialty || null,
      verification: verifiedCriteria.verification.trim(),
    });
    if (generation !== itemId.value) return;
    verifiedCriteria.verification = '';
    statusFeedback.value = 'Critérios conferidos e prioridade atualizada.';
    await loadItem();
  } catch (error) {
    if (generation !== itemId.value) return;
    priorityError.value = describeError(error, 'Não foi possível registrar os critérios conferidos.');
    if ((error as { response?: { status?: number } })?.response?.status === 409) await loadItem();
  } finally {
    priorityBusy.value = false;
  }
}

function selectSlot(): void {
  contactOutcome.value = '';
  void checkSlot();
}

async function runAction(action: string, details: Record<string, unknown> = {}): Promise<void> {
  if (!item.value || busy.value || priorityBusy.value) return;
  const generation = itemId.value;
  const payload = { action, version: item.value.version, ...details };
  const body = JSON.stringify(payload);
  if (pendingRequest?.body !== body) {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    const key = Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('');
    pendingRequest = { body, key };
  }
  busy.value = true;
  actionError.value = '';
  statusFeedback.value = '';
  try {
    const { data } = await api.post<Check | { warnings?: string[] }>(
      endpoint.value + '/actions',
      { ...payload, request_key: pendingRequest.key },
    );
    if (generation !== itemId.value) return;
    pendingRequest = null;
    statusFeedback.value = successLabels[action] ?? 'Operação registrada.';
    if (data.warnings?.length) statusFeedback.value += ' ' + data.warnings.join(' ');
    if (action === 'reagendar') {
      selectedSlot.value = '';
      check.value = null;
    }
    contactOutcome.value = '';
    note.value = '';
    secondAction.value = '';
    confirmOfficial.value = false;
    confirmedRelease.value = false;
    if (action === 'confirmar') tab.value = 'aghu';
    await loadItem();
    if (action === 'confirmar' && generation === itemId.value) {
      await nextTick();
      finalHeading.value?.focus();
    }
  } catch (error) {
    if (generation !== itemId.value) return;
    actionError.value = describeError(error, 'A operação não foi concluída. Verifique os dados e tente novamente.');
    if ((error as { response?: { status?: number } })?.response?.status === 409) {
      await loadItem();
      if (selected.value) await checkSlot(false);
    }
  } finally {
    busy.value = false;
  }
}

function recordContact(): void {
  if (!contactOutcome.value) return;
  const details: Record<string, unknown> = { outcome: contactOutcome.value };
  if (selected.value) details.slot_id = selected.value.id;
  void runAction('contato', details);
}

function runSecondaryAction(): void {
  if (!secondAction.value) return;
  const details: Record<string, unknown> = {};
  if (note.value.trim()) details.reason = note.value.trim();
  if (requiresRelease.value) details.aghu_checked = confirmedRelease.value;
  void runAction(secondAction.value, details);
}

function changeSecondaryAction(): void {
  note.value = '';
  confirmedRelease.value = false;
}

function setTab(newTab: Tab): void {
  tab.value = newTab;
  copyFeedback.value = '';
}

function navigateTabs(event: KeyboardEvent): void {
  const targets: Record<string, Tab> = {
    ArrowLeft: tab.value === 'aghu' ? 'preparo' : 'aghu',
    ArrowRight: tab.value === 'aghu' ? 'preparo' : 'aghu',
    Home: 'aghu',
    End: 'preparo',
  };
  const newTab = targets[event.key];
  if (!newTab) return;
  event.preventDefault();
  setTab(newTab);
  (newTab === 'aghu' ? aghuTab.value : prepTab.value)?.focus();
}

async function copyField(label: string, value: string): Promise<void> {
  copyFeedback.value = '';
  try {
    await copyOperationalText(value);
    copyFeedback.value = `${label} copiado.`;
  } catch {
    copyFeedback.value = 'Área de transferência indisponível. Selecione o texto para copiá-lo manualmente.';
  }
}

function copyPreparation(includeContext = false): void {
  if (!item.value || !currentBooking.value || !prep.value || !finalization.value?.preparation_copyable) return;
  const booking = currentBooking.value;
  const text = includeContext
    ? preparationMessage(item.value.exam_name, booking.starts_at, slotPlace(booking), prep.value)
    : preparationInstructions(prep.value);
  void copyField(includeContext ? 'Texto da mensagem' : 'Preparo', text);
}
</script>

<template>
  <section class="item-page" aria-labelledby="item-title">
    <RouterLink :to="route.query.origem === 'espera' ? '/fila-espera' : route.query.origem === 'entradas' ? '/entradas' : '/fila-marcacao'" class="back-link">
      <ArrowLeftIcon aria-hidden="true" /> Voltar
    </RouterLink>

    <div class="item-heading">
      <div>
        <p v-if="item" class="request-code">Solicitação {{ item.request_code }}</p>
        <h1 id="item-title">Detalhes da Solicitação</h1>
      </div>
      <span v-if="item" class="status-chip">{{ statusLabel(item.status) }}</span>
    </div>

    <p v-if="loading" class="surface" role="status">Carregando solicitação…</p>
    <div v-if="loadError" class="notice notice-error">
      <p role="alert">{{ loadError }}</p>
      <button class="secondary" type="button" @click="loadItem(true)">Tentar novamente</button>
    </div>

    <template v-if="item && !loading">
      <div class="summary-grid">
        <section class="surface" aria-labelledby="request-summary-title">
          <h2 id="request-summary-title">{{ item.patient_name || 'Paciente sem identificação' }}</h2>
          <dl class="data-grid">
            <div><dt>Prontuário</dt><dd>{{ item.prontuario || 'A conferir' }}</dd></div>
            <div><dt>Telefone confirmado</dt><dd>{{ item.phone || 'A conferir' }}</dd></div>
            <div><dt>Data da solicitação</dt><dd>{{ formatExamSlot(item.requested_at).date }} · {{ item.days_elapsed }} dias corridos</dd></div>
            <div><dt>Origem</dt><dd>{{ sourceLabel(item.source) }}</dd></div>
            <div><dt>Unidade solicitante</dt><dd>{{ item.unit || 'Não informada' }}</dd></div>
            <div><dt>Profissional solicitante</dt><dd>{{ item.professional_name || 'Não informado' }}</dd></div>
          </dl>
          <details class="inline-details" @toggle="loadOrigins">
            <summary>Histórico de origem</summary>
            <p v-if="originsLoading" class="muted" role="status">Consultando origens…</p>
            <p v-if="originsError" role="alert">{{ originsError }} <button class="secondary" @click="loadOrigins()">Tentar novamente</button></p>
            <p v-if="origins?.length === 0" class="muted">Sem lotes associados ao item.</p>
            <ul v-if="origins?.length" class="history-list">
              <li v-for="entry in origins" :key="`${entry.lote}-${entry.linha}`">
                <strong>{{ sourceLabel(entry.fonte) }} · Lote {{ entry.lote }} · Linha {{ entry.linha }}</strong>
                <p class="muted">{{ stamp(entry.criada_em) }} · {{ entry.resultado }}</p>
                <p v-for="(value, field) in entry.declarado" :key="field">{{ declarationLabels[field] ?? field }} · {{ value }}</p>
                <p v-if="entry.motivos.length" class="muted">{{ entry.motivos.join(' · ') }}</p>
                <ul v-if="entry.candidatos.length">
                  <li v-for="candidate in entry.candidatos" :key="candidate">
                    <RouterLink class="back-link" :to="`/solicitacoes/${candidate}`">Conferir possível correspondência {{ candidate }}</RouterLink>
                  </li>
                </ul>
              </li>
            </ul>
          </details>
        </section>
        <section class="surface" aria-labelledby="exam-summary-title">
          <p class="muted">{{ item.exam_code }}</p>
          <h2 id="exam-summary-title">{{ item.exam_name }}</h2>
          <dl class="data-grid">
            <div><dt>SID</dt><dd>{{ item.sid ?? 'Não informado' }}</dd></div>
            <div><dt>Prioridade operacional</dt><dd>{{ item.priority?.score == null ? 'Não calculada' : item.priority.score + ' / 100' }}</dd></div>
          </dl>
          <details v-if="item.priority?.version != null" class="inline-details">
            <summary>Composição da prioridade · versão {{ item.priority.version }}</summary>
            <dl class="data-grid">
              <div v-for="(value, key) in item.priority.contributions" :key="key">
                <dt>{{ contributionNames[key] ?? key }}</dt><dd>{{ value ?? 'Não informado' }}</dd>
              </div>
            </dl>
          </details>
          <details v-if="canVerifyCriteria" class="inline-details" @toggle="loadCriteria">
            <summary>Conferir critérios de prioridade</summary>
            <p v-if="priorityBusy" class="muted" role="status">Consultando critérios…</p>
            <div v-if="priorityError" class="notice notice-error" role="alert">
              <p>{{ priorityError }}</p>
              <button class="secondary" type="button" @click="loadCriteria()">Atualizar categorias</button>
            </div>
            <p v-if="categories && !anyCategory" class="muted">A coordenação ainda precisa publicar critérios com categorias.</p>
            <form v-if="anyCategory" class="form-stack" @submit.prevent="saveCriteria">
              <div v-for="field in criteriaFields" :key="field.key" class="field">
                <label :for="'sigex-criteria-' + field.key">{{ field.label }}</label>
                <select :id="'sigex-criteria-' + field.key" v-model="verifiedCriteria[field.key]" class="form-control" :disabled="priorityBusy">
                  <option value="">Não informado</option>
                  <option v-if="verifiedCriteria[field.key] && !Object.hasOwn(categories?.[field.key] ?? {}, verifiedCriteria[field.key])" :value="verifiedCriteria[field.key]" disabled>
                    {{ verifiedCriteria[field.key] }} · categoria anterior
                  </option>
                  <option v-for="(_, option) in categories?.[field.key]" :key="option" :value="option">{{ option }}</option>
                </select>
              </div>
              <label class="field">Referência da conferência
                <input v-model="verifiedCriteria.verification" class="form-control" required minlength="4" maxlength="250" autocomplete="off" />
              </label>
              <p class="muted">Indique a fonte autorizada consultada. Evite detalhes pessoais.</p>
              <Button type="submit" :loading="priorityBusy" :disabled="busy || !validCriteria || verifiedCriteria.verification.trim().length < 4">Salvar critérios conferidos</Button>
            </form>
          </details>
        </section>
      </div>

      <nav v-if="item.siblings.some(sibling => sibling.id !== item?.id)" aria-label="Exames da solicitação" class="surface">
        <h2>Exames da solicitação</h2>
        <ul class="related-list">
          <li aria-current="page"><strong>{{ item.exam_name }}</strong><span>{{ statusLabel(item.status) }}</span></li>
          <li v-for="sibling in item.siblings.filter(sibling => sibling.id !== item?.id)" :key="sibling.id">
            <RouterLink :to="{ path: '/solicitacoes/' + sibling.id, query: { origem: route.query.origem } }">{{ sibling.exam_name }} · {{ sibling.exam_code }}</RouterLink>
            <span>{{ statusLabel(sibling.status) }}</span>
          </li>
        </ul>
      </nav>

      <div v-if="item.issues.length" class="notice">
        <h2>Pendências de conferência</h2>
        <ul class="bullets"><li v-for="issue in item.issues" :key="issue">{{ issue }}</li></ul>
      </div>

      <p v-if="supportLoading" class="muted" role="status">Carregando agenda e acompanhamento…</p>
      <div v-if="supportError" class="notice notice-error">
        <p role="alert">{{ supportError }}</p>
        <button class="secondary" type="button" @click="loadSupport(itemId)">Tentar novamente</button>
      </div>
      <p v-if="statusFeedback" class="notice notice-success" role="status">{{ statusFeedback }}</p>
      <p v-if="actionError" class="notice notice-error" role="alert">{{ actionError }}</p>

      <section v-if="item.status === 'conferencia'" class="surface" aria-labelledby="review-title">
        <h2 id="review-title">Conferir dados</h2>
        <p class="muted">Confirme a identidade do paciente e a consistência do item nas fontes autorizadas.</p>
        <form class="form-stack" @submit.prevent="runAction('concluir_conferencia', { prontuario: prontuario.trim(), patient_name: patientName.trim(), reason: reviewReason.trim() })">
          <label class="field">Prontuário conferido
            <input v-model="prontuario" required maxlength="64" :readonly="!!item.prontuario" class="form-control" autocomplete="off" />
          </label>
          <label v-if="!item.patient_name" class="field">Nome confirmado do paciente
            <input v-model="patientName" required maxlength="255" class="form-control" autocomplete="off" />
          </label>
          <label class="field">Justificativa da conferência
            <textarea v-model="reviewReason" required maxlength="500" rows="2" class="form-control"></textarea>
          </label>
          <Button type="submit" :loading="busy" :disabled="!prontuario.trim() || !patientName.trim() || !reviewReason.trim()">Concluir conferência</Button>
        </form>
      </section>

      <section v-if="canSelect" class="surface" aria-labelledby="scheduling-title">
        <h2 id="scheduling-title">Vaga e contato com o paciente</h2>
        <p class="muted">Confira a disponibilidade no AGHU. As vagas abaixo refletem a agenda operacional do SIGEx-HC.</p>
        <div class="form-stack">
          <label class="field">Vaga disponível
            <select v-model="selectedSlot" :disabled="checking || busy || supportLoading" class="form-control" @change="selectSlot">
              <option value="">{{ slots.length ? 'Selecione data e horário' : 'Nenhuma vaga disponível' }}</option>
              <option v-for="slot in slots" :key="slot.id" :value="slot.id">
                {{ stamp(slot.starts_at) }} · {{ slotPlace(slot) }} · {{ slot.available }} {{ slot.available === 1 ? 'vaga' : 'vagas' }}{{ slot.reusable ? ' · Reaproveitamento' : '' }}
              </option>
            </select>
          </label>
          <div v-if="selected" class="slot-details">
            <CalendarDaysIcon aria-hidden="true" />
            <div>
              <strong>{{ stamp(selected.starts_at) }}–{{ formatExamSlot(selected.ends_at).time }}</strong>
              <p>{{ slotPlace(selected) }}</p>
              <p class="muted">Origem {{ selected.source }} · Atualizada em {{ stamp(selected.updated_at) }}</p>
            </div>
          </div>
          <p v-if="checking" class="muted" role="status">Verificando restrições da vaga…</p>
          <div v-if="check?.blockers.length" class="notice notice-error" role="alert">
            <strong>Conflitos que impedem a confirmação</strong>
            <ul class="bullets"><li v-for="blocker in check.blockers" :key="blocker">{{ blocker }}</li></ul>
            <p>Selecione outra vaga para continuar.</p>
          </div>
          <div v-if="check?.warnings.length" class="notice">
            <strong>Avisos para conferência</strong>
            <ul class="bullets"><li v-for="warning in check.warnings" :key="warning">{{ warning }}</li></ul>
          </div>
        </div>

        <form class="form-stack divided" @submit.prevent="recordContact">
          <div>
            <h3>Contato manual pelo WhatsApp</h3>
            <p class="muted">Use o WhatsApp institucional e registre o resultado aqui. Confira o telefone na fonte autorizada antes do contato.</p>
          </div>
          <p v-if="item.contact_outcome" class="muted">Último resultado <strong>{{ outcomes[item.contact_outcome] }}</strong></p>
          <label class="field">Resultado do contato
            <select v-model="contactOutcome" required class="form-control">
              <option value="">Selecione o resultado</option>
              <option v-for="(label, outcome) in outcomes" :key="outcome" :value="outcome" :disabled="outcome === 'aceitou' && (!check || !!check.blockers.length)">{{ label }}</option>
            </select>
          </label>
          <div class="actions">
            <button type="submit" class="secondary" :disabled="busy || !contactOutcome">Registrar contato</button>
            <Button
              v-if="hasAcceptedSlot" type="button" :loading="busy" :disabled="checking || !canConfirmSlot"
              @click="runAction('confirmar', { slot_id: selectedSlot })"
            >Confirmar com o paciente</Button>
          </div>
        </form>
      </section>

      <section v-if="finalization && isFinalizationStatus" class="surface finalization" aria-labelledby="final-heading">
        <div class="final-heading">
          <div>
            <h2 ref="finalHeading" id="final-heading" tabindex="-1">Finalização da marcação</h2>
            <p class="muted">{{ item.exam_name }} · {{ stamp(finalization.booking.starts_at) }}</p>
          </div>
          <span class="status-chip">{{ finalization.booking.aghu_at ? 'Registrada no AGHU' : 'Aceite registrado' }}</span>
        </div>
        <div class="tabs" role="tablist" aria-label="Dados de finalização" @keydown="navigateTabs">
          <button id="sigex-aghu-tab" ref="aghuTab" role="tab" type="button" :aria-selected="tab === 'aghu'" :tabindex="tab === 'aghu' ? 0 : -1" aria-controls="sigex-aghu-panel" @click="setTab('aghu')">Dados para o AGHU</button>
          <button id="sigex-prep-tab" ref="prepTab" role="tab" type="button" :aria-selected="tab === 'preparo'" :tabindex="tab === 'preparo' ? 0 : -1" aria-controls="sigex-prep-panel" @click="setTab('preparo')">Preparo do exame</button>
        </div>

        <div v-show="tab === 'aghu'" id="sigex-aghu-panel" role="tabpanel" aria-labelledby="sigex-aghu-tab">
          <p class="muted">Use os campos abaixo ao preencher manualmente o agendamento no AGHU.</p>
          <dl class="copy-grid">
            <div v-for="field in aghuFields" :key="field.label">
              <dt>{{ field.label }}</dt>
              <dd>
                <span>{{ field.value || 'Não informado' }}</span>
                <button v-if="field.value && field.copy" type="button" class="copy-button" :aria-label="'Copiar ' + field.label.toLowerCase()" @click="copyField(field.label, field.value)">
                  <ClipboardDocumentIcon aria-hidden="true" /> Copiar
                </button>
              </dd>
            </div>
          </dl>
          <form v-if="item.status === 'confirmada'" class="form-stack divided" @submit.prevent="runAction('registrar_aghu', { aghu_checked: confirmOfficial, aghu_reference: reference.trim() || null })">
            <label class="field">Identificador de agendamento no AGHU <span class="muted">(opcional)</span>
              <input v-model="reference" maxlength="128" class="form-control" autocomplete="off" />
            </label>
            <label class="checkbox-label"><input v-model="confirmOfficial" type="checkbox" required /> Conferi a vaga e concluí o agendamento no AGHU.</label>
            <Button type="submit" :disabled="!confirmOfficial" :loading="busy">Marcação realizada no AGHU</Button>
          </form>
          <p v-else-if="finalization.booking.aghu_at" class="notice notice-success inline-notice">
            Registro confirmado em {{ stamp(finalization.booking.aghu_at) }}<span v-if="finalization.booking.aghu_reference"> · Referência {{ finalization.booking.aghu_reference }}</span>.
          </p>
        </div>

        <div v-show="tab === 'preparo'" id="sigex-prep-panel" role="tabpanel" aria-labelledby="sigex-prep-tab" tabindex="0">
          <h3>{{ item.exam_name }} · {{ item.exam_code }}</h3>
          <p class="muted">{{ stamp(finalization.booking.starts_at) }} · {{ slotPlace(finalization.booking) }}</p>
          <template v-if="prep">
            <p class="prep-meta">Versão {{ prep.version }} · Origem {{ prep.source }}</p>
            <p v-if="finalization.preparation_changed" class="notice prep-empty">O preparo foi atualizado desde o aceite. Confira a versão vigente antes do envio.</p>
            <div class="prep-text">
              <h4>Instruções oficiais</h4>
              <p>{{ prep.instructions }}</p>
              <template v-if="prep.recommendations">
                <h4>Recomendações</h4>
                <p>{{ prep.recommendations }}</p>
              </template>
            </div>
            <div v-if="finalization.preparation_copyable" class="actions">
              <button class="secondary" type="button" @click="copyPreparation()"><ClipboardDocumentIcon aria-hidden="true" /> Copiar preparo</button>
              <button class="secondary" type="button" @click="copyPreparation(true)"><ClipboardDocumentIcon aria-hidden="true" /> Copiar mensagem completa</button>
            </div>
            <p v-else class="notice prep-empty">Versão histórica, disponível para consulta.</p>
            <div class="form-stack divided">
              <p v-if="finalization.booking.prep_sent_at" class="notice notice-success">Envio registrado em {{ stamp(finalization.booking.prep_sent_at) }}.</p>
              <template v-else-if="item.status === 'agendada'">
                <p class="muted">Use esta ação após encaminhar manualmente o preparo pelo WhatsApp institucional.</p>
                <Button :loading="busy" type="button" @click="runAction('enviar_preparo', { preparation_id: prep.id })">Preparo enviado ao paciente</Button>
              </template>
            </div>
          </template>
          <p v-else class="notice prep-empty">Nenhum preparo oficial aprovado está associado a este agendamento. Consulte a coordenação.</p>
        </div>
        <p class="copy-feedback" role="status" aria-live="polite">{{ copyFeedback }}</p>
      </section>

      <details v-if="secondaryOptions.length" class="surface">
        <summary class="section-summary">Outras ações do item</summary>
        <form class="form-stack" @submit.prevent="runSecondaryAction">
          <div class="field">
            <label for="sigex-secondary-action">Ação</label>
            <select id="sigex-secondary-action" v-model="secondAction" required class="form-control" @change="changeSecondaryAction">
              <option value="">Selecione uma opção</option>
              <option v-for="action in secondaryOptions" :key="action" :value="action">{{ secondaryNames[action] }}</option>
            </select>
          </div>
          <label v-if="secondAction" class="field">Justificativa<span v-if="['compareceu', 'faltou'].includes(secondAction)" class="muted"> (opcional)</span>
            <textarea v-model="note" :required="!['compareceu', 'faltou'].includes(secondAction)" maxlength="500" rows="2" class="form-control"></textarea>
          </label>
          <label v-if="requiresRelease" class="checkbox-label"><input v-model="confirmedRelease" type="checkbox" required /> Confirmei o cancelamento ou a liberação da vaga no AGHU.</label>
          <Button v-if="secondAction" type="submit" :loading="busy" :disabled="requiresRelease && !confirmedRelease">{{ secondaryNames[secondAction] }}</Button>
        </form>
      </details>

      <section class="surface" aria-labelledby="bookings-title">
        <h2 id="bookings-title">Agendamentos do item</h2>
        <ul v-if="bookings.length" class="record-list">
          <li v-for="booking in bookings" :key="booking.id">
            <strong>{{ stamp(booking.starts_at) }}</strong>
            <span>{{ slotPlace(booking) }} · {{ statusLabel(booking.status) }}</span>
            <span v-if="booking.aghu_reference" class="muted">Referência AGHU {{ booking.aghu_reference }}</span>
          </li>
        </ul>
        <p v-else-if="!supportLoading" class="muted">Ainda não há agendamentos para este item.</p>
      </section>

      <section class="surface" aria-labelledby="item-history-title">
        <h2 id="item-history-title">Histórico do item</h2>
        <ol v-if="item.events.length" class="record-list">
          <li v-for="event in item.events" :key="event.id">
            <strong>{{ actionNames[event.action] ?? actionNames[event.action.toLowerCase()] ?? event.action }}</strong>
            <span class="muted">{{ stamp(event.created_at) }} · {{ event.actor }}</span>
            <span v-if="event.before?.status && event.after?.status && event.before.status !== event.after.status">
              {{ statusLabel(event.before.status) }} → {{ statusLabel(event.after.status) }}
            </span>
            <span v-if="event.after?.contact_outcome">{{ outcomes[event.after.contact_outcome] }}</span>
            <span v-if="event.reason || event.after?.reason">{{ event.reason || event.after?.reason }}</span>
          </li>
        </ol>
        <p v-else class="muted">Ainda não há eventos registrados para este item.</p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.item-page {
  --ink: #302d2c;
  --heading: #482225;
  --muted: #665d58;
  --line: #e6dace;
  --surface: #fffdfa;
  --action: var(--color-paper-primary, #8f252b);
  display: grid;
  gap: 1rem;
  color: var(--ink);
  max-width: 74rem;
  margin-inline: auto;
}
.item-heading, .final-heading, .actions { display: flex; flex-wrap: wrap; align-items: center; gap: .75rem; }
.item-heading, .final-heading { justify-content: space-between; }
h1, h2, h3, h4 { color: var(--heading); font-weight: 800; line-height: 1.24; overflow-wrap: anywhere; }
h1 { font-size: clamp(1.55rem, 3vw, 1.95rem); }
h2, .section-summary { font-size: 1.1rem; }
h3, h4 { font-size: .94rem; }
.request-code { color: var(--action); font-size: .82rem; font-weight: 800; margin-bottom: .2rem; }
.muted { color: var(--muted); font-size: .875rem; line-height: 1.45; }
.surface > .muted, .final-heading .muted { margin-top: .26rem; }
.surface {
  min-width: 0;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: .75rem;
  padding: clamp(.95rem, 2vw, 1.4rem);
}
.summary-grid { display: grid; gap: 1rem; }
@media (min-width: 65rem) {
  .summary-grid { grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); }
}
.data-grid, .copy-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr)); gap: .8rem 1rem; margin-top: .85rem; }
.data-grid dt, .copy-grid dt { color: var(--muted); font-size: .8rem; font-weight: 750; }
.data-grid dd, .copy-grid dd { margin-top: .125rem; overflow-wrap: anywhere; }
.status-chip {
  display: inline-flex;
  padding: .38rem .65rem;
  border-radius: 1rem;
  background: #f4e5e5;
  color: #752126;
  font-size: .8rem;
  font-weight: 800;
}
.back-link { justify-self: start; color: var(--action); font-weight: 800; min-height: 2rem; }
.back-link, .copy-button, .secondary { display: inline-flex; align-items: center; gap: .35rem; }
.back-link svg, .copy-button svg, .secondary svg { height: 1rem; width: 1rem; flex: none; }
.back-link:hover, .related-list a:hover { text-decoration: underline; }
.inline-details { margin-top: .8rem; }
summary { cursor: pointer; color: var(--heading); font-weight: 800; }
.inline-details summary { font-size: .85rem; }
.related-list, .record-list, .form-stack { display: grid; gap: .75rem; margin-top: .9rem; }
.related-list li { display: flex; justify-content: space-between; flex-wrap: wrap; gap: .4rem 1rem; }
.related-list span { color: var(--muted); font-size: .88rem; }
.related-list a { color: var(--action); font-weight: 800; }
.record-list li { display: grid; gap: .14rem; min-width: 0; }
.record-list li + li { border-top: 1px solid var(--line); padding-top: .75rem; }
.record-list strong, .record-list span { overflow-wrap: anywhere; }
.notice {
  color: #654514;
  background: #faf0dd;
  border: 1px solid #e6c990;
  border-radius: .6rem;
  padding: .7rem .85rem;
  font-size: .9rem;
}
.notice-error { background: #fcebea; color: #83282b; border-color: #e3b1ae; }
.notice-success { background: #edf5ed; color: #255437; border-color: #c4dbcb; }
.notice button { margin-top: .55rem; }
.bullets { list-style: disc; padding-left: 1.25rem; margin-block: .25rem; }
.form-stack { justify-items: start; }
.field { display: grid; gap: .25rem; width: min(100%, 38rem); font-size: .875rem; font-weight: 750; }
.field .form-control { font-weight: 500; min-height: 2.55rem; color: var(--ink); }
.field .muted { font-weight: 500; }
.checkbox-label { display: flex; align-items: flex-start; gap: .55rem; font-size: .92rem; }
.checkbox-label input { accent-color: var(--action); margin-top: .27rem; }
.divided { border-top: 1px solid var(--line); margin-top: 1.15rem; padding-top: 1rem; }
.slot-details { display: flex; gap: .55rem; }
.slot-details svg { width: 1.1rem; height: 1.1rem; color: var(--action); margin-top: .22rem; flex: none; }
.slot-details p { overflow-wrap: anywhere; }
.secondary, .copy-button {
  background: var(--surface);
  border: 1px solid #b98284;
  border-radius: .4rem;
  color: var(--action);
  font-weight: 800;
  cursor: pointer;
  padding: .45rem .7rem;
  min-height: 2.5rem;
  text-align: left;
}
.secondary:hover, .copy-button:hover { background: #f8ece8; }
.secondary:disabled, .copy-button:disabled { color: var(--muted); border-color: var(--line); cursor: default; }
:where(a, button, input, textarea, select, summary, h2, [role="tabpanel"]):focus-visible {
  outline: 2px solid var(--action);
  outline-offset: 3px;
}
.finalization h2 { scroll-margin-top: 6rem; }
.tabs { display: flex; border-bottom: 1px solid var(--line); margin: 1rem 0; }
.tabs button {
  min-height: 2.75rem;
  border-bottom: 2px solid transparent;
  padding: .4rem clamp(.4rem, 2vw, .85rem);
  color: var(--muted);
  font-weight: 800;
  cursor: pointer;
}
.tabs button[aria-selected="true"] { color: var(--action); border-bottom-color: var(--action); }
.copy-grid { gap: .35rem 1.15rem; }
.copy-grid > div { border-bottom: 1px solid var(--line); padding: .45rem 0; min-width: 0; }
.copy-grid dd { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .25rem .5rem; min-height: 2.4rem; }
.copy-button { padding: .25rem .45rem; min-height: 2.15rem; font-size: .8rem; }
.copy-feedback { min-height: 1.2rem; margin-top: .5rem; color: #255437; font-size: .86rem; }
.prep-meta { margin-top: .75rem; font-size: .85rem; color: var(--muted); }
.prep-text { margin-block: .6rem .8rem; background: #f7f1ea; border-radius: .55rem; padding: .8rem; }
.prep-text p { white-space: pre-wrap; overflow-wrap: anywhere; margin-top: .25rem; }
.prep-text h4:not(:first-child) { margin-top: .8rem; }
.prep-empty, .inline-notice { margin-top: .8rem; }
</style>
