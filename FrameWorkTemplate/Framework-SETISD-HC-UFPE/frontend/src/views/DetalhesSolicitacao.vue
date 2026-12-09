<template>
  <section class="detalhe space-y-5">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="eyebrow">SIGEX-HC / ACOMPANHAMENTO DE EXAME</p>
        <h1>Detalhes da Solicitação</h1>
        <p class="subtitulo">
          Confirmação do paciente, cópia estruturada para o AGHU, envio de preparo e registro de desfechos.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <RouterLink :to="{ path: '/fila-marcacao', query: route.query }" class="btn-voltar">
          ← Voltar à fila
        </RouterLink>
        <button
          v-if="detalhe"
          type="button"
          class="btn-recarregar"
          :disabled="carregando"
          @click="recarregarAtual"
        >
          Atualizar
        </button>
      </div>
    </header>

    <!-- Seletor de exame quando a solicitação possui múltiplos exames (ex.: CSV AGHU) -->
    <Card v-if="itensExame.length > 1" class="painel">
      <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
        <h2>Exames desta solicitação ({{ itensExame.length }})</h2>
        <span class="meta">Selecione um exame para acompanhar individualmente</span>
      </div>
      <div class="flex flex-wrap gap-2" role="tablist" aria-label="Exames da solicitação">
        <button
          v-for="item in itensExame"
          :key="item.itemKey"
          type="button"
          role="tab"
          class="chip-exame"
          :class="{ ativo: item.itemKey === itemKeySelecionado }"
          :aria-selected="item.itemKey === itemKeySelecionado"
          :disabled="salvando"
          @click="selecionarExame(item)"
        >
          <span>{{ item.exameCodigo ? item.exameCodigo + ' · ' : '' }}{{ item.exameNome }}</span>
        </button>
      </div>
    </Card>

    <Card v-if="prioridadeSelecionada" class="painel" aria-labelledby="titulo-prioridade-protocolo">
      <h2 id="titulo-prioridade-protocolo">Prioridade operacional</h2>
      <ul class="mt-3 space-y-2">
        <li v-for="item in prioridadeSelecionada.itens" :key="item.id" class="rounded-lg border border-stone-200 p-2 text-sm">
          <p class="font-semibold">{{ item.nome }}</p>
          <IndicadorPrioridade
            :valor="item.resultado?.pontuacao ?? null"
            :texto-ausente="item.resultado ? undefined : 'Indisponível para recálculo'"
          />
          <p v-if="item.resultado?.faltantes.length" class="mt-1">
            Critérios a conferir · {{ item.resultado.faltantes.map(criterio => rotulosPrioridade[criterio]).join(', ') }}
          </p>
          <p v-if="item.resultado" class="text-xs text-stone-600">
            Versão {{ item.resultado.versao }}<span v-if="item.congelada"> · Resultado congelado</span>
          </p>
        </li>
      </ul>
    </Card>

    <Card v-if="preparos.length" class="painel space-y-2" aria-labelledby="titulo-preparo">
      <h2 id="titulo-preparo">Preparo do exame</h2>
      <PreparoExame
        v-for="item in preparos"
        :key="JSON.stringify([solicitacaoId, item.id, item.preparo?.numero])"
        :nome="item.nome"
        :codigo="item.codigo"
        :preparo="item.preparo"
      />
    </Card>

    <!-- Alerta de erro -->
    <div v-if="erro" role="alert" class="banner-erro">
      <span>{{ erro }}</span>
      <button type="button" class="btn-recarregar" @click="carregarItemAtual">Tentar novamente</button>
    </div>

    <!-- Estado de carregamento inicial -->
    <Card v-if="carregandoInicial" class="painel">
      <p class="subtitulo">Carregando dados de acompanhamento do exame…</p>
    </Card>

    <!-- Solicitação inexistente -->
    <Card v-else-if="!detalhe && !erro" class="painel">
      <h2>Solicitação não encontrada</h2>
      <p class="subtitulo">
        O protocolo informado não foi localizado na fila nem nos acompanhamentos salvos. Volte à fila para selecionar outra solicitação.
      </p>
    </Card>

    <!-- Conteúdo completo do acompanhamento -->
    <template v-else-if="detalhe">
      <!-- Barra de etapas operacionais -->
      <Card class="painel">
        <ol class="etapas" aria-label="Etapas do acompanhamento do exame">
          <li
            v-for="etapa in etapasProgresso"
            :key="etapa.id"
            class="etapa"
            :class="etapa.estado"
          >
            <span class="indice">{{ etapa.numero }}</span>
            <div>
              <strong>{{ etapa.titulo }}</strong>
              <p>{{ etapa.legenda }}</p>
            </div>
          </li>
        </ol>
      </Card>

      <!-- Resumo da solicitação -->
      <Card class="painel">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2>Dados da solicitação e do exame</h2>
          <span class="situacao" :class="classeSituacao(detalhe.acompanhamento.status)">
            {{ rotuloStatus(detalhe.acompanhamento.status) }}
          </span>
        </div>

        <dl class="dados">
          <div>
            <dt>Protocolo</dt>
            <dd>#{{ detalhe.acompanhamento.codigo_externo || detalhe.acompanhamento.solicitacao_id }}</dd>
          </div>
          <div>
            <dt>Paciente</dt>
            <dd>{{ detalhe.acompanhamento.paciente }}</dd>
          </div>
          <div>
            <dt>Prontuário</dt>
            <dd>{{ detalhe.acompanhamento.prontuario || 'Não informado' }}</dd>
          </div>
          <div>
            <dt>Exame</dt>
            <dd>
              {{ detalhe.acompanhamento.exame_codigo ? detalhe.acompanhamento.exame_codigo + ' · ' : '' }}
              {{ detalhe.acompanhamento.exame_nome }}
            </dd>
          </div>
          <div>
            <dt>Clínica / Unidade solicitante</dt>
            <dd>{{ detalhe.acompanhamento.unidade_solicitante || detalhe.acompanhamento.clinica || 'Não informada' }}</dd>
          </div>
          <div>
            <dt>Data da solicitação</dt>
            <dd>
              {{ formatarDataBr(detalhe.acompanhamento.data_solicitacao) }}
              <template v-if="solicitacaoFila?.dataOriginal">{{ solicitacaoFila.dataOriginal.slice(10) }}</template>
            </dd>
          </div>
          <template v-if="solicitacaoFila">
            <div>
              <dt>Origem</dt>
              <dd>{{ solicitacaoFila.origem === 'AGHU' ? 'AGHU · Importação CSV' : 'Demonstrativa' }}</dd>
            </div>
            <template v-if="solicitacaoFila.origem === 'AGHU'">
              <div>
                <dt>Profissional solicitante</dt>
                <dd>{{ solicitacaoFila.solicitante?.nome || 'Não informado' }}</dd>
              </div>
              <div>
                <dt>Código do profissional</dt>
                <dd>{{ solicitacaoFila.solicitante?.codigo || 'Não informado' }}</dd>
              </div>
            </template>
          </template>
          <div>
            <dt>Marcadora responsável</dt>
            <dd>{{ solicitacaoFila?.responsavel ?? detalhe.acompanhamento.responsavel }}</dd>
          </div>
          <div>
            <dt>Última atualização</dt>
            <dd>{{ formatarDataHoraBr(detalhe.acompanhamento.updated_at) }}</dd>
          </div>
        </dl>

        <div v-if="solicitacaoFila?.informacoesPendentes?.length" class="aviso-pendencias">
          <strong>Informações pendentes na importação</strong>
          <ul class="mt-1 list-disc pl-4">
            <li v-for="pendencia in solicitacaoFila.informacoesPendentes" :key="pendencia">
              {{ pendencia }}
            </li>
          </ul>
        </div>
      </Card>

      <!-- 1. Confirmação do paciente -->
      <ConfirmacaoPacienteCard
        :agendamento-ativo="detalhe.agendamento_ativo"
        :contatos="detalhe.contatos"
        :acoes="acoes"
        :carregando="salvando"
        :versao="detalhe.acompanhamento.versao"
        :local-padrao="detalhe.acompanhamento.unidade_solicitante || detalhe.acompanhamento.clinica || ''"
        @confirmar="aoConfirmarPaciente"
        @registrar-contato="aoRegistrarContato"
      />

      <!-- 2. Painel AGHU e Preparo do Exame -->
      <PainelAghuCard
        v-if="acoes.painelAghuVisivel && detalhe.agendamento_ativo"
        ref="painelAghuRef"
        :acompanhamento="detalhe.acompanhamento"
        :agendamento="detalhe.agendamento_ativo"
        :preparo-sugerido="preparoSelecionado"
        :acoes="acoes"
        :carregando="salvando"
        @registrar-aghu="aoRegistrarAghu"
        @registrar-preparo="aoRegistrarPreparo"
      />

      <!-- 3. Acompanhamento e Desfechos -->
      <AcompanhamentoDesfechoCard
        :acompanhamento="detalhe.acompanhamento"
        :agendamentos-anteriores="detalhe.agendamentos_anteriores"
        :eventos="detalhe.eventos"
        :acoes="acoes"
        :carregando="salvando"
        @desfecho="aoRegistrarDesfecho"
        @cancelar="aoCancelar"
        @reagendar="aoReagendar"
      />
    </template>

    <footer>
      <span>SIGEx-HC · Confirmação do paciente, Painel AGHU e Acompanhamento</span>
      <span>Operações registradas em trilha de auditoria institucional</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { RouterLink, useRoute } from 'vue-router';
