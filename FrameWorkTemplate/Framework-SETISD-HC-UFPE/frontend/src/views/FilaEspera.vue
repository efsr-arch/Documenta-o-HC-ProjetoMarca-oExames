<template>
  <section class="fila-espera">
    <header class="cabecalho">
      <div>
        <p class="eyebrow">SIGEX-HC / GESTÃO DE EXAMES</p>
        <h1>Fila de Espera</h1>
        <p class="subtitulo">Gerencie solicitações sem vaga disponível, capacidade das grades e incompatibilidades.</p>
      </div>
      <div class="acoes-cabecalho">
        <button type="button" class="acao exportar" :disabled="!filtradas.length" @click="exportarLista">
          <ArrowDownTrayIcon class="h-4 w-4" aria-hidden="true" />
          Exportar lista
        </button>
      </div>
    </header>

    <div class="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      <Card v-for="indicador in indicadores" :key="indicador.titulo" class="painel indicador">
        <div class="flex items-center justify-between gap-3">
          <h2>{{ indicador.titulo }}</h2>
          <span class="icone-kpi" aria-hidden="true">
            <component :is="indicador.icone" v-if="indicador.icone" class="h-4 w-4" />
            <template v-else>⌛</template>
          </span>
        </div>
        <p class="valor">{{ indicador.valor }}</p>
        <p class="legenda">{{ indicador.legenda }}</p>
      </Card>
    </div>

    <p class="aviso">
      <strong>Como funciona</strong> · A equipe acompanha a disponibilidade de vagas e capacidade das grades, valida
      incompatibilidades clínicas ou entre exames e encaminha as solicitações aptas para a Fila de Marcação. O
      agendamento
      oficial é feito manualmente no AGHU.
    </p>

    <Card class="painel painel-tabela">
      <!-- Abas operacionais -->
      <div class="abas" role="tablist" aria-label="Seções da gestão da fila de espera">
        <button type="button" role="tab" class="aba" :class="{ ativa: abaAtiva === 'fila' }"
          :aria-selected="abaAtiva === 'fila'" @click="abaAtiva = 'fila'">
          Solicitações na fila
          <span class="contador-aba">{{ filas.espera.length }}</span>
        </button>
        <button type="button" role="tab" class="aba" :class="{ ativa: abaAtiva === 'capacidade' }"
          :aria-selected="abaAtiva === 'capacidade'" @click="abaAtiva = 'capacidade'">
          Vagas e Capacidade
          <span class="contador-aba" :class="{ alerta: gestao.resumoCapacidade.gradesCriticas > 0 }">
            {{ gestao.resumoCapacidade.totalDisponiveis }} livres
          </span>
        </button>
        <button type="button" role="tab" class="aba" :class="{ ativa: abaAtiva === 'incompatibilidades' }"
          :aria-selected="abaAtiva === 'incompatibilidades'" @click="abaAtiva = 'incompatibilidades'">
          Regras de Incompatibilidade
          <span class="contador-aba">{{gestao.regras.filter(r => r.ativa).length}} ativas</span>
        </button>
      </div>

      <!-- Aba 1: Solicitações na fila -->
      <div v-if="abaAtiva === 'fila'" role="tabpanel">
        <!-- Painel rápido de disponibilidade por exame -->
        <div class="faixa-vagas" aria-label="Resumo rápido de vagas por exame">
          <button v-for="grade in gestao.gradesCalculadas" :key="grade.id" type="button" class="chip-grade" :class="[
            classeStatusGrade(grade.status),
            { selecionado: filtros.exame === grade.exame },
          ]" :title="'Filtrar por ' + grade.exame + ' (' + grade.vagasDisponiveis + ' vagas disponíveis)'"
            @click="alternarFiltroExame(grade.exame)">
            <span class="ponto" aria-hidden="true"></span>
            <strong>{{ grade.exame }}</strong>
            <span>
              {{
                grade.bloqueada
                  ? 'Bloqueada'
                  : grade.vagasDisponiveis + '/' + grade.capacidadeOperacional + ' vagas'
              }}
            </span>
          </button>
          <button type="button" class="link-gerenciar" @click="abaAtiva = 'capacidade'">
            Ajustar vagas e capacidade →
          </button>
        </div>

        <form class="filtros" @submit.prevent>
          <label class="busca">
            <span class="sr-only">Buscar paciente ou protocolo</span>
            <MagnifyingGlassIcon class="icone-busca" aria-hidden="true" />
            <input ref="campoBusca" v-model="filtros.busca" type="search" placeholder="Buscar paciente ou protocolo" />
          </label>
          <label class="filtro">
            <span class="sr-only">Filtrar por exame</span>
            <select v-model="filtros.exame">
              <option value="">Exame</option>
              <option v-for="exame in exames" :key="exame">{{ exame }}</option>
            </select>
          </label>
          <label class="filtro">
            <span class="sr-only">Filtrar por clínica</span>
            <select v-model="filtros.clinica">
              <option value="">Clínica</option>
              <option v-for="clinica in clinicas" :key="clinica">{{ clinica }}</option>
            </select>
          </label>
          <label class="filtro">
            <span class="sr-only">Filtrar por tempo de espera</span>
            <select v-model="faixaEspera">
              <option value="">Tempo de espera</option>
              <option v-for="faixa in faixasEspera" :key="faixa.rotulo" :value="faixa">{{ faixa.rotulo }}</option>
            </select>
          </label>
          <label class="filtro">
            <span class="sr-only">Filtrar por disponibilidade de vaga</span>
            <select v-model="filtroVaga">
              <option value="">Vagas</option>
              <option value="com-vaga">Com vaga disponível</option>
              <option value="sem-vaga">Sem vaga / bloqueada</option>
            </select>
          </label>
          <label class="filtro">
            <span class="sr-only">Filtrar por incompatibilidade</span>
            <select v-model="filtroIncompatibilidade">
              <option value="">Incompatibilidade</option>
              <option value="aptas">Sem impedimentos</option>
              <option value="alerta">Com alerta</option>
              <option value="bloqueante">Bloqueante</option>
            </select>
          </label>
          <FiltroIntervaloDatas v-model:data-inicial="filtros.dataInicial" v-model:data-final="filtros.dataFinal" />
          <button v-if="filtrosAtivos" type="button" class="acao limpar" @click="limparFiltros">Limpar filtros</button>
        </form>

        <div class="tabela" role="region" aria-label="Lista de espera" tabindex="0">
          <table>
            <caption class="sr-only">Solicitações que aguardam disponibilidade de vaga</caption>
            <thead>
              <tr>
                <th scope="col">Protocolo</th>
                <th scope="col">Paciente</th>
                <th scope="col">Exame</th>
                <th scope="col" :aria-sort="ordemEspera === 'prioridade' ? 'none' : ordemEspera">
                  <button type="button" class="ordenar"
                    :aria-label="ordemEspera === 'ascending' ? 'Ordenar por maior espera' : 'Ordenar por menor espera'"
                    @click="alternarOrdemTemporal">
                    Tempo de espera
                    <ChevronDownIcon class="h-3 w-3" :class="{ 'rotate-180': ordemEspera === 'ascending' }"
                      aria-hidden="true" />
                  </button>
                </th>

                <th scope="col" :aria-sort="ordemEspera === 'prioridade' ? 'descending' : 'none'">
                  <button type="button" class="ordenar" @click="ordemEspera = 'prioridade'">
                    Prioridade
                  </button>
                </th>
                <th scope="col">Vaga / Capacidade</th>
                <th scope="col">Incompatibilidade</th>
                <th scope="col">Situação</th>
                <th scope="col">Ações</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="{ item, analise } in itensPaginaComAnalise" :key="item.id">
                <td class="protocolo">#{{ item.id }}</td>
                <td>{{ item.paciente }}</td>
                <td>{{ item.exame }}</td>
                <td>{{ formatarDias(item.diasCorridos) }}</td>
                <td>
                  <IndicadorPrioridade :valor="filas.resultadoPrioridade(item.id)?.pontuacao ?? null" />
                </td>
                <td>
                  <span class="badge-celula" :class="classeBadgeVaga(analise.disponibilidade)">
                    {{ textoBadgeVaga(analise.disponibilidade) }}
                  </span>
                </td>
                <td>
                  <span class="badge-celula" :class="classeBadgeIncompatibilidade(analise)">
                    {{ textoBadgeIncompatibilidade(analise) }}
                  </span>
                </td>
                <td><span class="situacao">{{ item.situacao }}</span></td>
                <td>
                  <button type="button" class="acao detalhes" :aria-label="'Ver detalhes do protocolo ' + item.id"
                    @click="abrirDetalhes(item)">
                    Ver detalhes
                  </button>
                </td>
              </tr>
              <tr v-if="!filtradas.length">
                <td colspan="9" class="vazio">
                  <strong>{{ filas.espera.length ? 'Nenhuma solicitação encontrada' : 'Fila de espera vazia' }}</strong>
                  <p>{{ filas.espera.length ? 'Ajuste a busca ou limpe os filtros.' : 'No momento, nenhuma solicitação aguarda vaga.' }}</p>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="rodape-tabela">
          <p role="status">Mostrando {{ itensPagina.length }} de {{ filtradas.length }} solicitações</p>
          <PaginacaoTabela v-if="filtradas.length" v-model:pagina="pagina" :total="totalPaginas"
            rotulo="Paginação da fila de espera" />
        </div>
      </div>

      <!-- Aba 2: Gestão de Vagas e Capacidade -->
      <div v-else-if="abaAtiva === 'capacidade'" role="tabpanel">
        <PainelCapacidadeVagas />
      </div>

      <!-- Aba 3: Gestão de Regras de Incompatibilidade -->
      <div v-else role="tabpanel">
        <PainelIncompatibilidades />
      </div>
    </Card>

    <dialog ref="dialogo" class="dialogo" aria-labelledby="titulo-dialogo" @close="fecharDetalhes">
      <template v-if="selecionada && analiseSelecionada">
        <header>
          <h2 id="titulo-dialogo">{{ confirmando ? 'Confirmar encaminhamento' : 'Detalhes da Solicitação' }}</h2>
          <button type="button" class="acao fechar" aria-label="Fechar modal" autofocus @click="dialogo?.close()">
            <XMarkIcon class="h-4 w-4" aria-hidden="true" />
          </button>
        </header>

        <template v-if="confirmando">
          <div class="space-y-3">
            <p class="confirmacao">
              Encaminhar <strong>{{ selecionada.paciente }}</strong> para <strong>{{ selecionada.exame }}</strong> na
              Fila de Marcação?
              A data original da solicitação será preservada e <strong>1 vaga será reservada</strong> na grade
              <template v-if="analiseSelecionada.disponibilidade.grade">
                ({{ analiseSelecionada.disponibilidade.grade.equipamento }} — restarão
                <strong>{{ Math.max(0, analiseSelecionada.disponibilidade.vagasDisponiveis - 1) }}</strong> vaga(s)).
              </template>
            </p>

            <div v-if="analiseSelecionada.alertasPendentes > 0" class="alerta-modal">
              <strong>Atenção: {{ analiseSelecionada.alertasPendentes }} alerta(s) de incompatibilidade
                pendente(s)</strong>
              <ul class="mt-1 list-disc pl-4">
                <li
                  v-for="occ in analiseSelecionada.incompatibilidades.filter(i => i.severidade === 'alerta' && !i.resolvida)"
                  :key="occ.regraId">
                  {{ occ.titulo }} — {{ occ.orientacao }}
                </li>
              </ul>
              <label v-if="gestao.parametros.exigirJustificativaAlerta" class="campo-justificativa">
                <span>Justificativa clínica para encaminhamento com alerta</span>
                <textarea v-model="justificativaEncaminhamento" rows="2"
                  placeholder="Ex: Creatinina conferida no AGHUx (0,9 mg/dL); paciente liberado para contraste." />
              </label>
            </div>
          </div>

          <footer>
            <button ref="cancelar" type="button" class="acao" @click="voltarAosDetalhes">Voltar</button>
            <Button type="button"
              :disabled="analiseSelecionada.alertasPendentes > 0 && gestao.parametros.exigirJustificativaAlerta && !justificativaEncaminhamento.trim()"
              @click="confirmarEncaminhamento">
              Confirmar encaminhamento
            </Button>
          </footer>
        </template>

        <template v-else>
          <DetalhesEspera :item="selecionada" :prioridade="filas.resultadoPrioridade(selecionada.id)"
            :analise="analiseSelecionada" :condicoes="gestao.condicoesDoProtocolo(selecionada.id)"
            :pode-gerenciar-vagas="podeGerenciarVagas" :pode-registrar-parecer="podeRegistrarParecer"
            :pode-registrar-condicoes="podeRegistrarCondicoes" @abrir-vaga-extra="abrirVagaExtraNoModal"
            :limite-ocupacao-critica="gestao.parametros.alertaOcupacaoCriticaPct"
            @adicionar-condicao="adicionarCondicaoNoModal" @remover-condicao="removerCondicaoNoModal"
            @resolver-incompatibilidade="payload => resolverIncompatibilidadeNoModal(payload.regraId, payload.justificativa)"
            @reabrir-incompatibilidade="reabrirIncompatibilidadeNoModal" />

          <p v-if="!analiseSelecionada.podeEncaminhar" class="bloqueio-encaminhamento" role="status">
            <strong>Encaminhamento bloqueado:</strong> {{ analiseSelecionada.motivoBloqueio }}
          </p>

          <footer>
            <button v-if="!analiseSelecionada.disponibilidade.temVaga" type="button" class="acao"
              @click="irParaCapacidade">
              Gerenciar vagas e capacidade
            </button>
            <button ref="encaminhar" type="button" class="acao primaria" :disabled="!analiseSelecionada.podeEncaminhar"
              @click="abrirConfirmacao">
              Encaminhar para a Fila de Marcação
            </button>
          </footer>
        </template>
      </template>
    </dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import {
  ArrowDownTrayIcon,
  CalendarDaysIcon,
  ChevronDownIcon,
  ExclamationTriangleIcon,
  MagnifyingGlassIcon,
  XMarkIcon,
} from '@heroicons/vue/24/outline';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import PaginacaoTabela from '../components/PaginacaoTabela.vue';
import IndicadorPrioridade from '../components/IndicadorPrioridade.vue';
import DetalhesEspera from '../components/fila-espera/DetalhesEspera.vue';
import PainelCapacidadeVagas from '../components/fila-espera/PainelCapacidadeVagas.vue';
import PainelIncompatibilidades from '../components/fila-espera/PainelIncompatibilidades.vue';
import { resumirEspera } from '../data/filaEspera';
import { filtrarSolicitacoes } from '../data/filaMarcacao';
import { useAuthStore } from '../stores/auth';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import type { SolicitacaoEspera } from '../types/filaEspera';
import type { AnaliseDisponibilidade, AnaliseSolicitacao, StatusGrade } from '../types/gestaoVagas';

