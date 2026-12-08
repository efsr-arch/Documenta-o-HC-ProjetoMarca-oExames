<template>
  <section class="fila space-y-6">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1>Fila de Marcação</h1>
        <p class="subtitulo">
          Confira as solicitações, realize a confirmação com o paciente e acompanhe o registro no AGHU.
        </p>
      </div>
      <span class="demo">
        {{ filas.lotesImportados.length ? 'Demonstração e importação local' : 'Dados demonstrativos · Acompanhamento persistido' }}
      </span>
    </header>

    <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
      <Card v-for="indicador in indicadores" :key="indicador.titulo" class="painel">
        <div class="flex items-center justify-between gap-3">
          <span class="rotulo">{{ indicador.titulo }}</span>
          <component :is="indicador.icone" class="icone" aria-hidden="true" />
        </div>
        <p class="numero">{{ indicador.valor }}</p>
        <p class="legenda">{{ indicador.legenda }}</p>
      </Card>
    </div>

    <Card class="painel">
      <form class="filtros" @submit.prevent>
        <label class="busca">
          <span>Paciente ou protocolo</span>
          <input v-model="filtros.busca" type="search" placeholder="Buscar paciente ou protocolo" />
        </label>
        <label>
          <span>Exame</span>
          <select v-model="filtros.exame">
            <option value="">Todos os exames</option>
            <option v-for="exame in exames" :key="exame">{{ exame }}</option>
          </select>
        </label>
        <label>
          <span>Clínica</span>
          <select v-model="filtros.clinica">
            <option value="">Todas as clínicas</option>
            <option v-for="clinica in clinicas" :key="clinica">{{ clinica }}</option>
          </select>
        </label>
        <label>
          <span>Situação</span>
          <select v-model="filtros.situacao">
            <option value="">Todas as situações</option>
            <option v-for="sit in SITUACOES_FILA" :key="sit" :value="sit">{{ sit }}</option>
          </select>
        </label>
        <FiltroIntervaloDatas
          v-model:data-inicial="filtros.dataInicial"
          v-model:data-final="filtros.dataFinal"
        />
        <button type="button" class="acao limpar" @click="limparFiltros">Limpar filtros</button>
      </form>

      <div class="tabela" tabindex="0" role="region" aria-label="Tabela de solicitações">
        <table>
          <caption class="sr-only">Solicitações para marcação de exames</caption>
          <thead>
            <tr>
              <th scope="col">Protocolo</th>
              <th scope="col">Paciente</th>
              <th scope="col">Exame / clínica</th>
              <th scope="col">Solicitação</th>
              <th scope="col">Situação</th>
              <th scope="col">Responsável</th>
              <th scope="col" aria-sort="descending">Prioridade</th>
              <th scope="col">Ações</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in itensPagina" :key="item.id">
              <td class="protocolo">#{{ item.codigoExterno ?? item.id }}</td>
              <td>{{ item.paciente }}</td>
              <td>
                {{ item.exame }}<span v-if="item.exames && item.exames.length > 1"> +{{ item.exames.length - 1 }}</span>
                <span class="clinica">{{ item.clinica || item.unidadeSolicitante || 'Não informado' }}</span>
              </td>
              <td>{{ formatarData(item.data) }}</td>
              <td>
                <span class="situacao" :class="classeSituacao(item.situacao)">
                  {{ item.situacao }}
                </span>
              </td>
              <td>{{ item.responsavel }}</td>
              <td>
                <IndicadorPrioridade
                  :valor="filas.resultadoPrioridade(item.id)?.pontuacao ?? null"
                  :texto-ausente="filas.resultadoPrioridade(item.id)?.incompleta ? undefined : 'Indisponível'"
                />
                <span v-if="filas.resultadoPrioridade(item.id)?.incompleta && filas.resultadoPrioridade(item.id)?.pontuacao != null"
                  class="text-xs text-stone-700">Há itens a conferir</span>
              </td>
              <td>
                <RouterLink
                  :to="{ name: 'Detalhes da Solicitação', params: { id: item.id }, query: route.query }"
                  class="acao"
                  :aria-label="'Ver detalhes do protocolo ' + (item.codigoExterno ?? item.id)"
                >
                  Acompanhar
                </RouterLink>
              </td>
            </tr>
            <tr v-if="!filtradas.length">
              <td colspan="8" class="vazio">
                <strong>Nenhuma solicitação encontrada</strong>
                <p>Ajuste a busca ou limpe os filtros para visualizar a fila.</p>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="rodape-tabela">
        <p role="status">Mostrando {{ inicio }}–{{ fim }} de {{ filtradas.length }} solicitações</p>
        <PaginacaoTabela
          v-model:pagina="pagina"
          :total="totalPaginas"
          rotulo="Paginação da fila de marcação"
        />
      </div>
    </Card>

    <footer>
      SIGEx-HC · Importações disponíveis nesta sessão
      <span>Critérios clínicos sujeitos à validação do HC-UFPE</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter, RouterLink } from 'vue-router';