import { useToast } from 'vue-toastification';
import Card from '../components/Card.vue';
import IndicadorPrioridade from '../components/IndicadorPrioridade.vue';
import PreparoExame from '../components/PreparoExame.vue';
import { rotulosPrioridade } from '../domain/prioridade';
import ConfirmacaoPacienteCard from '../components/acompanhamento/ConfirmacaoPacienteCard.vue';
import PainelAghuCard from '../components/acompanhamento/PainelAghuCard.vue';
import AcompanhamentoDesfechoCard from '../components/acompanhamento/AcompanhamentoDesfechoCard.vue';
import { acompanhamentoService } from '../services/acompanhamentoService';
import { examesParaPreparo } from '../services/preparoExames';
import { useAuthStore } from '../stores/auth';
import { useCatalogoConfiguravel } from '../stores/catalogoConfiguravel';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import {
  chaveItemExame,
  classeSituacao,
  formatarDataBr,
  formatarDataHoraBr,
  obterAcoesPermitidas,
  rotuloStatus,
  type AcompanhamentoDetalhe,
  type AcompanhamentoResumo,
  type CancelarOuReagendarPayload,
  type ConfirmarPacientePayload,
  type GarantirAcompanhamentoPayload,
  type RegistrarAghuPayload,
  type RegistrarContatoPayload,
  type RegistrarDesfechoPayload,
  type RegistrarPreparoPayload,
} from '../types/acompanhamento';