const filas = useFilasAutorizadas();
const auth = useAuthStore();
const gestao = computed(() => filas.gestaoVagas);
const toast = useToast();
const podeGerenciarVagas = computed(() =>
  auth.pode('coordenacao.acessar'),
);
const podeRegistrarParecer = computed(() =>
  auth.pode('coordenacao.acessar'),
);

const podeRegistrarCondicoes = computed(() =>
  auth.pode('fila.operar'),
);

const abaAtiva = ref<'fila' | 'capacidade' | 'incompatibilidades'>('fila');
const filtrosIniciais = { dataInicial: '', dataFinal: '', busca: '', exame: '', clinica: '', situacao: '' };
const filtros = reactive({ ...filtrosIniciais });
const faixasEspera = [
  { rotulo: 'Até 7 dias', inicio: 0, fim: 7 },
  { rotulo: '8 a 14 dias', inicio: 8, fim: 14 },
  { rotulo: '15 dias ou mais', inicio: 15, fim: Infinity },
];
const faixaEspera = ref<(typeof faixasEspera)[number] | ''>('');
const filtroVaga = ref<'' | 'com-vaga' | 'sem-vaga'>('');
const filtroIncompatibilidade = ref<'' | 'aptas' | 'alerta' | 'bloqueante'>('');
const ordemEspera = ref<'prioridade' | 'ascending' | 'descending'>('prioridade');
function alternarOrdemTemporal(): void {
  ordemEspera.value = ordemEspera.value === 'ascending' ? 'descending' : 'ascending';
}
const pagina = ref(1);
const tamanhoPagina = 5;

