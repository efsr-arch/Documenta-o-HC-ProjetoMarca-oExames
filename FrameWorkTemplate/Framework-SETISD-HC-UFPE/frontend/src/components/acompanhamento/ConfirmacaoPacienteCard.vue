<template>
  <Card class="painel">
    <div class="topo-card">
      <div>
        <h2>Confirmação do paciente</h2>
        <p class="subtitulo">
          Registre as tentativas de contato manual e confirme a vaga aceita pelo paciente antes de lançar no AGHU.
        </p>
      </div>
      <span v-if="agendamentoAtivo" class="selo selo-confirmado">Vaga confirmada</span>
      <span v-else-if="acoes.confirmarPaciente" class="selo selo-pendente">Aguardando aceite</span>
    </div>

    <div v-if="agendamentoAtivo" class="resumo-vaga">
      <div>
        <span class="rotulo-mini">Data e horário</span>
        <strong>{{ formatarDataBr(agendamentoAtivo.data_agendada) }} às {{ agendamentoAtivo.hora_agendada }}</strong>
      </div>
      <div>
        <span class="rotulo-mini">Sala / Unidade executante</span>
        <strong>{{ agendamentoAtivo.local_execucao }}</strong>
      </div>
      <div>
        <span class="rotulo-mini">Confirmado por</span>
        <strong>{{ agendamentoAtivo.confirmado_por }}</strong>
      </div>
      <div>
        <span class="rotulo-mini">Registrado em</span>
        <strong>{{ formatarDataHoraBr(agendamentoAtivo.confirmado_paciente_em) }}</strong>
      </div>
      <div v-if="agendamentoAtivo.slot_referencia">
        <span class="rotulo-mini">Referência da vaga</span>
        <strong>{{ agendamentoAtivo.slot_referencia }}</strong>
      </div>
      <div v-if="agendamentoAtivo.observacao_vaga" class="col-span-full">
        <span class="rotulo-mini">Observação da vaga</span>
        <p class="texto-obs">{{ agendamentoAtivo.observacao_vaga }}</p>
      </div>
    </div>

    <div v-if="acoes.confirmarPaciente" class="grid grid-cols-1 gap-5 lg:grid-cols-2 mt-5">
      <!-- Formulário principal: confirmar vaga aceita pelo paciente -->
      <form class="bloco-form" @submit.prevent="submeterConfirmacao">
        <h3>Confirmar vaga com o paciente</h3>
        <p class="dica">
          Após o aceite do paciente pelo canal institucional, informe a data, o horário e o local combinados.
        </p>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label class="campo">
            <span>Data do exame *</span>
            <input v-model="formConfirmacao.data_agendada" type="date" required />
          </label>
          <label class="campo">
            <span>Horário *</span>
            <input v-model="formConfirmacao.hora_agendada" type="time" required />
          </label>
        </div>

        <label class="campo">
          <span>Sala / Unidade executante *</span>
          <input
            v-model="formConfirmacao.local_execucao"
            type="text"
            placeholder="Ex.: UDI · Sala 02 - Tomografia"
            minlength="2"
            required
          />
        </label>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label class="campo">
            <span>Canal do aceite</span>
            <select v-model="formConfirmacao.canal_contato">
              <option value="WHATSAPP_INSTITUCIONAL">WhatsApp institucional</option>
              <option value="TELEFONE">Telefone</option>
              <option value="PRESENCIAL">Presencial</option>
            </select>
          </label>
          <label class="campo">
            <span>Referência da vaga (opcional)</span>
            <input
              v-model="formConfirmacao.slot_referencia"
              type="text"
              placeholder="Ex.: GRADE-TOMO-MANHA"
            />
          </label>
        </div>

        <label class="campo">
          <span>Observação (opcional)</span>
          <textarea
            v-model="formConfirmacao.observacao_vaga"
            rows="2"
            placeholder="Ex.: Paciente confirmou disponibilidade e informou acompanhante."
          ></textarea>
        </label>

        <button type="submit" class="btn-primario" :disabled="carregando">
          {{ carregando ? 'Registrando…' : 'Confirmar com o paciente' }}
        </button>
      </form>

      <!-- Formulário secundário: registrar tentativa de contato sem aceite -->
      <form class="bloco-form bloco-secundario" @submit.prevent="submeterContato">
        <h3>Registrar tentativa de contato</h3>
        <p class="dica">
          Use para documentar contatos sem resposta, recusa ou solicitação de outra data antes da confirmação.
        </p>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label class="campo">
            <span>Canal *</span>
            <select v-model="formContato.canal" required>
              <option value="WHATSAPP_INSTITUCIONAL">WhatsApp institucional</option>
              <option value="TELEFONE">Telefone</option>
              <option value="PRESENCIAL">Presencial</option>
            </select>
          </label>
          <label class="campo">
            <span>Resultado *</span>
            <select v-model="formContato.resultado" required>
              <option value="SEM_RESPOSTA">Sem resposta</option>
              <option value="OUTRA_DATA">Solicitou outra data</option>
              <option value="RECUSA">Recusa do paciente</option>
              <option value="INDISPONIVEL">Contato indisponível</option>
              <option value="ACEITE">Aceite preliminar</option>
            </select>
          </label>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label class="campo">
            <span>Data proposta (opcional)</span>
            <input v-model="formContato.data_proposta" type="date" />
          </label>
          <label class="campo">
            <span>Horário proposto (opcional)</span>
            <input v-model="formContato.hora_proposta" type="time" />
          </label>
        </div>

        <label class="campo">
          <span>Observação do contato</span>
          <textarea
            v-model="formContato.observacao"
            rows="2"
            placeholder="Ex.: Mensagem enviada no WhatsApp institucional; aguardando retorno."
          ></textarea>
        </label>

        <button type="submit" class="btn-secundario" :disabled="carregando">
          {{ carregando ? 'Salvando…' : 'Registrar contato' }}
        </button>
      </form>
    </div>

    <!-- Histórico de contatos -->
    <div class="mt-5 border-t border-[#eee4db] pt-4">
      <div class="flex items-center justify-between gap-2 mb-3">
        <h3>Histórico de contatos ({{ contatos.length }})</h3>
      </div>

      <p v-if="!contatos.length" class="vazio-lista">
        Nenhuma tentativa de contato registrada para este exame.
      </p>

      <ul v-else class="lista-contatos">
        <li v-for="contato in contatos" :key="contato.id" class="item-contato">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap items-center gap-2">
              <span class="tag-canal">{{ ROTULOS_CANAL[contato.canal] ?? contato.canal }}</span>
              <span class="tag-resultado" :class="{ aceite: contato.resultado === 'ACEITE' }">
                {{ ROTULOS_RESULTADO_CONTATO[contato.resultado] ?? contato.resultado }}
              </span>
              <span v-if="contato.data_proposta" class="meta-proposta">
                Proposta: {{ formatarDataBr(contato.data_proposta) }}
                <template v-if="contato.hora_proposta"> às {{ contato.hora_proposta }}</template>
              </span>
            </div>
            <span class="meta-data">
              {{ contato.registrado_por }} · {{ formatarDataHoraBr(contato.registrado_em) }}
            </span>
          </div>
          <p v-if="contato.observacao" class="obs-contato">{{ contato.observacao }}</p>
        </li>
      </ul>
    </div>
  </Card>