interface ItemExameOpcao {
  itemKey: string;
  exameId: string;
  exameCodigo: string | null;
  exameNome: string;
}

const route = useRoute();
const auth = useAuthStore();
const filas = useFilasAutorizadas();
const catalogo = useCatalogoConfiguravel();
const toast = useToast();

const detalhe = ref<AcompanhamentoDetalhe | null>(null);
const itensPersistidos = ref<AcompanhamentoResumo[]>([]);
const carregandoInicial = ref(false);
const salvando = ref(false);
const erro = ref('');
const itemKeySelecionado = ref('');
const painelAghuRef = ref<InstanceType<typeof PainelAghuCard> | null>(null);

const carregando = computed(() => carregandoInicial.value || salvando.value);

const solicitacaoId = computed(() => String(route.params.id || ''));

const solicitacaoFila = computed(() =>
  filas.marcacao.find((item) => item.id === solicitacaoId.value),
);
const prioridadeSelecionada = computed(() => solicitacaoFila.value && filas.resultadoPrioridade(solicitacaoId.value));
const preparos = computed(() => solicitacaoFila.value && auth.pode('preparo.copiar')
  ? examesParaPreparo(solicitacaoFila.value, catalogo.resolver)
  : []);
const preparoSelecionado = computed(() => {
  const exameId = itensExame.value.find(item => item.itemKey === itemKeySelecionado.value)?.exameId;
  return preparos.value.find(item => item.id === exameId)?.preparo ?? null;
});

const itensExame = computed<ItemExameOpcao[]>(() => {
  const sol = solicitacaoFila.value;
  if (!sol) return itensPersistidos.value.map(item => ({
    itemKey: item.item_key,
    exameId: item.item_key,
    exameCodigo: item.exame_codigo ?? null,
    exameNome: item.exame_nome,
  }));
  if (sol.exames?.length) {
    return sol.exames.map((exame) => ({
      itemKey: chaveItemExame(sol.id, exame.id || exame.codigo, exame.nome || exame.codigo),
      exameId: exame.id,
      exameCodigo: exame.codigo || null,
      exameNome: exame.nome || exame.codigo,
    }));
  }
  return [
    {
      itemKey: chaveItemExame(sol.id, null, sol.exame),
      exameId: sol.id,
      exameCodigo: null,
      exameNome: sol.exame,
    },
  ];
});

