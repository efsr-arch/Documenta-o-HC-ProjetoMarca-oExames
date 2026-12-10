<script setup lang="ts">
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import {
  ArrowPathIcon,
  ArrowUpTrayIcon,
  CircleStackIcon,
  ClockIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  TableCellsIcon,
} from '@heroicons/vue/24/outline';
import { computed, onBeforeUnmount, reactive, ref } from 'vue';
import { dataNoIntervalo } from '../data/intervaloDatas';
import Card from '../components/Card.vue';
import { dadosIniciaisDemo } from '../data/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import { filaService } from '../services/filaService';

const filas = useFilasAutorizadas();
const auth = useAuthStore();
const arquivoCsv = ref<HTMLInputElement>();
const lendoArquivo = ref(false);
const erroImportacao = ref('');
const mensagemImportacao = ref('');
const mostrarLotes = ref(false);
const previa = computed(() => filas.previaImportacao);
const aptas = computed(() => previa.value?.grupos.filter(grupo => !grupo.motivos.length) ?? []);
const pendentes = computed(() => previa.value?.grupos.filter(grupo => grupo.motivos.length) ?? []);
let saiuDaPagina = false;

onBeforeUnmount(() => {
  saiuDaPagina = true;
  filas.cancelarImportacao();
});

async function selecionarCsv(evento: Event): Promise<void> {
  const campo = evento.target as HTMLInputElement;
  const arquivo = campo.files?.[0];
  campo.value = '';
  if (!arquivo) return;
  filas.cancelarImportacao();
  erroImportacao.value = '';
  mensagemImportacao.value = '';
  lendoArquivo.value = true;
  try {
    const conteudo = await arquivo.text();
    if (!saiuDaPagina) filas.previsualizarImportacao(conteudo, arquivo.name);
  } catch (erro) {
    if (!saiuDaPagina) erroImportacao.value = erro instanceof Error ? erro.message : 'Não foi possível ler o arquivo.';
  } finally {
    lendoArquivo.value = false;
  }
}

async function confirmarLote(): Promise<void> {
  try {
    const pendente = previa.value;
    if (auth.sessaoSigex?.modo === 'institucional' && pendente) {
      const payload = {
        arquivo: pendente.arquivo,
        hash_conteudo: pendente.hash,
        total_linhas: pendente.totalLinhas,
        grupos: pendente.grupos.map((g: any) => ({
          codigo: g.codigo,
          motivos: g.motivos,
          linhas: g.linhas.map((l: any) => ({
            linha: l.linha,
            prontuario: l.prontuario ?? null,
            paciente: l.paciente,
            data_original: l.dataOriginal ?? '',
            data_iso: l.dataIso ?? null,
            unidade: l.unidade ?? l.clinica ?? null,
            exame: { linha: l.exame.linha, codigo: l.exame.codigo, nome: l.exame.nome, contexto_preparo: l.exame.contextoPreparo ?? null },
            solicitante_codigo: l.solicitanteCodigo ?? null,
            solicitante_nome: l.solicitanteNome ?? null,
            motivos: l.motivos,
          }))
        })),
      };
      const r = await filaService.confirmarImportacao(payload);
      filas.cancelarImportacao();
      mensagemImportacao.value = (r.criadas ?? 0) + ((r.criadas ?? 0) === 1 ? ' solicitação inserida na Fila de Marcação.' : ' solicitações inseridas na Fila de Marcação.');
      if ((r.pendencias_criadas ?? 0) > 0) mensagemImportacao.value +=   pendência(s) registrada(s).;
      mostrarLotes.value = true;
      return;
    }
    const inseridas = filas.confirmarImportacao();
    mensagemImportacao.value = inseridas + (inseridas === 1 ? ' solicitação inserida na Fila de Marcação.' : ' solicitações inseridas na Fila de Marcação.');
    mostrarLotes.value = true;
  } catch (erro) {
    erroImportacao.value = erro instanceof Error ? erro.message : 'Não foi possível confirmar a importação.';
  }
}

