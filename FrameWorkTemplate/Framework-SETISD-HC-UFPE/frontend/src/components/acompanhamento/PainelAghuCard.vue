<template>
  <Card class="painel painel-destaque">
    <div class="topo-card">
      <div>
        <h2 ref="tituloPainel" tabindex="-1">Painel AGHU e Preparo do Exame</h2>
        <p class="subtitulo">
          Copie os campos estruturados para realizar o agendamento manual no AGHU e envie as instruções de preparo ao paciente.
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <span class="selo" :class="agendamento.aghu_registrado_em ? 'selo-ok' : 'selo-pendente'">
          {{ agendamento.aghu_registrado_em ? 'Registrado no AGHU' : 'Aguardando AGHU' }}
        </span>
        <span class="selo" :class="agendamento.preparo_enviado_em ? 'selo-ok' : 'selo-neutro'">
          {{ agendamento.preparo_enviado_em ? 'Preparo enviado' : 'Preparo pendente' }}
        </span>
      </div>
    </div>

    <!-- Navegação por abas acessível por teclado -->
    <div class="abas" role="tablist" aria-label="Etapas de finalização da marcação">
      <button
        id="tab-aghu"
        ref="abaAghuRef"
        type="button"
        role="tab"
        class="aba"
        :class="{ ativa: abaAtiva === 'aghu' }"
        :aria-selected="abaAtiva === 'aghu'"
        :tabindex="abaAtiva === 'aghu' ? 0 : -1"
        aria-controls="panel-aghu"
        @click="abaAtiva = 'aghu'"
        @keydown="navegarAbas"
      >
        Dados para o AGHU
      </button>
      <button
        id="tab-preparo"
        ref="abaPreparoRef"
        type="button"
        role="tab"
        class="aba"
        :class="{ ativa: abaAtiva === 'preparo' }"
        :aria-selected="abaAtiva === 'preparo'"
        :tabindex="abaAtiva === 'preparo' ? 0 : -1"
        aria-controls="panel-preparo"
        @click="abaAtiva = 'preparo'"
        @keydown="navegarAbas"
      >
        Preparo do exame
      </button>
    </div>

    <p v-if="feedbackCopia" role="status" aria-live="polite" class="feedback-copia">
      {{ feedbackCopia }}
    </p>

    <!-- ABA 1: DADOS PARA O AGHU -->
    <div
      v-show="abaAtiva === 'aghu'"
      id="panel-aghu"
      role="tabpanel"
      aria-labelledby="tab-aghu"
      class="space-y-4"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <p class="dica">
          A cópia permanece apenas na área de transferência local do dispositivo e não conclui a marcação automaticamente.
        </p>
        <button type="button" class="btn-copiar-tudo" @click="copiarResumoAghu">
          <ClipboardDocumentIcon class="h-4 w-4" aria-hidden="true" />
          <span>Copiar resumo completo</span>
        </button>
      </div>

      <dl class="grade-campos">
        <div v-for="campo in camposAghu" :key="campo.id" class="campo-aghu">
          <div class="min-w-0 flex-1">
            <dt>{{ campo.rotulo }}</dt>
            <dd>{{ campo.valor }}</dd>
          </div>
          <button
            v-if="campo.copiavel"
            type="button"
            class="btn-copiar"
            :aria-label="'Copiar ' + campo.rotulo.toLowerCase()"
            @click="copiarCampo(campo.id, campo.rotulo, campo.valor)"
          >
            <CheckIcon v-if="campoCopiado === campo.id" class="h-3.5 w-3.5" aria-hidden="true" />
            <ClipboardDocumentIcon v-else class="h-3.5 w-3.5" aria-hidden="true" />
            <span>{{ campoCopiado === campo.id ? 'Copiado' : 'Copiar' }}</span>
          </button>
        </div>
      </dl>

      <!-- Confirmação de registro manual no AGHU -->
      <form
        v-if="acoes.registrarAghu"
        class="bloco-acao"
        @submit.prevent="submeterRegistroAghu"
      >
        <h3>Confirmar marcação manual no AGHU</h3>
        <label class="campo-input">
          <span>Identificador / Referência do agendamento no AGHU (opcional)</span>
          <input
            v-model="referenciaAghu"
            type="text"
            maxlength="120"
            placeholder="Ex.: AGHU-2026-99104"
          />
        </label>
        <label class="check-label">
          <input v-model="confirmouAghu" type="checkbox" required />
          <span>Conferi a vaga e concluí o agendamento manualmente no AGHU.</span>
        </label>
        <button type="submit" class="btn-primario" :disabled="!confirmouAghu || carregando">
          {{ carregando ? 'Registrando…' : 'Marcação realizada no AGHU' }}
        </button>
      </form>

      <div v-else-if="agendamento.aghu_registrado_em" class="banner-sucesso">
        <strong>Marcação registrada no AGHU</strong>
        <p>
          Confirmada por {{ agendamento.aghu_registrado_por }} em
          {{ formatarDataHoraBr(agendamento.aghu_registrado_em) }}.
          <template v-if="agendamento.aghu_referencia">
            · Referência AGHU: <strong>{{ agendamento.aghu_referencia }}</strong>
          </template>
        </p>
      </div>
    </div>

    <!-- ABA 2: PREPARO DO EXAME -->
    <div
      v-show="abaAtiva === 'preparo'"
      id="panel-preparo"
      role="tabpanel"
      aria-labelledby="tab-preparo"
      class="space-y-4"
    >
      <div v-if="preparoSugerido" class="caixa-preparo">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h3>{{ preparoSugerido.nomeExame }}</h3>
          <div class="flex flex-wrap gap-1.5">
            <span class="selo selo-neutro">Versão {{ preparoSugerido.numero }}</span>
          </div>
        </div>
        <pre class="texto-preparo">{{ textoPreparo }}</pre>
        <p class="text-xs">Fonte · {{ preparoSugerido.fonte }}</p>
      </div>

      <div v-else class="aviso-sem-preparo">
        <strong>Orientações de preparo não cadastradas para {{ acompanhamento.exame_nome }}</strong>
        <p>
          Não há ficha de preparo cadastrada no catálogo local para este exame. Siga as instruções oficiais do serviço executante antes de orientar o paciente.
        </p>
      </div>

      <div class="flex flex-wrap gap-2">
        <button type="button" class="btn-copiar-tudo" @click="copiarTextoPreparo(false)">
          <ClipboardDocumentIcon class="h-4 w-4" aria-hidden="true" />
          <span>Copiar preparo</span>
        </button>
        <button type="button" class="btn-copiar-tudo" @click="copiarTextoPreparo(true)">
          <ClipboardDocumentIcon class="h-4 w-4" aria-hidden="true" />
          <span>Copiar mensagem com data e horário</span>
        </button>
      </div>

      <div v-if="agendamento.preparo_enviado_em" class="banner-sucesso">
        <strong>Envio do preparo registrado</strong>
        <p>
          Enviado por {{ agendamento.preparo_enviado_por }} em
          {{ formatarDataHoraBr(agendamento.preparo_enviado_em) }} via
          {{ agendamento.preparo_canal ? ROTULOS_CANAL[agendamento.preparo_canal] : 'canal institucional' }}
          <template v-if="agendamento.preparo_versao"> · versão {{ agendamento.preparo_versao }}</template>.
        </p>
      </div>

      <form
        v-if="acoes.registrarPreparo"
        class="bloco-acao"
        @submit.prevent="submeterEnvioPreparo"
      >
        <h3>{{ agendamento.preparo_enviado_em ? 'Registrar novo envio do preparo' : 'Confirmar envio do preparo ao paciente' }}</h3>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label class="campo-input">
            <span>Canal utilizado</span>
            <select v-model="canalPreparo">
              <option value="WHATSAPP_INSTITUCIONAL">WhatsApp institucional</option>
              <option value="TELEFONE">Telefone</option>
              <option value="PRESENCIAL">Presencial</option>
            </select>
          </label>
          <label class="campo-input">
            <span>Observação (opcional)</span>
            <input
              v-model="obsPreparo"
              type="text"
              maxlength="500"
              placeholder="Ex.: Orientações enviadas junto com a confirmação."
            />
          </label>
        </div>
        <button type="submit" class="btn-primario" :disabled="carregando">
          {{ carregando ? 'Salvando…' : 'Preparo enviado ao paciente' }}
        </button>
      </form>
    </div>
  </Card>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { CheckIcon, ClipboardDocumentIcon } from '@heroicons/vue/24/outline';