const dialogo = ref<HTMLDialogElement>();
const campoBusca = ref<HTMLInputElement>();
const cancelar = ref<HTMLButtonElement>();
const encaminhar = ref<HTMLButtonElement>();
const selecionada = ref<SolicitacaoEspera>();
const confirmando = ref(false);
const justificativaEncaminhamento = ref('');

const todasSolicitacoes = computed(() => [...filas.espera, ...filas.marcacao]);

const analisesPorId = computed(() => {
  const mapa = new Map<string, AnaliseSolicitacao>();
  for (const item of filas.espera) {
    mapa.set(item.id, gestao.value.analisarSolicitacao(item, todasSolicitacoes.value));
  }
  return mapa;
});

const analiseSelecionada = computed(() => {
  if (!selecionada.value) return undefined;
  return analisesPorId.value.get(selecionada.value.id)
    ?? gestao.value.analisarSolicitacao(selecionada.value, todasSolicitacoes.value);
});

const exames = computed(() => [...new Set(filas.espera.map(item => item.exame))].sort());
const clinicas = computed(() => [...new Set(filas.espera.map(item => item.clinica))].sort());
const filtrosAtivos = computed(() => Boolean(
  filtros.busca
  || filtros.exame
  || filtros.clinica
  || filtros.dataInicial
  || filtros.dataFinal
  || faixaEspera.value
  || filtroVaga.value
  || filtroIncompatibilidade.value,
));

