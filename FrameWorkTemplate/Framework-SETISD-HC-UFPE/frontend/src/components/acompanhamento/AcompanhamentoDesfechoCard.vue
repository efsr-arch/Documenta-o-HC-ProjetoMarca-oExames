<template>
  <Card class="painel">
    <div class="topo-card">
      <div>
        <h2>Acompanhamento e Desfechos</h2>
        <p class="subtitulo">
          Registre comparecimento, ausência, cancelamento ou reagendamento preservando todo o histórico do exame.
        </p>
      </div>
      <span class="selo" :class="classeSituacao(acompanhamento.status)">
        {{ rotuloStatus(acompanhamento.status) }}
      </span>
    </div>

    <!-- Ações contextuais -->
    <div v-if="temAlgumaAcao" class="mt-4 space-y-4">
      <div class="flex flex-wrap gap-2">
        <button
          v-if="acoes.registrarDesfecho"
          type="button"
          class="btn-acao btn-ok"
          :class="{ selecionado: acaoSelecionada === 'REALIZADO' }"
          @click="selecionarAcao('REALIZADO')"
        >
          Registrar comparecimento
        </button>
        <button
          v-if="acoes.registrarDesfecho"
          type="button"
          class="btn-acao btn-alerta"
          :class="{ selecionado: acaoSelecionada === 'NAO_COMPARECEU' }"
          @click="selecionarAcao('NAO_COMPARECEU')"
        >
          Registrar ausência
        </button>
        <button
          v-if="acoes.reagendar"
          type="button"
          class="btn-acao"
          :class="{ selecionado: acaoSelecionada === 'REAGENDAR' }"
          @click="selecionarAcao('REAGENDAR')"
        >
          Reagendar exame
        </button>
        <button
          v-if="acoes.cancelar"
          type="button"
          class="btn-acao btn-perigo"
          :class="{ selecionado: acaoSelecionada === 'CANCELAR' }"
          @click="selecionarAcao('CANCELAR')"
        >
          Cancelar exame
        </button>
      </div>

      <!-- Formulário da ação escolhida -->
      <form v-if="acaoSelecionada" class="caixa-acao" @submit.prevent="confirmarAcao">
        <h3>{{ tituloAcaoSelecionada }}</h3>

        <label v-if="acaoSelecionada === 'CANCELAR' || acaoSelecionada === 'REAGENDAR'" class="campo">
          <span>Motivo obrigatório *</span>
          <textarea
            v-model="motivo"
            rows="2"
            minlength="3"
            required
            placeholder="Descreva o motivo do cancelamento ou reagendamento."
          ></textarea>
        </label>

        <label v-else class="campo">
          <span>Observação (opcional)</span>
          <textarea
            v-model="observacao"
            rows="2"
            placeholder="Registre alguma observação sobre o comparecimento ou a ausência."
          ></textarea>
        </label>

        <label
          v-if="
            (acaoSelecionada === 'CANCELAR' || acaoSelecionada === 'REAGENDAR') &&
            acoes.exigeConferenciaAghuAoAlterar
          "
          class="check-label"
        >
          <input v-model="conferiuAghuLiberacao" type="checkbox" required />
          <span>Conferi a situação da vaga no AGHU para liberação/ajuste manual.</span>
        </label>

        <div class="flex flex-wrap gap-2">
          <button type="submit" class="btn-primario" :disabled="carregando || !formularioValido">
            {{ carregando ? 'Registrando…' : 'Confirmar registro' }}
          </button>
          <button type="button" class="btn-cancelar-form" @click="acaoSelecionada = null">
            Voltar
          </button>
        </div>
      </form>
    </div>

    <p v-else class="mt-4 aviso-encerrado">
      Este exame está em estado final (<strong>{{ rotuloStatus(acompanhamento.status) }}</strong>). O histórico completo permanece disponível para consulta e auditoria.
    </p>

    <!-- Agendamentos anteriores preservados -->
    <div v-if="agendamentosAnteriores.length" class="secao-interna">
      <h3>Agendamentos anteriores ({{ agendamentosAnteriores.length }})</h3>
      <ul class="lista-historico">
        <li v-for="ag in agendamentosAnteriores" :key="ag.id" class="item-historico">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <strong>
              {{ formatarDataBr(ag.data_agendada) }} às {{ ag.hora_agendada }} · {{ ag.local_execucao }}
            </strong>
            <span class="tag-desfecho" :class="classeSituacao(ag.desfecho || '')">
              {{ rotuloDesfecho(ag.desfecho) }}
            </span>
          </div>
          <p class="meta">
            Confirmado por {{ ag.confirmado_por }} em {{ formatarDataHoraBr(ag.confirmado_paciente_em) }}
            <template v-if="ag.aghu_referencia"> · Ref. AGHU: {{ ag.aghu_referencia }}</template>
          </p>
          <p v-if="ag.motivo_desfecho" class="obs">Motivo/Obs.: {{ ag.motivo_desfecho }}</p>
        </li>
      </ul>
    </div>

    <!-- Linha do tempo operacional -->
    <div class="secao-interna">
      <h3>Linha do tempo do acompanhamento ({{ eventos.length }})</h3>
      <p v-if="!eventos.length" class="vazio-lista">Nenhum evento registrado.</p>
      <ol v-else class="timeline">
        <li v-for="ev in eventos" :key="ev.id" class="evento">
          <div class="ponto" aria-hidden="true"></div>
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <strong class="desc-evento">{{ ev.descricao }}</strong>
              <span class="meta">{{ ev.usuario }} · {{ formatarDataHoraBr(ev.criado_em) }}</span>
            </div>
            <p v-if="ev.status_anterior || ev.status_novo" class="transicao">
              <span v-if="ev.status_anterior">{{ rotuloStatus(ev.status_anterior) }} → </span>
              <span v-if="ev.status_novo">{{ rotuloStatus(ev.status_novo) }}</span>
            </p>
            <p v-if="ev.motivo" class="obs">{{ ev.motivo }}</p>
          </div>
        </li>
      </ol>
    </div>
  </Card>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import Card from '../Card.vue';