</template>

<script setup lang="ts">
import { reactive } from 'vue';
import Card from '../Card.vue';
import {
  formatarDataBr,
  formatarDataHoraBr,
  ROTULOS_CANAL,
  ROTULOS_RESULTADO_CONTATO,
  type AcoesPermitidas,
  type AgendamentoExame,
  type CanalContato,
  type ConfirmarPacientePayload,
  type ContatoPaciente,
  type RegistrarContatoPayload,
  type ResultadoContato,
} from '../../types/acompanhamento';

const props = defineProps<{
  agendamentoAtivo: AgendamentoExame | null;
  contatos: ContatoPaciente[];
  acoes: AcoesPermitidas;
  carregando: boolean;
  versao: number;
  localPadrao?: string;
}>();

const emit = defineEmits<{
  (e: 'confirmar', payload: ConfirmarPacientePayload): void;
  (e: 'registrar-contato', payload: RegistrarContatoPayload): void;
}>();

const formConfirmacao = reactive<{
  data_agendada: string;
  hora_agendada: string;
  local_execucao: string;
  slot_referencia: string;
  observacao_vaga: string;
  canal_contato: CanalContato;
}>({
  data_agendada: '',
  hora_agendada: '',
  local_execucao: props.localPadrao || '',
  slot_referencia: '',
  observacao_vaga: '',
  canal_contato: 'WHATSAPP_INSTITUCIONAL',
});