const filtradas = computed(() => {
  const faixa = faixaEspera.value;
  const itens = filtrarSolicitacoes(filas.espera, filtros);
  const resultado = itens.filter(item => {
    if (faixa && (item.diasCorridos < faixa.inicio || item.diasCorridos > faixa.fim)) return false;
    const analise = analisesPorId.value.get(item.id);
    if (!analise) return true;
    if (filtroVaga.value === 'com-vaga' && !analise.disponibilidade.temVaga) return false;
    if (filtroVaga.value === 'sem-vaga' && analise.disponibilidade.temVaga) return false;
    if (filtroIncompatibilidade.value === 'aptas' && (analise.bloqueantesPendentes > 0 || analise.alertasPendentes > 0)) return false;
    if (filtroIncompatibilidade.value === 'alerta' && analise.alertasPendentes === 0) return false;
    if (filtroIncompatibilidade.value === 'bloqueante' && analise.bloqueantesPendentes === 0) return false;
    return true;
  });

  if (ordemEspera.value === 'prioridade') {
    return resultado;
  }

  return resultado.sort((a, b) =>
    ordemEspera.value === 'ascending'
      ? a.diasCorridos - b.diasCorridos
      : b.diasCorridos - a.diasCorridos
  );
});

const totalPaginas = computed(() => Math.max(1, Math.ceil(filtradas.value.length / tamanhoPagina)));
const itensPagina = computed(() => filtradas.value.slice((pagina.value - 1) * tamanhoPagina, pagina.value * tamanhoPagina));
const itensPaginaComAnalise = computed(() =>
  itensPagina.value.map(item => ({
    item,
    analise: analisesPorId.value.get(item.id) ?? gestao.value.analisarSolicitacao(item, todasSolicitacoes.value),
  })),
);

