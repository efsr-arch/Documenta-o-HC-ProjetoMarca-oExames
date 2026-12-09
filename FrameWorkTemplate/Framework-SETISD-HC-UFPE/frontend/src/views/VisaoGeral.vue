<template>
  <section class="space-y-6">
    <!-- Cabeçalho da Seção -->
    <div class="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-[11px] font-bold uppercase tracking-wider text-paper-primary">
          SIGEX-HC / GESTÃO DE EXAMES
        </p>
        <h2 class="mt-0.5 text-2xl font-bold tracking-tight text-paper-text md:text-3xl">
          Visão geral
        </h2>
        <p class="mt-1 text-sm text-[#66615B]">
          Panorama das solicitações, prioridades e indicadores operacionais.
        </p>
      </div>

      <button
        type="button"
        @click="visaoGeralStore.atualizarSimulacao()"
        :disabled="visaoGeralStore.loading"
        class="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#EBD2C4] bg-[#F7E8DF] px-3.5 py-1.5 text-xs font-semibold text-paper-primary transition-colors hover:bg-[#F2DDD1] disabled:cursor-not-allowed disabled:opacity-70"
      >
        <ArrowPathIcon
          class="h-3.5 w-3.5 shrink-0"
          :class="{ 'animate-spin': visaoGeralStore.loading }"
        />
        <span>{{ visaoGeralStore.resumo?.atualizadoEmTexto || 'Atualizado: há 5 min (simulação)' }}</span>
      </button>
    </div>

    <!-- Estado de Erro -->
    <div
      v-if="visaoGeralStore.errorMessage"
      class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#F2C8C4] bg-[#F9E8E6] p-4 text-sm text-[#8F252B]"
      role="alert"
    >
      <span>{{ visaoGeralStore.errorMessage }}</span>
      <button
        type="button"
        @click="visaoGeralStore.carregarResumo()"
        class="rounded-lg border border-[#8F252B]/30 bg-white px-3 py-1.5 text-xs font-semibold text-[#8F252B] hover:bg-[#FAF5EE]"
      >
        Tentar novamente
      </button>
    </div>

    <!-- Estado de Carregamento Inicial -->
    <div
      v-else-if="visaoGeralStore.loading && !visaoGeralStore.resumo"
      class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      aria-busy="true"
    >
      <div
        v-for="indice in 4"
        :key="indice"
        class="h-32 animate-pulse rounded-2xl border border-[#E9DCCB] bg-white/80 p-5"
      />
    </div>

    <!-- Conteúdo Principal do Painel -->
    <template v-else-if="resumo">
      <div class="flex flex-wrap items-end gap-3">
        <FiltroIntervaloDatas v-model:data-inicial="filtros.dataInicial" v-model:data-final="filtros.dataFinal" />
        <button v-if="filtros.dataInicial || filtros.dataFinal" type="button"
          class="rounded-lg border border-[#EBD2C4] px-3 py-2 text-xs font-semibold text-paper-primary"
          @click="filtros.dataInicial = ''; filtros.dataFinal = ''">Limpar filtros</button>
      </div>
      <p v-if="filtros.dataInicial || filtros.dataFinal" role="status" class="text-xs text-paper-text">
        {{ resumo.totalSolicitacoes }} solicitações nas filas de marcação e espera no período.
      </p>
      <p class="text-xs">Situação atual das filas. As datas selecionam os protocolos pela data de solicitação.</p>
      <!-- Linha 1: 4 Cards de KPI -->
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          v-for="kpi in resumo.kpis"
          :key="kpi.id"
          :kpi="kpi"
        />
      </div>

      <!-- Linha 2: Gráficos de Status e Clínicas -->
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <StatusDonutChart
          :items="resumo.porStatus"
          :total="resumo.totalSolicitacoes"
        />
        <ClinicaBarList :items="resumo.porClinica" />
      </div>

      <!-- Linha 3: Pendências que Merecem Atenção -->
      <PendenciasCard :pendencias="resumo.pendencias" />

      <!-- Linha 4: Panorama de Vagas, Capacidade e Incompatibilidades -->
      <section class="rounded-2xl border border-[#E9DCCB] bg-white p-6 shadow-paper">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-base font-bold text-paper-text">
              Capacidade das grades e incompatibilidades
            </h2>
            <p class="mt-0.5 text-xs text-[#8A817C]">
              Acompanhamento em tempo real das vagas configuradas e triagem de incompatibilidades na Fila de Espera.
            </p>
          </div>
          <router-link
            to="/fila-espera"
            class="inline-flex items-center rounded-xl border border-[#D9C7B5] bg-white px-4 py-2 text-xs font-semibold text-paper-text transition-colors hover:border-paper-primary hover:bg-[#FAF5EE] hover:text-paper-primary"
          >
            Gerenciar na Fila de Espera
          </router-link>
        </div>

        <div class="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="rounded-xl border border-[#EDE5DA] bg-[#FAF7F2] p-3.5">
            <p class="text-[11px] font-bold text-[#776B65]">Vagas disponíveis</p>
            <p class="mt-1 text-xl font-extrabold text-paper-text">
              {{ gestao.resumoCapacidade.totalDisponiveis }}
              <span class="text-xs font-semibold text-[#8A817C]">de {{ gestao.resumoCapacidade.totalCapacidade }}</span>
            </p>
            <p class="mt-0.5 text-[11px] text-[#8A817C]">Ocupação global: {{ gestao.resumoCapacidade.taxaOcupacaoGlobal }}%</p>
          </div>
          <div class="rounded-xl border border-[#EDE5DA] bg-[#FAF7F2] p-3.5">
            <p class="text-[11px] font-bold text-[#776B65]">Grades sem vaga / bloqueadas</p>
            <p class="mt-1 text-xl font-extrabold text-[#8F252B]">{{ gestao.resumoCapacidade.gradesCriticas }}</p>
            <p class="mt-0.5 text-[11px] text-[#8A817C]">De {{ gestao.gradesCalculadas.length }} grades configuradas</p>
          </div>
          <div class="rounded-xl border border-[#EDE5DA] bg-[#FAF7F2] p-3.5">
            <p class="text-[11px] font-bold text-[#776B65]">Incompatibilidades na espera</p>
            <p class="mt-1 text-xl font-extrabold text-[#8A5A00]">{{ resumoIncompatibilidades.total }}</p>
            <p class="mt-0.5 text-[11px] text-[#8A817C]">{{ resumoIncompatibilidades.bloqueantes }} bloqueante(s) · {{ resumoIncompatibilidades.alertas }} alerta(s)</p>
          </div>
        </div>
      </section>
    </template>

    <!-- Rodapé da Proposta Visual -->
    <footer class="flex flex-col items-start justify-between gap-2 pt-2 text-xs text-[#8A817C] sm:flex-row sm:items-center">
      <span>SIGEx-HC · Proposta visual para validação com o HC-UFPE</span>
      <span>Dados fictícios · Regras clínicas não homologadas</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import { computed, onMounted, reactive } from 'vue';
import { ArrowPathIcon } from '@heroicons/vue/24/outline';
import KpiCard from '../components/visao-geral/KpiCard.vue';
import StatusDonutChart from '../components/visao-geral/StatusDonutChart.vue';
import ClinicaBarList from '../components/visao-geral/ClinicaBarList.vue';
import PendenciasCard from '../components/visao-geral/PendenciasCard.vue';
import { resumirEntradas } from '../services/entradasRelatorio';
import { useAuthStore } from '../stores/auth';
import { useVisaoGeralStore } from '../stores/visaoGeral';

import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import { resumirFilasNoIntervalo } from '../services/visaoGeralService';

const filtros = reactive({ dataInicial: '', dataFinal: '' });
const filas = useFilasAutorizadas();
const auth = useAuthStore();
const gestao = computed(() => filas.gestaoVagas);
const visaoGeralStore = useVisaoGeralStore();

const resumoIncompatibilidades = computed(() => {
  const todas = [...filas.espera, ...filas.marcacao];
  let total = 0;
  let bloqueantes = 0;
  let alertas = 0;
  for (const item of filas.espera) {
    const analise = gestao.value.analisarSolicitacao(item, todas);
    if (analise.bloqueantesPendentes > 0 || analise.alertasPendentes > 0) total += 1;
    if (analise.bloqueantesPendentes > 0) bloqueantes += 1;
    else if (analise.alertasPendentes > 0) alertas += 1;
  }
  return { total, bloqueantes, alertas };
});

const resumo = computed(() => {
  const base = visaoGeralStore.resumo;
  if (!base || !auth.pode('visao.operacional')) return null;
  const registros = [...filas.marcacao, ...filas.espera];
  const painel = resumirFilasNoIntervalo(base, registros, filtros);
  const { itens } = resumirEntradas(registros, filtros);
  painel.kpis.push({ id: 'itens', titulo: 'Itens de exame', valor: itens, subtitulo: 'Por data da solicitação', icone: 'total' });
  return painel;
});

onMounted(() => {
  if (!visaoGeralStore.resumo) {
    visaoGeralStore.carregarResumo();
  }
});
</script>