const acoes = computed(() =>
  obterAcoesPermitidas(detalhe.value?.acompanhamento.status ?? 'PENDENTE'),
);

const etapasProgresso = computed(() => {
  const status = detalhe.value?.acompanhamento.status;
  const agendamento = detalhe.value?.agendamento_ativo;
  const encerrado = status === 'REALIZADO' || status === 'NAO_COMPARECEU' || status === 'CANCELADO';
  const confirmou =
    status === 'CONFIRMADO_PACIENTE' || status === 'AGENDADO_AGHU' || status === 'REALIZADO' || status === 'NAO_COMPARECEU';
  const aghuOk =
    status === 'AGENDADO_AGHU' || status === 'REALIZADO' || status === 'NAO_COMPARECEU';
  const preparoOk = Boolean(agendamento?.preparo_enviado_em);

  return [
    {
      id: 'confirmacao',
      numero: 1,
      titulo: 'Confirmação do paciente',
      legenda: confirmou ? 'Vaga confirmada' : 'Contato e aceite',
      estado: confirmou ? 'concluida' : status === 'CANCELADO' ? 'cancelada' : 'atual',
    },
    {
      id: 'aghu',
      numero: 2,
      titulo: 'Registro no AGHU',
      legenda: aghuOk ? 'Marcação confirmada' : 'Cópia e lançamento manual',
      estado: aghuOk ? 'concluida' : status === 'CONFIRMADO_PACIENTE' ? 'atual' : 'pendente',
    },
    {
      id: 'preparo',
      numero: 3,
      titulo: 'Preparo do exame',
      legenda: preparoOk ? 'Orientações enviadas' : 'Envio ao paciente',
      estado: preparoOk ? 'concluida' : aghuOk || status === 'CONFIRMADO_PACIENTE' ? 'atual' : 'pendente',
    },
    {
      id: 'desfecho',
      numero: 4,
      titulo: 'Desfecho',
      legenda: encerrado ? rotuloStatus(status || '') : 'Comparecimento / ausência',
      estado:
        status === 'REALIZADO'
          ? 'concluida'
          : status === 'CANCELADO' || status === 'NAO_COMPARECEU'
            ? 'cancelada'
            : aghuOk
              ? 'atual'
              : 'pendente',
    },
  ];
});

function extrairMensagemErro(err: unknown, padrao: string): string {
  const detalheApi = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  if (typeof detalheApi === 'string' && detalheApi.trim()) return detalheApi;
  return err instanceof Error && err.message ? err.message : padrao;
}

function montarPayloadGarantia(opcao: ItemExameOpcao): GarantirAcompanhamentoPayload {
  const sol = solicitacaoFila.value!;
  const idNumerico = Number(opcao.itemId);
  return {
    item_key: opcao.itemKey,
    item_solicitacao_id: Number.isFinite(idNumerico) && idNumerico > 0 ? idNumerico : null,
    solicitacao_id: sol.id,
    codigo_externo: sol.codigoExterno ?? null,
    paciente: sol.paciente,
    prontuario: sol.prontuario ?? null,
    exame_codigo: opcao.exameCodigo,
    exame_nome: opcao.exameNome,
    clinica: sol.clinica || null,
    unidade_solicitante: sol.unidadeSolicitante ?? null,
    data_solicitacao: sol.data || null,
    responsavel: sol.responsavel || 'Não atribuído',
    situacao_inicial: sol.situacao || 'Pendente',
  };
}

let requisicaoAtual = 0;