const resumoEspera = computed(() => filtros.dataInicial || filtros.dataFinal
  ? resumirEspera(filtradas.value)
  : filas.resumoEspera);

const resumoIncompatibilidades = computed(() => {
  let comImpedimento = 0;
  let bloqueantes = 0;
  for (const analise of analisesPorId.value.values()) {
    if (analise.bloqueantesPendentes > 0 || analise.alertasPendentes > 0) comImpedimento += 1;
    if (analise.bloqueantesPendentes > 0) bloqueantes += 1;
  }
  return { comImpedimento, bloqueantes };
});

const indicadores = computed(() => [
  {
    titulo: 'Aguardando vaga',
    valor: resumoEspera.value.total,
    legenda: 'Solicitações na espera',
  },
  {
    titulo: 'Vagas disponíveis',
    valor: gestao.value.resumoCapacidade.totalDisponiveis,
    legenda: `Ocupação global: ${gestao.value.resumoCapacidade.taxaOcupacaoGlobal}%`,
    icone: CalendarDaysIcon,
  },
  {
    titulo: 'Maior tempo de espera',
    valor: formatarDias(resumoEspera.value.maiorEspera),
    legenda: `${resumoEspera.value.totalExames} exame(s) na fila`,
  },
  {
    titulo: 'Com incompatibilidade',
    valor: resumoIncompatibilidades.value.comImpedimento,
    legenda: `${resumoIncompatibilidades.value.bloqueantes} bloqueante(s) · ${resumoIncompatibilidades.value.comImpedimento - resumoIncompatibilidades.value.bloqueantes} alerta(s)`,
    icone: ExclamationTriangleIcon,
  },
]);

watch(
  [
    filtros,
    faixaEspera,
    filtroVaga,
    filtroIncompatibilidade,
    ordemEspera,
  ],
  () => {
    pagina.value = 1;
  }
);
watch(totalPaginas, total => { pagina.value = Math.min(pagina.value, total); });

function formatarDias(dias: number): string {
  return dias + (dias === 1 ? ' dia' : ' dias');
}

function alternarFiltroExame(exame: string): void {
  filtros.exame = filtros.exame === exame ? '' : exame;
}

function limparFiltros(): void {
  Object.assign(filtros, filtrosIniciais);
  faixaEspera.value = '';
  filtroVaga.value = '';
  filtroIncompatibilidade.value = '';
  campoBusca.value?.focus();
}

function classeStatusGrade(status: StatusGrade): string {
  if (status === 'Disponível') return 'ok';
  if (status === 'Últimas vagas') return 'atencao';
  return 'esgotada';
}

function classeBadgeVaga(disp: AnaliseDisponibilidade): string {
  if (disp.statusVaga === 'Disponível') return 'ok';
  if (disp.statusVaga === 'Últimas vagas') return 'atencao';
  return 'bloqueante';
}

function textoBadgeVaga(disp: AnaliseDisponibilidade): string {
  if (disp.statusVaga === 'Sem grade') return 'Sem grade';
  if (disp.statusVaga === 'Bloqueada') return 'Bloqueada';
  if (disp.vagasDisponiveis === 0) return `Sem vaga (0/${disp.capacidadeOperacional})`;
  return `${disp.vagasDisponiveis} livre(s) (${disp.taxaOcupacao}%)`;
}

function classeBadgeIncompatibilidade(analise: AnaliseSolicitacao): string {
  if (analise.bloqueantesPendentes > 0) return 'bloqueante';
  if (analise.alertasPendentes > 0) return 'atencao';
  return 'ok';
}

function textoBadgeIncompatibilidade(analise: AnaliseSolicitacao): string {
  if (analise.bloqueantesPendentes > 0) return `${analise.bloqueantesPendentes} bloqueante(s)`;
  if (analise.alertasPendentes > 0) return `${analise.alertasPendentes} alerta(s)`;
  if (analise.resolvidas > 0) return 'Liberada';
  return 'Sem bloqueios';
}

async function abrirDetalhes(item: SolicitacaoEspera): Promise<void> {
  selecionada.value = item;
  justificativaEncaminhamento.value = '';
  await nextTick();
  dialogo.value?.showModal();
}