import Card from '../Card.vue';
import type { PreparoExame } from '../../data/catalogoPreparos';
import { formatarPreparo } from '../../services/preparoExames';
import {
  copiarTextoLocal,
  montarCamposAghu,
  montarMensagemPreparo,
  montarResumoAghu,
} from '../../services/clipboardAghu';
import {
  formatarDataHoraBr,
  ROTULOS_CANAL,
  type AcoesPermitidas,
  type AcompanhamentoResumo,
  type AgendamentoExame,
  type CanalContato,
  type RegistrarAghuPayload,
  type RegistrarPreparoPayload,
} from '../../types/acompanhamento';

const props = defineProps<{
  acompanhamento: AcompanhamentoResumo;
  agendamento: AgendamentoExame;
  preparoSugerido: PreparoExame | null;
  acoes: AcoesPermitidas;
  carregando: boolean;
}>();

const emit = defineEmits<{
  (e: 'registrar-aghu', payload: RegistrarAghuPayload): void;
  (e: 'registrar-preparo', payload: RegistrarPreparoPayload): void;
}>();

type AbaPainel = 'aghu' | 'preparo';
const abaAtiva = ref<AbaPainel>('aghu');
const tituloPainel = ref<HTMLHeadingElement | null>(null);
const abaAghuRef = ref<HTMLButtonElement | null>(null);
const abaPreparoRef = ref<HTMLButtonElement | null>(null);