import {
  classeSituacao,
  formatarDataBr,
  formatarDataHoraBr,
  rotuloStatus,
  type AcoesPermitidas,
  type AcompanhamentoResumo,
  type AgendamentoExame,
  type CancelarOuReagendarPayload,
  type EventoAcompanhamento,
  type RegistrarDesfechoPayload,
} from '../../types/acompanhamento';

const props = defineProps<{
  acompanhamento: AcompanhamentoResumo;
  agendamentosAnteriores: AgendamentoExame[];
  eventos: EventoAcompanhamento[];
  acoes: AcoesPermitidas;
  carregando: boolean;
}>();

const emit = defineEmits<{
  (e: 'desfecho', payload: RegistrarDesfechoPayload): void;
  (e: 'cancelar', payload: CancelarOuReagendarPayload): void;
  (e: 'reagendar', payload: CancelarOuReagendarPayload): void;
}>();

type TipoAcao = 'REALIZADO' | 'NAO_COMPARECEU' | 'REAGENDAR' | 'CANCELAR' | null;
const acaoSelecionada = ref<TipoAcao>(null);
const motivo = ref('');
const observacao = ref('');
const conferiuAghuLiberacao = ref(false);

const temAlgumaAcao = computed(
  () => props.acoes.registrarDesfecho || props.acoes.reagendar || props.acoes.cancelar,
);

const tituloAcaoSelecionada = computed(() => {
  switch (acaoSelecionada.value) {
    case 'REALIZADO':
      return 'Confirmar comparecimento (Exame realizado)';
    case 'NAO_COMPARECEU':
      return 'Registrar ausência (Não compareceu)';
    case 'REAGENDAR':
      return 'Iniciar reagendamento do exame';
    case 'CANCELAR':
      return 'Cancelar exame';
    default:
      return '';
  }
});

const formularioValido = computed(() => {
  if (acaoSelecionada.value === 'CANCELAR' || acaoSelecionada.value === 'REAGENDAR') {
    if (motivo.value.trim().length < 3) return false;
    if (props.acoes.exigeConferenciaAghuAoAlterar && !conferiuAghuLiberacao.value) return false;
  }
  return true;
});

function selecionarAcao(tipo: Exclude<TipoAcao, null>): void {
  acaoSelecionada.value = acaoSelecionada.value === tipo ? null : tipo;
  motivo.value = '';
  observacao.value = '';
  conferiuAghuLiberacao.value = false;
}