function fecharDetalhes(): void {
  selecionada.value = undefined;
  confirmando.value = false;
  justificativaEncaminhamento.value = '';
}

async function abrirConfirmacao(): Promise<void> {
  if (!analiseSelecionada.value?.podeEncaminhar) return;
  confirmando.value = true;
  await nextTick();
  cancelar.value?.focus();
}

async function voltarAosDetalhes(): Promise<void> {
  confirmando.value = false;
  await nextTick();
  encaminhar.value?.focus();
}

function abrirVagaExtraNoModal(gradeId: string): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode abrir vagas extras.');
    return;
  }

  const res = gestao.value.ajustarVagasExtras(
    gradeId,
    1,
    auth.sessaoSigex!.identidadeId,
  );

  if (res.ok) {
    toast.success('1 vaga extra adicionada à grade.');
  } else {
    toast.error(res.erro ?? 'Não foi possível adicionar vaga extra.');
  }
}

function adicionarCondicaoNoModal(condicao: string): void {
  const item = selecionada.value;

  if (!item || !podeRegistrarCondicoes.value) return;

  if (!filas.espera.some(s => s.id === item.id)) return;

  gestao.value.adicionarCondicaoProtocolo(
    item.id,
    condicao,
    auth.sessaoSigex!.identidadeId,
  );
}

function removerCondicaoNoModal(condicao: string): void {
  const item = selecionada.value;

  if (!item || !podeRegistrarParecer.value) return;

  if (!filas.espera.some(s => s.id === item.id)) return;

  gestao.value.removerCondicaoProtocolo(
    item.id,
    condicao,
    auth.sessaoSigex!.identidadeId,
  );
}

function reabrirIncompatibilidadeNoModal(regraId: string): void {
  const item = selecionada.value;

  if (!item || !podeRegistrarParecer.value) return;

  if (!filas.espera.some(s => s.id === item.id)) return;

  gestao.value.reabrirIncompatibilidade(
    item.id,
    regraId,
    auth.sessaoSigex!.identidadeId,
  );
}

function resolverIncompatibilidadeNoModal(
  regraId: string,
  justificativa: string,
): void {
  const item = selecionada.value;

  if (!item || !podeRegistrarParecer.value) {
    toast.error('Sua sessão não pode registrar este parecer.');
    return;
  }

  if (!filas.espera.some(s => s.id === item.id)) return;

  const ocorrencia = analiseSelecionada.value
    ?.incompatibilidades.find(
      i => i.regraId === regraId && !i.resolvida
    );

  if (!ocorrencia) {
    toast.error('Incompatibilidade pendente não encontrada.');
    return;
  }

  const res = gestao.value.resolverIncompatibilidade(
    item.id,
    regraId,
    justificativa,
    auth.sessaoSigex!.identidadeId,
  );

  if (res.ok) {
    toast.success('Parecer registrado e incompatibilidade liberada.');
  } else {
    toast.error(res.erro ?? 'Informe a justificativa.');
  }
}

function irParaCapacidade(): void {
  dialogo.value?.close();
  abaAtiva.value = 'capacidade';
}

async function confirmarEncaminhamento(): Promise<void> {
  if (!auth.pode('fila.operar')) return;
  const item = selecionada.value;
  if (!item) return;

  const resultado = filas.encaminharComGestao(item.id, {
    justificativaAlerta: justificativaEncaminhamento.value,
  });

  if (!resultado.ok) {
    toast.error(resultado.erro ?? 'Não foi possível encaminhar a solicitação.');
    return;
  }

  dialogo.value?.close();
  const sufixoVaga = typeof resultado.vagasRestantes === 'number'
    ? ` · 1 vaga reservada (restam ${resultado.vagasRestantes}).`
    : '.';
  toast.success(`${item.paciente} encaminhado para a Fila de Marcação (${item.exame})${sufixoVaga}`);
  await nextTick();
  campoBusca.value?.focus();
}

function exportarLista(): void {
  if (!auth.pode('fila.operar')) return;
  const colunas = [
    'Protocolo',
    'Paciente',
    'Exame',
    'Clínica',
    'Data original',
    'Dias corridos',
    'Indicador (0–100)',
    'Vaga / Capacidade',
    'Incompatibilidade',
    'Situação',
  ];
  const linhas = filtradas.value.map(item => {
    const analise = analisesPorId.value.get(item.id) ?? gestao.value.analisarSolicitacao(item, todasSolicitacoes.value);
    return [
      '#' + item.id,
      item.paciente,
      item.exame,
      item.clinica,
      item.data,
      item.diasCorridos,
      filas.resultadoPrioridade(item.id)?.pontuacao ?? 'Incompleta',
      textoBadgeVaga(analise.disponibilidade),
      textoBadgeIncompatibilidade(analise),
      item.situacao,
    ];
  });
  const csv = [colunas, ...linhas].map(linha =>
    linha.map(campo => '"' + String(campo).replaceAll('"', '""') + '"').join(','),
  ).join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'fila_de_espera_sigex.csv';
  link.click();
  URL.revokeObjectURL(url);
  toast.success('Lista da Fila de Espera exportada.');
}