const formContato = reactive<{
  canal: CanalContato;
  resultado: ResultadoContato;
  data_proposta: string;
  hora_proposta: string;
  observacao: string;
}>({
  canal: 'WHATSAPP_INSTITUCIONAL',
  resultado: 'SEM_RESPOSTA',
  data_proposta: '',
  hora_proposta: '',
  observacao: '',
});

function submeterConfirmacao(): void {
  emit('confirmar', {
    data_agendada: formConfirmacao.data_agendada,
    hora_agendada: formConfirmacao.hora_agendada,
    local_execucao: formConfirmacao.local_execucao.trim(),
    slot_referencia: formConfirmacao.slot_referencia.trim() || null,
    observacao_vaga: formConfirmacao.observacao_vaga.trim() || null,
    canal_contato: formConfirmacao.canal_contato,
    versao: props.versao,
  });
}

function submeterContato(): void {
  emit('registrar-contato', {
    canal: formContato.canal,
    resultado: formContato.resultado,
    data_proposta: formContato.data_proposta || null,
    hora_proposta: formContato.hora_proposta || null,
    observacao: formContato.observacao.trim() || null,
    versao: props.versao,
  });
  formContato.observacao = '';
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
.selo-confirmado {
  background: #e1f1e7;
  color: #266041;
}
.selo-pendente {
  background: #fff0d9;
  color: #956022;
}
.resumo-vaga {
  margin-top: 16px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  padding: 14px;
  border-radius: 12px;
  border: 1px solid #d5e6d8;
  background: #f3faf5;
}
.rotulo-mini {
  display: block;
  font-size: 11px;
  color: #6b635e;
}
.resumo-vaga strong {
  display: block;
  margin-top: 3px;
  font-size: 13px;
  color: #2f2825;
}
.texto-obs {
  margin-top: 3px;
  font-size: 12px;
  color: #4b433f;
}
.bloco-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  border-radius: 12px;
  border: 1px solid #ebd9ca;
  background: #faf7f2;
}
.bloco-secundario {
  background: #fffdfb;
}
.dica {
  font-size: 12px;
  color: #7a706a;
  line-height: 1.45;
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
input,
select,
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
textarea {
  resize: vertical;
}
:where(input, select, textarea, button):focus-visible {
  outline: 2px solid #8f252b;
  outline-offset: 2px;
}
.btn-primario,
.btn-secundario {
  align-self: flex-start;
  min-height: 38px;
  padding: 8px 16px;
  border-radius: 9px;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
  transition: background-color 0.15s ease;
}
.btn-primario {
  border: 1px solid #8f252b;
  background: #8f252b;
  color: #ffffff;
}
.btn-primario:hover:not(:disabled) {
  background: #731d22;
}
.btn-secundario {
  border: 1px solid #9b555a;
  background: #fffdfa;
  color: #8f252b;
}
.btn-secundario:hover:not(:disabled) {
  background: #f7e8df;
}
button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.vazio-lista {
  font-size: 12px;
  color: #8a817c;
}
.lista-contatos {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.item-contato {
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid #eee4db;
  background: #faf7f2;
}
.tag-canal {
  font-size: 11px;
  font-weight: 700;
  color: #62463d;
}
.tag-resultado {
  padding: 3px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  background: #f4e6db;
  color: #7d4a1e;
}
.tag-resultado.aceite {
  background: #e1f1e7;
  color: #266041;
}
.meta-proposta,
.meta-data {
  font-size: 11px;
  color: #807670;
}
.obs-contato {
  margin-top: 6px;
  font-size: 12px;
  color: #4f4641;
}
</style>