const campoCopiado = ref<string | null>(null);
const feedbackCopia = ref('');
const referenciaAghu = ref('');
const confirmouAghu = ref(false);
const canalPreparo = ref<CanalContato>('WHATSAPP_INSTITUCIONAL');
const obsPreparo = ref('');

const camposAghu = computed(() => montarCamposAghu(props.acompanhamento, props.agendamento));
const textoPreparo = computed(() => props.preparoSugerido ? formatarPreparo(props.preparoSugerido) : null);

let temporizadorCopia: ReturnType<typeof setTimeout> | undefined;

function sinalizarCopia(rotulo: string, idCampo?: string): void {
  campoCopiado.value = idCampo ?? null;
  feedbackCopia.value = `${rotulo} copiado para a área de transferência local.`;
  if (temporizadorCopia) clearTimeout(temporizadorCopia);
  temporizadorCopia = setTimeout(() => {
    campoCopiado.value = null;
    feedbackCopia.value = '';
  }, 3000);
}

async function copiarCampo(id: string, rotulo: string, valor: string): Promise<void> {
  try {
    const ok = await copiarTextoLocal(valor);
    if (ok) sinalizarCopia(rotulo, id);
  } catch {
    feedbackCopia.value = 'Não foi possível copiar automaticamente. Selecione o texto manualmente.';
  }
}

async function copiarResumoAghu(): Promise<void> {
  try {
    const resumo = montarResumoAghu(camposAghu.value);
    const ok = await copiarTextoLocal(resumo);
    if (ok) sinalizarCopia('Resumo para o AGHU');
  } catch {
    feedbackCopia.value = 'Não foi possível copiar o resumo automaticamente.';
  }
}

async function copiarTextoPreparo(incluirContexto: boolean): Promise<void> {
  try {
    const texto = montarMensagemPreparo(
      props.acompanhamento,
      props.agendamento,
      textoPreparo.value,
      incluirContexto,
    );
    const ok = await copiarTextoLocal(texto);
    if (ok) sinalizarCopia(incluirContexto ? 'Mensagem completa com preparo' : 'Texto de preparo');
  } catch {
    feedbackCopia.value = 'Não foi possível copiar o preparo automaticamente.';
  }
}

function navegarAbas(evento: KeyboardEvent): void {
  let proxima: AbaPainel | null = null;
  if (evento.key === 'ArrowRight' || evento.key === 'ArrowLeft') {
    proxima = abaAtiva.value === 'aghu' ? 'preparo' : 'aghu';
  } else if (evento.key === 'Home') {
    proxima = 'aghu';
  } else if (evento.key === 'End') {
    proxima = 'preparo';
  }
  if (!proxima) return;
  evento.preventDefault();
  abaAtiva.value = proxima;
  (proxima === 'aghu' ? abaAghuRef.value : abaPreparoRef.value)?.focus();
}

function submeterRegistroAghu(): void {
  emit('registrar-aghu', {
    aghu_conferido: confirmouAghu.value,
    aghu_referencia: referenciaAghu.value.trim() || null,
    versao: props.acompanhamento.versao,
  });
}

function submeterEnvioPreparo(): void {
  emit('registrar-preparo', {
    preparo_catalogo_demo: props.preparoSugerido?.numero && textoPreparo.value
      ? { versao: props.preparoSugerido.numero, texto: textoPreparo.value, fonte: props.preparoSugerido.fonte }
      : undefined,
    canal: canalPreparo.value,
    observacao: obsPreparo.value.trim() || null,
    versao: props.acompanhamento.versao,
  });
  obsPreparo.value = '';
}