async function carregarItemAtual(): Promise<void> {
  const requisicao = ++requisicaoAtual;
  erro.value = '';
  detalhe.value = null;
  if (!auth.pode('solicitacao.ler')) return;
  carregandoInicial.value = true;
  try {
    if (solicitacaoFila.value && itensExame.value.length) {
      const alvo =
        itensExame.value.find((item) => item.itemKey === itemKeySelecionado.value) ??
        itensExame.value[0];
      itemKeySelecionado.value = alvo.itemKey;
      const salvo = await acompanhamentoService.garantir(montarPayloadGarantia(alvo));
      if (requisicao === requisicaoAtual) detalhe.value = salvo;
      return;
    }

    // Fallback: permite recarregar um acompanhamento persistido mesmo após reload da página
    const salvos = itensPersistidos.value.length ? itensPersistidos.value : await acompanhamentoService.listar();
    if (requisicao !== requisicaoAtual) return;
    itensPersistidos.value = salvos.filter(item => item.solicitacao_id === solicitacaoId.value);
    const encontrado = itensPersistidos.value.find(item => item.item_key === itemKeySelecionado.value)
      ?? itensPersistidos.value[0];
    if (encontrado) {
      const salvo = await acompanhamentoService.obter(encontrado.id);
      if (requisicao !== requisicaoAtual) return;
      itemKeySelecionado.value = encontrado.item_key;
      detalhe.value = salvo;
    }
  } catch (err) {
    if (requisicao === requisicaoAtual) {
      erro.value = extrairMensagemErro(err, 'Não foi possível carregar o acompanhamento do exame.');
    }
  } finally {
    if (requisicao === requisicaoAtual) carregandoInicial.value = false;
  }
}

async function selecionarExame(opcao: ItemExameOpcao): Promise<void> {
  if (itemKeySelecionado.value === opcao.itemKey && detalhe.value) return;
  itemKeySelecionado.value = opcao.itemKey;
  await carregarItemAtual();
}

async function recarregarAtual(): Promise<void> {
  if (!detalhe.value) return;
  const requisicao = requisicaoAtual;
  erro.value = '';
  salvando.value = true;
  try {
    const salvo = await acompanhamentoService.obter(detalhe.value.acompanhamento.id);
    if (requisicao === requisicaoAtual) detalhe.value = salvo;
  } catch (err) {
    if (requisicao === requisicaoAtual) erro.value = extrairMensagemErro(err, 'Não foi possível atualizar os dados.');
  } finally {
    if (requisicao === requisicaoAtual) salvando.value = false;
  }
}

async function executarMutacao(
  acao: () => Promise<AcompanhamentoDetalhe>,
  mensagemSucesso: string,
  focarAghu = false,
): Promise<void> {
  const requisicao = requisicaoAtual;
  erro.value = '';
  salvando.value = true;
  try {
    const salvo = await acao();
    if (requisicao !== requisicaoAtual) return;
    detalhe.value = salvo;
    toast.success(mensagemSucesso);
    if (focarAghu) {
      await nextTick();
      painelAghuRef.value?.focarPainel();
    }
  } catch (err) {
    if (requisicao !== requisicaoAtual) return;
    const msg = extrairMensagemErro(err, 'Falha ao salvar operação.');
    erro.value = msg;
    toast.error(msg);
  } finally {
    if (requisicao === requisicaoAtual) salvando.value = false;
  }
}

async function aoRegistrarContato(payload: RegistrarContatoPayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.registrarContato(detalhe.value!.acompanhamento.id, payload),
    'Tentativa de contato registrada com sucesso.',
  );
}

async function aoConfirmarPaciente(payload: ConfirmarPacientePayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.confirmarPaciente(detalhe.value!.acompanhamento.id, payload),
    'Confirmação do paciente registrada! Painel AGHU liberado abaixo.',
    true,
  );
}

async function aoRegistrarAghu(payload: RegistrarAghuPayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.registrarAghu(detalhe.value!.acompanhamento.id, payload),
    'Marcação manual no AGHU registrada com sucesso.',
  );
}

async function aoRegistrarPreparo(payload: RegistrarPreparoPayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.registrarPreparo(detalhe.value!.acompanhamento.id, payload),
    'Envio de preparo ao paciente registrado.',
  );
}

async function aoRegistrarDesfecho(payload: RegistrarDesfechoPayload): Promise<void> {
  if (!detalhe.value) return;
  const texto =
    payload.desfecho === 'REALIZADO'
      ? 'Comparecimento registrado: exame realizado.'
      : 'Ausência registrada para o paciente.';
  await executarMutacao(
    () => acompanhamentoService.registrarDesfecho(detalhe.value!.acompanhamento.id, payload),
    texto,
  );
}

async function aoCancelar(payload: CancelarOuReagendarPayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.cancelar(detalhe.value!.acompanhamento.id, payload),
    'Exame cancelado com registro no histórico.',
  );
}

async function aoReagendar(payload: CancelarOuReagendarPayload): Promise<void> {
  if (!detalhe.value) return;
  await executarMutacao(
    () => acompanhamentoService.reagendar(detalhe.value!.acompanhamento.id, payload),
    'Reagendamento iniciado. Informe a nova vaga confirmada pelo paciente.',
  );
}

