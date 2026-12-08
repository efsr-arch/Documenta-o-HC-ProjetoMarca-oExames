<template>
  <section class="space-y-4">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <p class="text-[11px] font-bold uppercase tracking-wider text-paper-primary">
          SIGEX-HC / GESTÃO DE EXAMES
        </p>
        <h1 class="mt-0.5 text-2xl font-bold tracking-tight text-paper-text md:text-3xl">Relatórios</h1>
        <p class="mt-1 text-sm text-[#66615B]">Solicitações e itens de exame nas filas do setor, por data de solicitação.</p>
      </div>
      <Button type="button"  @click="exportarRelatorio">
        <template #icon>
          <ArrowDownTrayIcon class="h-4 w-4" aria-hidden="true" />
        </template>
        Exportar CSV
      </Button>
      <Button type="button" @click="imprimir">Imprimir / PDF</Button>
    </header>

    <div
      v-if="exportacaoConcluida"
      class="flex items-center justify-between gap-3 rounded-xl border border-[#D5E6D8] bg-[#EAF5EC] px-4 py-3 text-sm text-[#2D6A4F]"
    >
      <span role="status">CSV agregado exportado com os filtros aplicados.</span>
      <button type="button" class="rounded p-1" aria-label="Dispensar confirmação" @click="exportacaoConcluida = false">
        <XMarkIcon class="h-4 w-4" aria-hidden="true" />
      </button>
    </div>

    <form
      class="grid items-end gap-3 rounded-2xl border border-[#E9DCCB] bg-white px-5 py-4 shadow-paper min-[375px]:grid-cols-2 sm:flex sm:flex-wrap"
      aria-label="Filtros do relatório"
      @submit.prevent="aplicarFiltros"
    >
      <span class="hidden self-center pr-1 text-[11px] font-bold uppercase tracking-wide text-[#776A63] xl:block">
        Filtrar por
      </span>
      <label
        v-for="{ campo, rotulo, opcoes, opcaoGeral } in camposFiltro"
        :key="campo"
        class="grid min-w-0 gap-1 text-xs font-semibold text-[#5C534E] sm:min-w-32"
      >
        {{ rotulo }}
        <select
          v-model="filtros[campo]"
          class="h-[42px] w-full rounded-lg border border-[#DECFC0] bg-white px-3 text-xs font-normal text-paper-text focus-visible:outline-2 focus-visible:outline-paper-primary"
        >
          <option v-if="opcaoGeral" value="">{{ opcaoGeral }}</option>
          <option v-for="opcao in opcoes" :key="opcao.valor" :value="opcao.valor">{{ opcao.rotulo }}</option>
        </select>
      </label>

      <FiltroIntervaloDatas v-model:data-inicial="filtros.dataInicial" v-model:data-final="filtros.dataFinal" />
      <div class="flex flex-wrap items-center gap-2 min-[375px]:col-span-2 sm:ml-auto">
        <button
          v-if="filtrosAlterados"
          type="button"
          class="rounded-lg px-3 py-2 text-xs font-semibold text-paper-primary hover:bg-[#FAF6F0]"
          @click="limparFiltros"
        >
          Limpar filtros
        </button>
        <button
          type="submit"
          class="rounded-lg border border-[#EBD2C4] bg-[#F7E8DF] px-4 py-2 text-xs font-bold text-paper-primary hover:bg-[#F2DDD1]"
        >
          Aplicar filtros
        </button>
      </div>
    </form>

    <p class="text-xs text-[#776A63]" role="status">
      {{ recorteExibido }} · {{ resumo.solicitacoes }}
      {{ resumo.solicitacoes === 1 ? 'solicitação' : 'solicitações' }}
    </p>

    <p v-if="anterior" class="text-sm">
      Período anterior ({{ anterior.inicio }} a {{ anterior.fim }}):
      {{ anterior.resumo.solicitacoes }} solicitações e {{ anterior.resumo.itens }} itens.
    </p>
    <div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5" aria-label="Indicadores do relatório">
      <KpiCard v-for="kpi in indicadores" :key="kpi.id" :kpi="kpi" />
    </div>

    <template v-if="resumo.solicitacoes">
      <SolicitacoesSemanaChart :semanas="resumo.serie" :unidade="resumo.unidade" />
      <table class="w-full bg-white text-left text-sm">
        <caption class="p-2 font-bold">Itens por exame</caption>
        <thead><tr><th scope="col">Exame</th><th scope="col">Itens</th></tr></thead>
        <tbody><tr v-for="[nome, quantidade] in resumo.porExame" :key="nome"><td>{{ nome }}</td><td>{{ quantidade }}</td></tr></tbody>
      </table>
    </template>
    <section v-else class="rounded-2xl border border-[#E9DCCB] bg-white p-8 text-center shadow-paper">
      <ChartBarIcon class="mx-auto mb-3 h-8 w-8 text-paper-primary" aria-hidden="true" />
      <h2 class="font-bold text-paper-text">Nenhuma solicitação encontrada</h2>
      <p class="mt-1 text-sm text-[#66615B]">Altere ou limpe os filtros para visualizar o relatório.</p>
    </section>

    <table class="w-full bg-white text-left text-sm">
      <caption>Solicitações por unidade de origem</caption>
      <tbody><tr v-for="[nome, quantidade] in resumo.porUnidade" :key="nome"><th scope="row">{{ nome }}</th><td>{{ quantidade }}</td></tr></tbody>
    </table>
    <table class="w-full bg-white text-left text-sm">
      <caption>Acompanhamento dos itens registrados e histórico de vagas</caption>
      <tbody><tr v-for="linha in historicos" :key="linha.nome"><th scope="row">{{ linha.nome }}</th><td>{{ linha.valor }}</td></tr></tbody>
    </table>
    <footer class="flex flex-col justify-between gap-2 pt-2 text-xs text-[#776A63] sm:flex-row">
      <span>SIGEx-HC · Proposta visual para validação com o HC-UFPE</span>
      <span>Dados fictícios · Regras clínicas não homologadas</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import { useAuthStore } from '../stores/auth';