function confirmarAcao(): void {
  if (!acaoSelecionada.value || !formularioValido.value) return;

  if (acaoSelecionada.value === 'REALIZADO' || acaoSelecionada.value === 'NAO_COMPARECEU') {
    emit('desfecho', {
      desfecho: acaoSelecionada.value,
      observacao: observacao.value.trim() || null,
      versao: props.acompanhamento.versao,
    });
  } else if (acaoSelecionada.value === 'CANCELAR') {
    emit('cancelar', {
      motivo: motivo.value.trim(),
      aghu_liberacao_conferida: conferiuAghuLiberacao.value,
      versao: props.acompanhamento.versao,
    });
  } else if (acaoSelecionada.value === 'REAGENDAR') {
    emit('reagendar', {
      motivo: motivo.value.trim(),
      aghu_liberacao_conferida: conferiuAghuLiberacao.value,
      versao: props.acompanhamento.versao,
    });
  }

  acaoSelecionada.value = null;
}

function rotuloDesfecho(desfecho: string | null): string {
  if (desfecho === 'REAGENDADO') return 'Reagendado';
  return desfecho ? rotuloStatus(desfecho) : 'Encerrado';
}
</script>

<style scoped>
.painel {
  border: 1px solid #e6dace;
  border-radius: 16px;
  background: #fffdfa;
  box-shadow: 0 5px 18px #643d2410;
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
h3 {
  font-size: 13px;
  font-weight: 800;
  color: #482225;
  margin-bottom: 10px;
}
.subtitulo {
  margin-top: 4px;
  font-size: 12px;
  color: #7d736d;
}
.selo,
.tag-desfecho {
  display: inline-flex;
  align-items: center;
  padding: 5px 10px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 700;
  background: #fff0d9;
  color: #956022;
}
.analise,
.contato {
  background: #e5edf7;
  color: #3d6585;
}
.confirmado {
  background: #f5e7dd;
  color: #8f252b;
}
.agendado,
.realizado {
  background: #e1f1e7;
  color: #266041;
}
.ausencia,
.cancelado {
  background: #f9e2e2;
  color: #962b2b;
}
.btn-acao {
  min-height: 36px;
  padding: 7px 14px;
  border: 1px solid #9b555a;
  border-radius: 9px;
  background: #fffdfa;
  color: #8f252b;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}
.btn-acao:hover,
.btn-acao.selecionado {
  background: #f7e8df;
}
.btn-ok {
  border-color: #2d6a4f;
  color: #266041;
}
.btn-ok:hover,
.btn-ok.selecionado {
  background: #e6f4ea;
}
.btn-alerta {
  border-color: #b46a1c;
  color: #8c5113;
}
.btn-alerta:hover,
.btn-alerta.selecionado {
  background: #fff0d9;
}
.btn-perigo {
  border-color: #a93232;
  color: #962b2b;
}
.btn-perigo:hover,
.btn-perigo.selecionado {
  background: #fae4e4;
}
.caixa-acao {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  border-radius: 12px;
  border: 1px solid #ebd9ca;
  background: #faf7f2;
}
.campo {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.campo span {
  font-size: 11px;
  font-weight: 700;
  color: #62463d;
}
textarea {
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
  min-height: 36px;
  padding: 8px 16px;
  border: 1px solid #8f252b;
  border-radius: 9px;
  background: #8f252b;
  color: #ffffff;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}
.btn-primario:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn-cancelar-form {
  min-height: 36px;
  padding: 8px 14px;
  border: 1px solid #ded5ce;
  border-radius: 9px;
  background: #ffffff;
  color: #5a504b;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.aviso-encerrado {
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid #e8d6c6;
  background: #faf7f2;
  font-size: 12px;
  color: #62463d;
}
.secao-interna {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #eee4db;
}
.lista-historico {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.item-historico {
  padding: 12px;
  border-radius: 10px;
  border: 1px solid #eee4db;
  background: #faf7f2;
  font-size: 12px;
}
.timeline {
  display: flex;
  flex-direction: column;
  gap: 12px;
  list-style: none;
  padding: 0;
  margin: 0;
}
.evento {
  display: flex;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid #eee4db;
  background: #fffdfb;
}
.ponto {
  width: 9px;
  height: 9px;
  margin-top: 5px;
  border-radius: 9999px;
  background: #8f252b;
  flex-shrink: 0;
}
.desc-evento {
  font-size: 12.5px;
  color: #362c28;
}
.transicao {
  margin-top: 3px;
  font-size: 11px;
  font-weight: 700;
  color: #8f252b;
}
.meta {
  font-size: 11px;
  color: #807670;
}
.obs {
  margin-top: 4px;
  font-size: 12px;
  color: #514843;
}
.vazio-lista {
  font-size: 12px;
  color: #8a817c;
}
:where(button, textarea, input):focus-visible {
  outline: 2px solid #8f252b;
  outline-offset: 2px;
}
</style>