watch(
  () => auth.sessaoSigex,
  () => {
    dialogo.value?.close();
    fecharDetalhes();
    abaAtiva.value = 'fila';
    pagina.value = 1;
    limparFiltros();
  },
  { flush: 'sync' },
);

</script>

<style scoped>
.fila-espera {
  display: grid;
  min-width: 0;
  gap: 17px;
  color: #482225;
}

.cabecalho {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.eyebrow {
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: .12em;
}

h1 {
  margin-top: 3px;
  font-size: clamp(25px, 3vw, 28px);
  font-weight: 800;
  line-height: 1.25;
}

.subtitulo {
  margin-top: 5px;
  color: #7d736d;
  font-size: 13px;
}

.painel {
  border: 1px solid #e8d6c6;
  border-radius: 15px;
  background: #fdfbf8;
  box-shadow: 0 5px 18px #643d240a;
}

.indicador :deep(.p-6) {
  padding: 19px 18px 17px;
}

.indicador h2 {
  color: #76625d;
  font-size: 12px;
  font-weight: 700;
}

.icone-kpi {
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  font-size: 17px;
  border-radius: 10px;
  background: #f0dddc;
  color: var(--color-paper-primary);
}

.valor {
  margin: 8px 0 5px;
  color: #501d24;
  font-size: 32px;
  font-weight: 800;
  line-height: 1.2;
}

.legenda,
.rodape-tabela {
  color: #826f65;
  font-size: 11px;
}

.aviso {
  padding: 13px 15px;
  border: 1px solid #f1ce98;
  border-radius: 11px;
  background: #fff2dd;
  color: #805724;
  font-size: 12px;
}

.painel-tabela {
  min-width: 0;
}

.painel-tabela :deep(.p-6) {
  padding: 21px;
}

/* Abas */
.abas {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 16px;
  border-bottom: 1px solid #e9dccb;
}

.aba {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 10px 12px 13px;
  font-size: 12.5px;
  font-weight: 700;
  color: #7d736d;
  background: none;
  border: 0;
  cursor: pointer;
}

.aba:hover {
  color: #8f252b;
}

.aba.ativa {
  color: #8f252b;
}

.aba.ativa::after {
  content: '';
  position: absolute;
  left: 4px;
  right: 4px;
  bottom: -1px;
  height: 2px;
  border-radius: 2px;
  background: #8f252b;
}

.contador-aba {
  padding: 2px 7px;
  border-radius: 999px;
  background: #f3e8de;
  color: #62463d;
  font-size: 10.5px;
  font-weight: 800;
}

.aba.ativa .contador-aba {
  background: #f7e1e2;
  color: #8f252b;
}

.contador-aba.alerta {
  background: #ffeed6;
  color: #89511a;
}

/* Faixa rápida de vagas */
.faixa-vagas {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  padding: 10px 12px;
  border: 1px solid #eee4db;
  border-radius: 11px;
  background: #faf7f2;
}

.chip-grade {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 10px;
  border: 1px solid #e2d4c8;
  border-radius: 9px;
  background: #fffdfb;
  color: #482225;
  font-size: 11.5px;
  cursor: pointer;
  transition: all .15s ease;
}

.chip-grade:hover {
  border-color: #8f252b;
  background: #fdf5ef;
}

.chip-grade.selecionado {
  border-color: #8f252b;
  box-shadow: 0 0 0 1px #8f252b;
  background: #fff6f2;
}

.chip-grade .ponto {
  width: 8px;
  height: 8px;
  border-radius: 999px;
}

.chip-grade.ok .ponto {
  background: #2d6a4f;
}

.chip-grade.atencao .ponto {
  background: #d97706;
}

.chip-grade.esgotada .ponto {
  background: #a71f2a;
}

.chip-grade span:last-child {
  color: #796963;
  font-size: 11px;
}

.link-gerenciar {
  margin-left: auto;
  background: none;
  border: 0;
  color: var(--color-paper-primary);
  font-size: 11.5px;
  font-weight: 800;
  cursor: pointer;
}

.link-gerenciar:hover {
  text-decoration: underline;
}

.filtros {
  --altura-filtro-data: 40px;
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 10px;
  margin-bottom: 17px;
}

.busca {
  position: relative;
  flex: 2 1 210px;
}

.icone-busca {
  position: absolute;
  top: 14px;
  left: 12px;
  width: 12px;
  height: 12px;
  color: #8a7c75;
  pointer-events: none;
}

.filtro {
  flex: 0 1 132px;
  min-width: 0;
}

input,
select {
  width: 100%;
  height: 40px;
  border: 1px solid #dfd0c4;
  border-radius: 9px;
  background: #fffdfc;
  padding: 0 12px;
  color: #514843;
  font-size: 12px;
}

input {
  padding-left: 30px;
}

input::placeholder {
  color: #827770;
}

select {
  cursor: pointer;
}

.acao {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 6px 11px;
  border: 1px solid var(--color-paper-primary);
  border-radius: 9px;
  background: #fffdfc;
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}

.acao:hover:not(:disabled) {
  background: #f7e8df;
}

.acao:disabled {
  opacity: .55;
  cursor: default;
}

.exportar {
  padding: 8px 14px;
  border-color: #ebd2c4;
  background: #f5e7dd;
  font-size: 12px;
}

.limpar {
  border-color: #dfd0c4;
  min-height: 40px;
}

:where(input, select, button, .tabela):focus-visible {
  outline: 2px solid var(--color-paper-primary);
  outline-offset: 2px;
}

.tabela {
  overflow-x: auto;
  border-radius: 8px 8px 0 0;
}

table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  white-space: nowrap;
}