const filtros = reactive({ dataInicial: '', dataFinal: '' });
const ultimaSincronizacao = '2026-10-27T16:42:00-03:00';
const mostrarResumo = computed(() => auth.pode('solicitacao.importar', dadosIniciaisDemo)
  && dataNoIntervalo(ultimaSincronizacao, filtros));
const indicadores = [
  { titulo: 'Registros recebidos', valor: 95, legenda: 'Total da última entrada', icone: DocumentTextIcon },
  { titulo: 'Inconsistências', valor: 5, legenda: 'Aguardam conferência', icone: ExclamationTriangleIcon },
  { titulo: 'Duplicatas evitadas', valor: 3, legenda: 'Sinalizadas para revisão', icone: CircleStackIcon },
];
</script>

<template>
  <section class="space-y-5 text-paper-text">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <p class="text-[11px] font-extrabold tracking-[.12em] text-paper-primary">SIGEX-HC / GESTÃO DE EXAMES</p>
        <h1 class="mt-1 text-[28px] leading-tight font-extrabold">Entradas de Solicitações</h1>
        <p class="mt-1.5 text-sm text-paper-text/70">
          Receba solicitações da planilha conectada ou por envio manual de arquivo.
        </p>
      </div>
      <button type="button" class="acao acao-secundaria" :disabled="!filas.lotesImportados.length"
        :aria-expanded="mostrarLotes" @click="mostrarLotes = !mostrarLotes">
        <ClockIcon class="size-4" aria-hidden="true" />
        Ver histórico de entradas
      </button>
    </header>

    <Card class="painel fontes">
      <h2 class="mb-4 border-b border-[#e8d6c6] pb-3 text-sm font-bold text-paper-primary">
        Origem das solicitações
      </h2>
      <div class="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
        <section class="rounded-xl border border-[#e8d6c6] bg-[#faf7f2] p-5">
          <div class="flex flex-wrap items-center gap-3">
            <span class="grid size-12 shrink-0 place-items-center rounded-xl bg-[#328457] text-white">
              <TableCellsIcon class="size-6" aria-hidden="true" />
            </span>
            <div class="grow">
              <h3 class="text-base font-bold">Google Sheets</h3>
              <p class="mt-0.5 text-xs text-paper-text/70">Planilha de captação de solicitações</p>
            </div>
            <span class="rounded-md bg-[#e0eee3] px-2 py-1 text-xs font-semibold text-[#285f43]">
              Conexão simulada
            </span>
          </div>
          <div class="mt-5 flex flex-wrap items-center justify-between gap-3 border-y border-[#e8d6c6] py-4">
            <div>
              <p class="text-[11px] font-bold tracking-wide text-paper-text/70 uppercase">Última sincronização</p>
              <p class="mt-1 text-sm font-semibold">
                <time :datetime="ultimaSincronizacao">27/10/2026 às 16:42</time> (exemplo)
              </p>
            </div>
            <button type="button" class="acao" disabled>
              <ArrowPathIcon class="size-4" aria-hidden="true" />
              Sincronizar agora
            </button>
          </div>
          <p class="mt-3 text-xs text-paper-text/70">
            A integração com o Google Sheets está prevista para uma próxima etapa.
          </p>
        </section>

        <section class="flex min-h-56 flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#d9bbae] bg-[#faf7f2] p-5 text-center">
          <ArrowUpTrayIcon class="mb-4 size-8 text-paper-primary" aria-hidden="true" />
          <h3 class="font-bold">Importar arquivo manualmente</h3>
          <p class="mt-1.5 text-sm text-paper-text/70">Selecione um CSV sintético no formato do AGHU para conferir antes de importar.</p>
          <input ref="arquivoCsv" type="file" accept=".csv,text/csv" hidden @change="selecionarCsv" />
          <button type="button" class="acao mt-4" :disabled="lendoArquivo" @click="arquivoCsv?.click()">
            {{ lendoArquivo ? 'Lendo arquivo…' : 'Selecionar arquivo' }}
          </button>
        </section>
      </div>
    </Card>

    <p v-if="erroImportacao" role="alert" class="text-sm font-semibold text-paper-primary">{{ erroImportacao }}</p>
    <p v-if="mensagemImportacao" role="status" class="text-sm font-semibold">{{ mensagemImportacao }}</p>

    <Card v-if="previa" class="painel">
      <section class="space-y-4" aria-labelledby="previa-csv">
        <div>
          <h2 id="previa-csv" class="font-bold">Pré-visualização do CSV</h2>
          <p class="break-all text-sm text-paper-text/70">{{ previa.arquivo }}</p>
        </div>
        <dl class="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3 xl:grid-cols-5">
          <div><dt>Linhas</dt><dd class="font-bold">{{ previa.totalLinhas }}</dd></div>
          <div><dt>Solicitações distintas</dt><dd class="font-bold">{{ previa.totalSolicitacoes }}</dd></div>
          <div><dt>Itens de exame</dt><dd class="font-bold">{{ previa.totalItens }}</dd></div>
          <div><dt>Solicitações aptas</dt><dd class="font-bold">{{ aptas.length }}</dd></div>
          <div><dt>Solicitações pendentes de conferência</dt><dd class="font-bold">{{ pendentes.filter(grupo => grupo.codigo).length }}</dd></div>
        </dl>
        <p v-if="previa.reimportado" role="alert" class="text-sm font-semibold text-paper-primary">
          Este arquivo já foi confirmado nesta sessão.
        </p>
        <p v-if="pendentes.some(grupo => !grupo.codigo)" class="text-sm">
          {{ pendentes.filter(grupo => !grupo.codigo).length }} linha(s) sem protocolo também aguardam conferência.
        </p>
        <div class="max-h-72 space-y-2 overflow-auto text-sm">
          <details v-for="grupo in previa.grupos" :key="grupo.linhas[0].linha" class="rounded-lg border border-[#e8d6c6] p-2.5">
            <summary class="cursor-pointer font-semibold">
              {{ grupo.codigo ? 'Protocolo #' + grupo.codigo : 'Linha ' + grupo.linhas[0].linha }}
              · {{ grupo.motivos.length ? 'Pendente de conferência' : 'Apta' }}
            </summary>
            <ul class="mt-2 space-y-1">
              <li v-for="linha in grupo.linhas" :key="linha.linha">
                Linha {{ linha.linha }} · {{ linha.exame.codigo || 'Código não informado' }} · {{ linha.exame.nome || 'Descrição não informada' }}
                <span v-if="!linha.prontuario"> · Prontuário não informado</span>
              </li>
              <li v-for="motivo in grupo.motivos" :key="motivo" class="text-paper-primary">{{ motivo }}</li>
            </ul>
          </details>
        </div>
        <div class="flex flex-wrap gap-2">
          <button type="button" class="acao acao-secundaria" @click="filas.cancelarImportacao()">Cancelar importação</button>
          <button type="button" class="acao" :disabled="previa.reimportado" @click="confirmarLote">
            {{ aptas.length ? 'Confirmar importação' : 'Registrar para conferência' }}
          </button>
        </div>
      </section>
    </Card>

    <Card v-if="mostrarLotes" class="painel">
      <section class="space-y-3 text-sm" aria-labelledby="conferencia-csv">
        <h2 id="conferencia-csv" class="font-bold">Lotes confirmados e pendências</h2>
        <p class="text-paper-text/70">Os lotes ficam disponíveis até recarregar a aplicação.</p>
        <details v-for="lote in filas.lotesImportados" :key="lote.id" class="rounded-lg border border-[#e8d6c6] p-3">
          <summary class="cursor-pointer font-semibold">
            Lote {{ lote.id }} · {{ lote.arquivo }} · {{ lote.grupos.filter(grupo => grupo.motivos.length).length }} pendência(s)
          </summary>
          <div v-for="grupo in lote.grupos.filter(grupo => grupo.motivos.length)" :key="grupo.linhas[0].linha" class="mt-3">
            <h3 class="font-semibold">{{ grupo.codigo ? 'Protocolo #' + grupo.codigo : 'Código da solicitação não informado' }}</h3>
            <ul class="mt-1 space-y-1">
              <li v-for="motivo in grupo.motivos" :key="motivo" class="text-paper-primary">{{ motivo }}</li>
              <li v-for="linha in grupo.linhas" :key="linha.linha" class="break-words">
                Linha {{ linha.linha }} · {{ linha.paciente || 'Nome não informado' }} · Prontuário {{ linha.prontuario || 'não informado' }}
                · {{ linha.dataOriginal || 'Data não informada' }} · {{ linha.exame.codigo || 'Código do exame não informado' }}
                · {{ linha.exame.nome || 'Descrição não informada' }}
              </li>
            </ul>
          </div>
        </details>
      </section>
    </Card>

    <section class="space-y-2.5" aria-labelledby="resumo-entradas">
      <h2 id="resumo-entradas" class="text-sm font-bold">Resumo da última entrada <span class="font-normal text-paper-text/70">· Dados fictícios</span></h2>
      <div class="flex flex-wrap items-end gap-3">
        <FiltroIntervaloDatas v-model:data-inicial="filtros.dataInicial" v-model:data-final="filtros.dataFinal" />
        <button v-if="filtros.dataInicial || filtros.dataFinal" type="button"
          class="rounded-lg border border-[#EBD2C4] px-3 py-2 text-xs font-semibold text-paper-primary"
          @click="filtros.dataInicial = ''; filtros.dataFinal = ''">Limpar filtros</button>
      </div>
      <p v-if="!mostrarResumo" role="status" class="text-sm text-paper-text/70">Nenhuma entrada demonstrativa no período.</p>
      <div v-else class="grid gap-3.5 sm:grid-cols-3">
        <Card v-for="indicador in indicadores" :key="indicador.titulo" class="painel indicador">
          <div class="flex items-center justify-between gap-2">
            <h3 class="text-xs font-bold text-paper-text/75">{{ indicador.titulo }}</h3>
            <span class="grid size-8 shrink-0 place-items-center rounded-lg bg-[#f5e7dd] text-paper-primary">
              <component :is="indicador.icone" class="size-4" aria-hidden="true" />
            </span>
          </div>
          <p class="text-[26px] leading-tight font-extrabold">{{ indicador.valor }}</p>
          <p class="mt-1 text-xs text-paper-text/70">{{ indicador.legenda }}</p>
        </Card>
      </div>
    </section>

    <p class="rounded-xl border border-[#f1ce98] bg-[#fff2dd] px-4 py-3 text-xs leading-relaxed text-[#805724]">
      A importação manual usa o CSV do AGHU. Solicitações aptas entram na Fila de Marcação.
      Lotes, pendências e solicitações importadas ficam em memória nesta sessão.
    </p>
  </section>
</template>

<style scoped>
.painel { border: 1px solid var(--sigex-border); border-radius: 16px; background: var(--sigex-surface); box-shadow: none; }

.fontes :deep(.p-6) {
  padding: clamp(14px, 2vw, 21px);
}

.indicador :deep(.p-6) {
  padding: 16px 18px;
}

.acao {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 36px;
  padding: 7px 13px;
  border: 1px solid var(--color-paper-primary);
  border-radius: 9px;
  background: var(--color-paper-primary);
  color: white;
  font-size: 12px;
  font-weight: 700;
}

.acao-secundaria {
  border-color: #ebd2c4;
  background: #f5e7dd;
  color: var(--color-paper-primary);
}
</style>