function focarPainel(): void {
  abaAtiva.value = 'aghu';
  tituloPainel.value?.focus();
}

defineExpose({ focarPainel });
</script>

<style scoped>
.painel {
  border: 1px solid #e6dace;
  border-radius: 16px;
  background: #fffdfa;
  box-shadow: 0 5px 18px #643d2410;
}
.painel-destaque {
  border-color: #d9b5a6;
}
.topo-card {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
h2 {
  font-size: 16px;
  font-weight: 800;
  color: #482225;
}
h2:focus {
  outline: 2px solid #8f252b;
  outline-offset: 4px;
  border-radius: 6px;
}
h3 {
  font-size: 13px;
  font-weight: 800;
  color: #482225;
}
.subtitulo {
  margin-top: 4px;
  font-size: 12px;
  color: #7d736d;
}
.selo {
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 700;
}
.selo-ok {
  background: #e1f1e7;
  color: #266041;
}
.selo-pendente {
  background: #fff0d9;
  color: #956022;
}
.selo-neutro {
  background: #f3eae2;
  color: #62463d;
}
.selo-aviso {
  background: #fff2dd;
  color: #805724;
}
.abas {
  display: flex;
  gap: 6px;
  margin: 16px 0;
  border-bottom: 1px solid #e9dccb;
}
.aba {
  position: relative;
  padding: 10px 14px 12px;
  border: 0;
  background: transparent;
  font-size: 12px;
  font-weight: 800;
  color: #7d736d;
  cursor: pointer;
}
.aba:hover,
.aba.ativa {
  color: #8f252b;
}
.aba.ativa::after {
  content: '';
  position: absolute;
  left: 6px;
  right: 6px;
  bottom: -1px;
  height: 2px;
  border-radius: 2px;
  background: #8f252b;
}
.feedback-copia {
  margin-bottom: 12px;
  padding: 8px 12px;
  border-radius: 9px;
  border: 1px solid #d5e6d8;
  background: #eaf5ec;
  color: #266041;
  font-size: 12px;
  font-weight: 700;
}
.dica {
  font-size: 12px;
  color: #7a706a;
}
.grade-campos {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 10px;
}
.campo-aghu {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid #eee4db;
  background: #faf7f2;
}
dt {
  font-size: 11px;
  color: #8a817c;
}
dd {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 700;
  color: #362c28;
  overflow-wrap: anywhere;
}
.btn-copiar,
.btn-copiar-tudo {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 1px solid #9b555a;
  border-radius: 8px;
  padding: 6px 10px;
  background: #ffffff;
  color: #8f252b;
  font-size: 11px;
  font-weight: 800;
  cursor: pointer;
  white-space: nowrap;
}
.btn-copiar:hover,
.btn-copiar-tudo:hover {
  background: #f7e8df;
}
.bloco-acao {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  border-radius: 12px;
  border: 1px solid #ebd9ca;
  background: #faf7f2;
}
.campo-input {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.campo-input span {
  font-size: 11px;
  font-weight: 700;
  color: #62463d;
}
input[type='text'],
select {
  width: 100%;
  border: 1px solid #ded5ce;
  border-radius: 9px;
  background: #ffffff;
  padding: 9px 11px;
  color: #443b37;
  font: inherit;
  font-size: 12px;
}
.check-label {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: #482225;
  cursor: pointer;
}
.check-label input {
  margin-top: 2px;
  accent-color: #8f252b;
}
.btn-primario {
  align-self: flex-start;
  min-height: 38px;
  padding: 8px 16px;
  border: 1px solid #8f252b;
  border-radius: 9px;
  background: #8f252b;
  color: #ffffff;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}
.btn-primario:hover:not(:disabled) {
  background: #731d22;
}
.btn-primario:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.banner-sucesso {
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid #c9e4cf;
  background: #eaf5ec;
  color: #266041;
  font-size: 12px;
}
.banner-sucesso p {
  margin-top: 4px;
}
.caixa-preparo {
  padding: 16px;
  border-radius: 12px;
  border: 1px solid #e9dccb;
  background: #faf7f2;
}
.texto-preparo {
  margin-top: 8px;
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.65;
  color: #3f3632;
  white-space: pre-wrap;
}
.aviso-sem-preparo {
  padding: 14px;
  border-radius: 10px;
  border: 1px solid #f1ce98;
  background: #fff2dd;
  color: #805724;
  font-size: 12px;
}
.aviso-sem-preparo p {
  margin-top: 4px;
}
:where(button, input, select):focus-visible {
  outline: 2px solid #8f252b;
  outline-offset: 2px;
}
</style>