th {
  padding: 10px 12px;
  background: #f5e8db;
  border-bottom: 1px solid #ebd4c3;
  color: #593d37;
  font-size: 11px;
}

.ordenar {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
}

.ordenar:hover {
  color: var(--color-paper-primary);
}

td {
  height: 59px;
  padding: 10px 12px;
  border-bottom: 1px solid #eee2d7;
  color: #403533;
  font-size: 12px;
}

tbody tr:last-child td {
  border-bottom: 0;
}

tbody tr:hover {
  background: #fcf7f0;
}

.protocolo {
  font-weight: 800;
}

.situacao {
  display: inline-block;
  padding: 4px 9px;
  border-radius: 7px;
  background: #ffeed6;
  color: #89511a;
  font-size: 10px;
  font-weight: 800;
}

.badge-celula {
  display: inline-block;
  padding: 4px 9px;
  border-radius: 7px;
  font-size: 10.5px;
  font-weight: 800;
}

.badge-celula.ok {
  background: #e0eee2;
  color: #2d6a4f;
}

.badge-celula.atencao {
  background: #ffeed6;
  color: #89511a;
}

.badge-celula.bloqueante {
  background: #fce8ea;
  color: #9f222d;
}

.rodape-tabela {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 17px;
}

.primaria {
  background: var(--color-paper-primary);
  border-color: var(--color-paper-primary);
  color: white;
}

.primaria:hover:not(:disabled) {
  background: var(--color-paper-primary-hover);
}

.vazio {
  text-align: center;
  padding: 36px 16px;
  white-space: normal;
}

.vazio p {
  margin-top: 6px;
  color: #796963;
}

.dialogo {
  width: min(650px, calc(100% - 32px));
  max-height: calc(100% - 24px);
  margin: auto;
  padding: 20px;
  overflow: auto;
  border: 1px solid #e8d6c6;
  border-radius: 15px;
  background: #fdfbf8;
  color: #482225;
  box-shadow: 0 10px 36px #48222533;
}

.dialogo::backdrop {
  background: #39222380;
}

.dialogo header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.dialogo h2 {
  font-size: 18px;
  font-weight: 800;
}

.dialogo footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 16px;
}

.fechar {
  padding: 6px;
}

.confirmacao {
  font-size: 14px;
  line-height: 1.5;
}

.bloqueio-encaminhamento {
  margin-top: 14px;
  padding: 10px 12px;
  border: 1px solid #f0b9be;
  border-radius: 9px;
  background: #fce8ea;
  color: #8f252b;
  font-size: 12px;
}

.alerta-modal {
  padding: 12px;
  border: 1px solid #f1ce98;
  border-radius: 10px;
  background: #fff8eb;
  color: #7e4b18;
  font-size: 12px;
}

.campo-justificativa {
  display: grid;
  gap: 5px;
  margin-top: 10px;
  font-size: 11.5px;
  font-weight: 700;
  color: #482225;
}

.campo-justificativa textarea {
  width: 100%;
  border: 1px solid #dfd0c4;
  border-radius: 8px;
  background: #fff;
  padding: 8px 10px;
  font-size: 12px;
  color: #403533;
  font-weight: 400;
}

.primaria,
.dialogo footer :deep(button) {
  min-height: 36px;
  border-radius: 9px;
  font-size: 12px;
}

@media (max-width: 900px) {
  .busca {
    flex-basis: 100%;
  }

  .filtro {
    flex: 1 1 130px;
  }

  .link-gerenciar {
    margin-left: 0;
    width: 100%;
    text-align: left;
  }
}

@media (max-width: 480px) {
  .painel-tabela :deep(.p-6) {
    padding: 14px;
  }
}
</style>