import {
  CheckBadgeIcon,
  ClipboardDocumentListIcon,
  ClockIcon,
} from '@heroicons/vue/24/outline';
import Card from '../components/Card.vue';
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import IndicadorPrioridade from '../components/IndicadorPrioridade.vue';
import PaginacaoTabela from '../components/PaginacaoTabela.vue';
import { filtrarSolicitacoes } from '../data/filaMarcacao';
import { limitarPagina } from '../data/paginacao';
import { acompanhamentoService } from '../services/acompanhamentoService';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import {
  classeSituacao,
  rotuloStatus,
  SITUACOES_FILA,
  type AcompanhamentoResumo,
} from '../types/acompanhamento';
import { nomesExames, type SolicitacaoFila } from '../types/solicitacao';

const filas = useFilasAutorizadas();
const route = useRoute();
const router = useRouter();

const acompanhamentosSalvos = ref<AcompanhamentoResumo[]>([]);

const filtros = reactive({
  dataInicial: String(route.query.dataInicial || ''),
  dataFinal: String(route.query.dataFinal || ''),
  busca: String(route.query.busca || ''),
  exame: String(route.query.exame || ''),
  clinica: String(route.query.clinica || ''),
  situacao: String(route.query.situacao || ''),
});
const pagina = ref(Math.max(1, Number(route.query.pagina) || 1));
const tamanhoPagina = 6;

const mapaStatusPersistido = computed(() => {
  const mapa = new Map<string, AcompanhamentoResumo>();
  for (const item of acompanhamentosSalvos.value) {
    if (!mapa.has(item.solicitacao_id)) {
      mapa.set(item.solicitacao_id, item);
    }
  }
  return mapa;
});

const solicitacoesComStatus = computed<SolicitacaoFila[]>(() =>
  filas.marcacao.map((item) => {
    const salvo = mapaStatusPersistido.value.get(item.id);
    if (!salvo) return item;
    return {
      ...item,
      situacao: rotuloStatus(salvo.status),
    };
  }),
);

const exames = computed(() => [...new Set(solicitacoesComStatus.value.flatMap(nomesExames))].sort());
const clinicas = computed(() =>
  [...new Set(solicitacoesComStatus.value.map((item) => item.clinica).filter(Boolean))].sort(),
);
const filtradas = computed(() => filtrarSolicitacoes(solicitacoesComStatus.value, filtros));
const totalPaginas = computed(() => Math.max(1, Math.ceil(filtradas.value.length / tamanhoPagina)));
watch(
  totalPaginas,
  (total) => {
    pagina.value = limitarPagina(pagina.value, total);
  },
  { immediate: true },
);
const itensPagina = computed(() =>
  filtradas.value.slice((pagina.value - 1) * tamanhoPagina, pagina.value * tamanhoPagina),
);
const inicio = computed(() => (filtradas.value.length ? (pagina.value - 1) * tamanhoPagina + 1 : 0));
const fim = computed(() => Math.min(pagina.value * tamanhoPagina, filtradas.value.length));

const indicadores = computed(() => [
  {
    titulo: 'Solicitações na fila',
    valor: filtradas.value.length,
    legenda: 'Conforme os filtros selecionados',
    icone: ClipboardDocumentListIcon,
  },
  {
    titulo: 'Pendentes / em contato',
    valor: filtradas.value.filter((item) =>
      ['Pendente', 'Em análise', 'Contato em andamento'].includes(item.situacao),
    ).length,
    legenda: 'Aguardando confirmação do paciente',
    icone: ClockIcon,
  },
  {
    titulo: 'Confirmados / AGHU',
    valor: filtradas.value.filter((item) =>
      ['Confirmado pelo paciente', 'Agendado no AGHU', 'Realizado'].includes(item.situacao),
    ).length,
    legenda: 'Confirmados, agendados ou realizados',
    icone: CheckBadgeIcon,
  },
]);