import { formatarDataCivil } from '../data/intervaloDatas';
import { computed, ref, shallowRef, watch } from 'vue';
import { ArrowDownTrayIcon, ChartBarIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import SolicitacoesSemanaChart from '../components/relatorios/SolicitacoesSemanaChart.vue';
import Button from '../components/Button.vue';
import KpiCard from '../components/visao-geral/KpiCard.vue';
import { filtrosIniciaisRelatorio } from '../services/relatoriosService';
import { resumirEntradas } from '../services/entradasRelatorio';
import { nomesExames } from '../types/solicitacao';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import { baixarCsvAgregado } from '../services/relatoriosExportacao';
import type { KpiIndicador } from '../types/visaoGeral';

import { indicadoresAcompanhamento } from '../services/indicadoresAcompanhamento';
import { acompanhamentoService } from '../services/acompanhamentoService';
import type { AcompanhamentoDetalhe } from '../types/acompanhamento';

const detalhes = shallowRef<AcompanhamentoDetalhe[] | null>(null);
const auth = useAuthStore();
const filas = useFilasAutorizadas();
const registros = computed(() => auth.pode('relatorio.gerencial') ? [...filas.marcacao, ...filas.espera] : []);
const exames = computed(() => [...new Set([...registros.value.flatMap(nomesExames), ...(detalhes.value ?? []).map(d => d.acompanhamento.exame_nome)])].sort());
const marcadoras = computed(() => [...new Set([...filas.marcacao.map(item => item.responsavel), ...(detalhes.value ?? []).map(d => d.acompanhamento.responsavel)])].sort());
watch(() => auth.sessaoSigex, async (_, __, onCleanup) => {
  let vigente = true;
  onCleanup(() => { vigente = false; });
  detalhes.value = null;
  if (!auth.pode('relatorio.gerencial')) return;
  try {
    const lista = await acompanhamentoService.listar();
    const dados: AcompanhamentoDetalhe[] = [];
    for (let i = 0; i < lista.length && vigente; i += 8) {
      dados.push(...await Promise.all(lista.slice(i, i + 8).map(item => acompanhamentoService.obter(item.id))));
    }
    if (vigente) detalhes.value = dados;
  } catch { /* Uma fonte indisponível mantém os indicadores sem valor. */ }
}, { immediate: true });
const filtros = ref({ ...filtrosIniciaisRelatorio });
const filtrosAplicados = ref({ ...filtrosIniciaisRelatorio });
const exportacaoConcluida = ref(false);

const camposFiltro = computed<{
  campo: 'exame' | 'marcadora';
  rotulo: string;
  opcoes: { valor: string; rotulo: string }[];
  opcaoGeral?: string;
}[]>(() => [
  { campo: 'exame', rotulo: 'Exame', opcaoGeral: 'Todos', opcoes: exames.value.map((valor) => ({ valor, rotulo: valor })) },
  { campo: 'marcadora', rotulo: 'Marcadora', opcaoGeral: 'Todas', opcoes: marcadoras.value.map((valor) => ({ valor, rotulo: valor })) },
]);

const filtrosAlterados = computed(() => filtros.value.dataInicial || filtros.value.dataFinal
  || filtrosAplicados.value.dataInicial || filtrosAplicados.value.dataFinal || camposFiltro.value.some(({ campo }) =>
  filtros.value[campo] !== filtrosIniciaisRelatorio[campo]
  || filtrosAplicados.value[campo] !== filtrosIniciaisRelatorio[campo],
));
const resumo = computed(() => resumirEntradas(registros.value, filtrosAplicados.value));
const historicos = computed(() => indicadoresAcompanhamento(detalhes.value, filtrosAplicados.value));
const anterior = computed(() => {
  const filtros = filtrosAplicados.value;
  if (!filtros.dataInicial || !filtros.dataFinal) return null;
  const inicio = Date.parse(filtros.dataInicial);
  const fim = Date.parse(filtros.dataFinal);
  if (!Number.isFinite(inicio + fim) || inicio > fim) return null;
  const dataFinal = new Date(inicio - 86400000).toISOString().slice(0, 10);
  const dataInicial = new Date(inicio - (fim - inicio) - 86400000).toISOString().slice(0, 10);
  return { inicio: formatarDataCivil(dataInicial), fim: formatarDataCivil(dataFinal),
    resumo: resumirEntradas(registros.value, { ...filtros, dataInicial, dataFinal }) };
});
const recorteExibido = computed(() => {
  const { dataInicial, dataFinal, exame, marcadora } = filtrosAplicados.value;
  const datas = [
    dataInicial && 'Desde ' + formatarDataCivil(dataInicial),
    dataFinal && 'Até ' + formatarDataCivil(dataFinal),
  ].filter(Boolean).join(' · ');
  return [datas || 'Todas as datas', exame, marcadora].filter(Boolean).join(' · ');
});

/** Atualiza os indicadores com os valores selecionados no formulário. */
function aplicarFiltros(): void {
  filtrosAplicados.value = { ...filtros.value };
  exportacaoConcluida.value = false;
}

/** Restaura o demonstrativo inicial e aplica o recorte. */
function limparFiltros(): void {
  filtros.value = { ...filtrosIniciaisRelatorio };
  aplicarFiltros();
}

/** Exporta o resumo atualmente exibido. */
function exportarRelatorio(): void {
  if (!auth.pode('relatorio.gerencial')) return;
  const linhas = [
    ...resumo.value.porUnidade.map(([nome, total]) => ['Unidade', nome, total]),
    ...resumo.value.serie.map(ponto => ['Período', ponto.descricao, ponto.solicitacoes]),
    ...historicos.value.map(linha => [linha.nome, linha.valor]),
  ];
  if (anterior.value) linhas.push(['Período anterior', anterior.value.inicio, anterior.value.fim],
    ['Solicitações anteriores', anterior.value.resumo.solicitacoes], ['Itens anteriores', anterior.value.resumo.itens]);
  baixarCsvAgregado(recorteExibido.value, resumo.value, linhas);
  exportacaoConcluida.value = true;
}

function imprimir() {
  if (auth.pode('relatorio.gerencial')) window.print();
}

const indicadores = computed<KpiIndicador[]>(() => [
  { id: 'total', titulo: 'Solicitações', valor: resumo.value.solicitacoes, subtitulo: 'Protocolos nas filas', icone: 'total' },
  { id: 'itens', titulo: 'Itens de exame', valor: resumo.value.itens, subtitulo: 'No recorte aplicado', icone: 'total' },
]);
</script>

<style scoped>
@media print { form, button, footer { display: none !important; } table { break-inside: avoid; } }
</style>