watch(
  [solicitacaoId, () => auth.sessaoSigex],
  () => {
    salvando.value = false;
    carregandoInicial.value = false;
    itemKeySelecionado.value = '';
    itensPersistidos.value = [];
    void carregarItemAtual();
  },
  { immediate: true },
);
</script>

<style scoped>
.detalhe {
  color: #482225;
}
.eyebrow {
  color: #8f252b;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.12em;
}
h1 {
  font-size: clamp(24px, 3vw, 29px);
  font-weight: 800;
  margin-top: 4px;
  line-height: 1.25;
}
h2 {
  font-size: 16px;
  font-weight: 800;
}
.subtitulo {
  margin-top: 6px;
  font-size: 13px;
  color: #7d736d;
}
.meta {
  font-size: 12px;
  color: #8a817c;
}
.painel {
  border: 1px solid #e6dace;
  border-radius: 16px;
  background: #fffdfa;
  box-shadow: 0 5px 18px #643d2410;
}
.btn-voltar,
.btn-recarregar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #9b555a;
  border-radius: 9px;
  padding: 8px 13px;
  color: #8f252b;
  background: #fffdfa;
  font-size: 12px;
  font-weight: 800;
  text-decoration: none;
  cursor: pointer;
}
.btn-voltar:hover,
.btn-recarregar:hover:not(:disabled) {
  background: #f7e8df;
}
.chip-exame {
  padding: 7px 12px;
  border-radius: 9px;
  border: 1px solid #dfd0c4;
  background: #faf7f2;
  color: #514843;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
.chip-exame.ativo {
  border-color: #8f252b;
  background: #8f252b;
  color: #ffffff;
}
.banner-erro {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 13px 16px;
  border-radius: 12px;
  border: 1px solid #f2c8c4;
  background: #f9e8e6;
  color: #8f252b;
  font-size: 13px;
  font-weight: 600;
}
.etapas {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  list-style: none;
  padding: 0;
  margin: 0;
}
.etapa {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid #eee4db;
  background: #faf7f2;
}
.etapa.atual {
  border-color: #d6a498;
  background: #fff5ef;
}
.etapa.concluida {
  border-color: #cde3d2;
  background: #f2faf4;
}
.etapa.cancelada {
  border-color: #ecc6c6;
  background: #fdf2f2;
}
.indice {
  width: 24px;
  height: 24px;
  border-radius: 9999px;
  display: grid;
  place-items: center;
  font-size: 11px;
  font-weight: 800;
  flex-shrink: 0;
  background: #eadcd0;
  color: #5c463d;
}
.etapa.atual .indice {
  background: #8f252b;
  color: #ffffff;
}
.etapa.concluida .indice {
  background: #2d6a4f;
  color: #ffffff;
}
.etapa.cancelada .indice {
  background: #a93232;
  color: #ffffff;
}
.etapa strong {
  display: block;
  font-size: 12px;
  color: #362c28;
}
.etapa p {
  margin-top: 2px;
  font-size: 11px;
  color: #7a706a;
}
.dados {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
  margin-top: 16px;
}
.dados div {
  background: #faf7f2;
  padding: 12px 14px;
  border: 1px solid #eee4db;
  border-radius: 10px;
}
dt {
  font-size: 11px;
  color: #8a817c;
}
dd {
  margin-top: 5px;
  font-size: 13px;
  font-weight: 700;
  overflow-wrap: anywhere;
}
.situacao {
  display: inline-block;
  padding: 5px 10px;
  border-radius: 8px;
  background: #fff0d9;
  color: #956022;
  font-size: 11px;
  font-weight: 700;
}
.situacao.analise,
.situacao.contato {
  background: #e5edf7;
  color: #3d6585;
}
.situacao.confirmado {
  background: #f5e7dd;
  color: #8f252b;
}
.situacao.agendado,
.situacao.realizado {
  background: #e1f1e7;
  color: #266041;
}
.situacao.ausencia,
.situacao.cancelado {
  background: #f9e2e2;
  color: #962b2b;
}
.aviso-pendencias {
  margin-top: 16px;
  padding: 12px 14px;
  background: #fff3dd;
  color: #806139;
  font-size: 12px;
  border-radius: 9px;
}
footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 11px;
  color: #938780;
}
</style>