function formatarData(data: string): string {
  return data.split('-').reverse().join('/');
}

function limparFiltros(): void {
  Object.assign(filtros, {
    dataInicial: '',
    dataFinal: '',
    busca: '',
    exame: '',
    clinica: '',
    situacao: '',
  });
}

onMounted(async () => {
  try {
    acompanhamentosSalvos.value = await acompanhamentoService.listar();
  } catch {
    // Mantém dados da sessão caso a API não esteja disponível no ambiente de prévia
  }
});

watch(filtros, () => {
  pagina.value = 1;
});
watch(
  [filtros, pagina],
  () => {
    void router.replace({ query: { ...filtros, pagina: String(pagina.value) } });
  },
  { deep: true },
);
</script>

<style scoped>
.fila { color: #482225; }
h1 { font-size: clamp(25px, 3vw, 30px); font-weight: 800; margin-top: 4px; line-height: 1.25; }
.subtitulo { margin-top: 7px; font-size: 13px; color: var(--sigex-muted); }
.painel { border: 1px solid var(--sigex-border); border-radius: 16px; background: var(--sigex-surface); box-shadow: none; }
.rotulo { font-size: 13px; font-weight: 700; color: #776b65; }
.icone { width: 34px; height: 34px; padding: 8px; border-radius: 9px; color: #8f252b; background: #f2dfe0; }
.numero { font-size: 32px; font-weight: 800; margin: 8px 0 3px; }
.legenda { font-size: 12px; color: var(--sigex-muted); }
.demo { color: #8f252b; background: #f5e7dd; border: 1px solid #e8d3c4; border-radius: 20px; padding: 7px 13px; font-size: 12px; font-weight: 700; }
.filtros { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; margin-bottom: 20px; }
.filtros label { flex: 1 1 140px; }
.filtros .busca { flex: 2 1 240px; }
.filtros label span { display: block; font-size: 12px; color: #776b65; margin-bottom: 6px; font-weight: 700; }
input, select { width: 100%; height: 42px; border: 1px solid #ded5ce; border-radius: 9px; background: white; padding: 0 12px; color: #514843; font: inherit; font-size: 12px; }
:where(input, select, button, a):focus-visible { outline: 3px solid #b6686d; outline-offset: 3px; }
.acao { min-height: 40px; display: inline-flex; align-items: center; justify-content: center; border: 1px solid #9b555a; border-radius: 9px; padding: 8px 11px; color: #8f252b; background: #fffdfa; font-size: 12px; font-weight: 800; text-decoration: none; white-space: nowrap; cursor: pointer; }
.acao:hover { background: #f7e8df; }
.acao:disabled { opacity: .4; cursor: default; }
.limpar { height: 42px; border-color: #e6dace; }
.tabela { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; text-align: left; white-space: nowrap; }
th { background: #f5e8dc; padding: 13px 12px; font-size: 12px; color: #62463d; }
th:first-child { border-radius: 8px 0 0 0; }
th:last-child { border-radius: 0 8px 0 0; }
td { padding: 18px 12px; border-bottom: 1px solid #eee4db; font-size: 12px; color: #443b37; }
tbody tr:hover { background: #fcf7f0; }
.protocolo { font-weight: 800; }
.clinica { display: block; font-size: 12px; color: var(--sigex-muted); margin-top: 4px; }
.situacao { display: inline-block; padding: 5px 8px; border-radius: 7px; background: #fff0d9; color: #956022; font-size: 12px; font-weight: 700; }
.situacao.analise, .situacao.contato { background: #e5edf7; color: #3d6585; }
.situacao.confirmado { background: #f5e7dd; color: #8f252b; }
.situacao.agendado, .situacao.realizado { background: #e1f1e7; color: #266041; }
.situacao.ausencia, .situacao.cancelado { background: #f9e2e2; color: #962b2b; }
.rodape-tabela { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding-top: 22px; font-size: 12px; color: var(--sigex-muted); flex-wrap: wrap; }
.vazio { text-align: center; padding: 50px 16px; white-space: normal; }
.vazio p { margin-top: 8px; color: var(--sigex-muted); }
footer { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--sigex-muted); }
</style>
