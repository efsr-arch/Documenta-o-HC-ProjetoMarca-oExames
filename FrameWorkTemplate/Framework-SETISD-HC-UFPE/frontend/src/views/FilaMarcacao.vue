<template>
  <section class="fila space-y-6">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="eyebrow">SIGEX-HC / GESTÃO DE EXAMES</p>
        <h1>{{ route.params.id ? 'Detalhes da Solicitação' : 'Fila de Marcação' }}</h1>
        <p class="subtitulo">{{ route.params.id ? 'Dados da solicitação e acompanhamento.' : 'Confira as solicitações e acompanhe a preparação para o agendamento.' }}</p>
      </div>
      <RouterLink v-if="route.params.id" :to="{ path: '/fila-marcacao', query: route.query }" class="acao">← Voltar à fila</RouterLink>
      <span v-else class="demo">{{ filas.lotesImportados.length ? "Demonstração e importação local" : "Dados demonstrativos" }}</span>
    </header>

    <template v-if="!route.params.id">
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
          <label><span>Exame</span><select v-model="filtros.exame"><option value="">Todos os exames</option><option v-for="exame in exames" :key="exame">{{ exame }}</option></select></label>
          <label><span>Clínica</span><select v-model="filtros.clinica"><option value="">Todas as clínicas</option><option v-for="clinica in clinicas" :key="clinica">{{ clinica }}</option></select></label>
          <label><span>Situação</span><select v-model="filtros.situacao"><option value="">Todas as situações</option><option>Pendente</option><option>Em análise</option></select></label>
          <FiltroIntervaloDatas v-model:data-inicial="filtros.dataInicial" v-model:data-final="filtros.dataFinal" />
          <button type="button" class="acao limpar" @click="limparFiltros">Limpar filtros</button>
        </form>

        <div class="tabela">
          <table>
            <caption class="sr-only">Solicitações para marcação de exames</caption>
            <thead><tr><th scope="col">Protocolo</th><th scope="col">Paciente</th><th scope="col">Exame / clínica</th><th scope="col">Solicitação</th><th scope="col">Situação</th><th scope="col">Responsável</th><th scope="col">Ações</th></tr></thead>
            <tbody>
              <tr v-for="item in itensPagina" :key="item.id">
                <td class="protocolo">#{{ item.codigoExterno ?? item.id }}</td><td>{{ item.paciente }}</td>
                <td>
                  {{ item.exame }}<span v-if="item.exames && item.exames.length > 1"> +{{ item.exames.length - 1 }}</span>
                  <span class="clinica">{{ item.clinica || item.unidadeSolicitante || 'Não informado' }}</span>
                </td>
                <td>{{ formatarData(item.data) }}</td>
                <td>
                  <span class="situacao" :class="{ analise: item.situacao === 'Em análise' }">{{ item.situacao }}</span>
                  <span
                    v-if="resumoIncompatibilidadeItem(item)"
                    class="badge-incomp"
                    :class="resumoIncompatibilidadeItem(item)!.tipo"
                  >
                    {{ resumoIncompatibilidadeItem(item)!.texto }}
                  </span>
                </td>
                <td>{{ item.responsavel }}</td>
                <td><RouterLink :to="{ name: 'Detalhes da Solicitação', params: { id: item.id }, query: route.query }" class="acao" :aria-label="'Ver detalhes do protocolo ' + (item.codigoExterno ?? item.id)">Ver detalhes</RouterLink></td>
              </tr>
              <tr v-if="!filtradas.length"><td colspan="7" class="vazio"><strong>Nenhuma solicitação encontrada</strong><p>Ajuste a busca ou limpe os filtros para visualizar a fila.</p></td></tr>
            </tbody>
          </table>
        </div>
        <div class="rodape-tabela">
          <p role="status">Mostrando {{ inicio }}–{{ fim }} de {{ filtradas.length }} solicitações</p>
          <PaginacaoTabela v-model:pagina="pagina" :total="totalPaginas" rotulo="Paginação da fila de marcação" />
        </div>
      </Card>
    </template>

    <template v-else-if="selecionada">
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card class="painel">
          <div class="flex items-center justify-between gap-3"><h2>Dados da solicitação</h2><span class="situacao" :class="{ analise: selecionada.situacao === 'Em análise' }">{{ selecionada.situacao }}</span></div>
          <dl class="dados">
            <div><dt>Protocolo</dt><dd>#{{ selecionada.codigoExterno ?? selecionada.id }}</dd></div>
            <div><dt>Paciente</dt><dd>{{ selecionada.paciente }}</dd></div>
            <div v-if="selecionada.origem"><dt>Prontuário</dt><dd>{{ selecionada.prontuario || 'Não informado' }}</dd></div>
            <div><dt>Origem</dt><dd>{{ selecionada.origem === 'AGHU' ? 'AGHU · Importação CSV' : 'Demonstrativa' }}</dd></div>
            <div><dt>Data da solicitação</dt><dd>{{ formatarData(selecionada.data) }}<template v-if="selecionada.dataOriginal"> {{ selecionada.dataOriginal.slice(11) }}</template></dd></div>
            <template v-if="selecionada.origem">
              <div><dt>Unidade solicitante</dt><dd>{{ selecionada.unidadeSolicitante || 'Não informada' }}</dd></div>
              <div><dt>Profissional solicitante</dt><dd>{{ selecionada.solicitante?.nome || 'Não informado' }}</dd></div>
              <div><dt>Código do profissional</dt><dd>{{ selecionada.solicitante?.codigo || 'Não informado' }}</dd></div>
            </template>
            <div v-else><dt>Clínica solicitante</dt><dd>{{ selecionada.clinica }}</dd></div>
            <div>
              <dt>Exames associados</dt>
              <dd v-if="selecionada.exames">
                <ul class="mt-1 space-y-1">
                  <li v-for="exame in selecionada.exames" :key="exame.id">{{ exame.codigo }} · {{ exame.nome || 'Descrição não informada' }}</li>
                </ul>
              </dd>
              <dd v-else>{{ selecionada.exame }}</dd>
            </div>
          </dl>
        </Card>
        <Card class="painel">
          <h2>Acompanhamento do exame</h2>
          <dl class="dados">
            <div><dt>Situação</dt><dd>{{ selecionada.situacao }}</dd></div>
            <div><dt>{{ selecionada.origem ? "Marcadora responsável" : "Responsável" }}</dt><dd>{{ selecionada.responsavel }}</dd></div>
            <div><dt>Agendamento no AGHUx</dt><dd>Não informado</dd></div>
            <div><dt>Comunicação ao paciente</dt><dd>{{ selecionada.origem ? "Não informado" : "Pendente" }}</dd></div>
          </dl>
          <section class="mt-4 space-y-2" aria-labelledby="titulo-preparo">
            <h3 id="titulo-preparo" class="text-sm font-bold">Preparo do exame</h3>
            <PreparoExame v-for="exame in examesParaPreparo(selecionada)" :key="selecionada.id + ':' + exame.id"
              :nome="exame.nome" :codigo="exame.codigo" :preparo="exame.preparo" />
          </section>

          <section v-if="analiseSelecionada" class="mt-4 space-y-2 border-t border-[#eee4db] pt-4" aria-labelledby="titulo-vaga-incomp">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3 id="titulo-vaga-incomp" class="text-sm font-bold">Capacidade e incompatibilidades</h3>
              <span class="badge-incomp" :class="analiseSelecionada.disponibilidade.temVaga ? 'ok' : 'bloqueante'">
                {{
                  analiseSelecionada.disponibilidade.temVaga
                    ? analiseSelecionada.disponibilidade.vagasDisponiveis + ' vaga(s) livre(s) na grade'
                    : 'Sem vaga na grade (' + analiseSelecionada.disponibilidade.statusVaga + ')'
                }}
              </span>
            </div>

            <div v-if="analiseSelecionada.incompatibilidades.length" class="space-y-2">
              <div
                v-for="occ in analiseSelecionada.incompatibilidades"
                :key="occ.regraId"
                class="rounded-lg border p-2.5 text-xs"
                :class="occ.resolvida ? 'border-[#cde3d1] bg-[#f4faf5] text-[#2d6a4f]' : occ.severidade === 'bloqueante' ? 'border-[#f0b9be] bg-[#fff6f7] text-[#8f252b]' : 'border-[#f1ce98] bg-[#fff8eb] text-[#805724]'"
              >
                <p class="font-bold">{{ occ.titulo }} ({{ occ.resolvida ? 'Liberada' : occ.severidade }})</p>
                <p class="mt-0.5">{{ occ.motivo }}</p>
              </div>
            </div>
            <p v-else class="text-xs text-[#2d6a4f] bg-[#f4faf5] border border-[#cde3d1] rounded-lg px-3 py-2">
              Nenhuma incompatibilidade detectada para esta solicitação.
            </p>

            <div class="pt-1 flex flex-wrap gap-2">
              <button type="button" class="acao" @click="abrirModalDevolucao">
                Devolver à Fila de Espera
              </button>
              <RouterLink to="/fila-espera" class="acao">
                Gerenciar vagas e regras
              </RouterLink>
            </div>
          </section>

          <div v-if="selecionada.informacoesPendentes?.length" class="aviso">
            <p class="font-semibold">Informações pendentes</p>
            <ul class="mt-1 list-disc pl-4">
              <li v-for="pendencia in selecionada.informacoesPendentes" :key="pendencia">{{ pendencia }}</li>
            </ul>
          </div>
          <p v-else-if="!selecionada.origem" class="aviso">Consulta para validação visual. Os dados desta solicitação são fictícios.</p>
        </Card>
      </div>
    </template>
    <Card v-else class="painel"><h2>Solicitação não encontrada</h2><p class="subtitulo">O protocolo informado não está na fila. Volte à fila para selecionar uma solicitação.</p></Card>

    <Modal :show="modalDevolucaoAberto" @close="modalDevolucaoAberto = false">
      <template #header>Devolver à Fila de Espera</template>
      <div v-if="selecionada" class="space-y-3 text-sm">
        <p>
          A solicitação de <strong>{{ selecionada.paciente }}</strong> ({{ selecionada.exame }}) será movida para a
          <strong>Fila de Espera</strong>. Caso uma vaga tenha sido reservada nesta sessão, ela será liberada na grade.
        </p>
        <div>
          <label class="block text-xs font-bold text-[#62463d] mb-1" for="motivo-devolucao">Motivo da devolução</label>
          <select id="motivo-devolucao" v-model="motivoDevolucao" class="campo-modal">
            <option value="Sem vaga disponível no AGHUx">Sem vaga disponível no AGHUx</option>
            <option value="Incompatibilidade clínica ou de preparo identificada">Incompatibilidade clínica ou de preparo identificada</option>
            <option value="Grade bloqueada / manutenção de equipamento">Grade bloqueada / manutenção de equipamento</option>
            <option value="Aguardando contato / ajuste com paciente">Aguardando contato / ajuste com paciente</option>
          </select>
        </div>
      </div>
      <template #footer>
        <button type="button" class="acao" @click="modalDevolucaoAberto = false">Cancelar</button>
        <button type="button" class="acao primaria" @click="confirmarDevolucao">Confirmar devolução</button>
      </template>
    </Modal>

    <footer> SIGEx-HC · Importações disponíveis nesta sessão <span>Critérios clínicos sujeitos à validação do HC-UFPE</span></footer>
  </section>
</template>

<script setup lang="ts">
import { limitarPagina } from '../data/paginacao';
import PaginacaoTabela from '../components/PaginacaoTabela.vue';
import FiltroIntervaloDatas from '../components/FiltroIntervaloDatas.vue';
import { computed, reactive, ref, watch } from 'vue';
import { useRoute, useRouter, RouterLink } from 'vue-router';
import { ClipboardDocumentListIcon, ClockIcon, MagnifyingGlassIcon } from '@heroicons/vue/24/outline';
import { useToast } from 'vue-toastification';
import Card from '../components/Card.vue';
import Modal from '../components/Modal.vue';
import PreparoExame from '../components/PreparoExame.vue';
import { examesParaPreparo } from '../services/preparoExames';
import { nomesExames, type SolicitacaoFila } from '../types/solicitacao';
import { filtrarSolicitacoes } from '../data/filaMarcacao';
import { useFilasStore } from '../stores/filas';
import { useGestaoVagasStore } from '../stores/gestaoVagas';

const filas = useFilasStore();
const gestao = useGestaoVagasStore();
const toast = useToast();
const route = useRoute();
const router = useRouter();
const filtros = reactive({
  dataInicial: String(route.query.dataInicial || ''),
  dataFinal: String(route.query.dataFinal || ''),
  busca: String(route.query.busca || ''), exame: String(route.query.exame || ''), clinica: String(route.query.clinica || ''), situacao: String(route.query.situacao || '') });
const pagina = ref(Math.max(1, Number(route.query.pagina) || 1));
const tamanhoPagina = 6;
const exames = computed(() => [...new Set(filas.marcacao.flatMap(nomesExames))].sort());
const clinicas = computed(() => [...new Set(filas.marcacao.map(item => item.clinica).filter(Boolean))].sort());
const filtradas = computed(() => filtrarSolicitacoes(filas.marcacao, filtros));
const totalPaginas = computed(() => Math.max(1, Math.ceil(filtradas.value.length / tamanhoPagina)));
watch(totalPaginas, total => { pagina.value = limitarPagina(pagina.value, total); }, { immediate: true });
const itensPagina = computed(() => filtradas.value.slice((pagina.value - 1) * tamanhoPagina, pagina.value * tamanhoPagina));
const inicio = computed(() => filtradas.value.length ? (pagina.value - 1) * tamanhoPagina + 1 : 0);
const fim = computed(() => Math.min(pagina.value * tamanhoPagina, filtradas.value.length));
const selecionada = computed(() => filas.marcacao.find(item => item.id === route.params.id));
const todasSolicitacoes = computed(() => [...filas.espera, ...filas.marcacao]);
const analiseSelecionada = computed(() =>
  selecionada.value ? gestao.analisarSolicitacao(selecionada.value, todasSolicitacoes.value) : null,
);

const modalDevolucaoAberto = ref(false);
const motivoDevolucao = ref('Sem vaga disponível no AGHUx');

function resumoIncompatibilidadeItem(item: SolicitacaoFila): { tipo: string; texto: string } | null {
  const analise = gestao.analisarSolicitacao(item, todasSolicitacoes.value);
  if (analise.bloqueantesPendentes > 0) return { tipo: 'bloqueante', texto: `${analise.bloqueantesPendentes} bloqueante` };
  if (analise.alertasPendentes > 0) return { tipo: 'alerta', texto: `${analise.alertasPendentes} alerta` };
  return null;
}

function abrirModalDevolucao(): void {
  motivoDevolucao.value = 'Sem vaga disponível no AGHUx';
  modalDevolucaoAberto.value = true;
}

function confirmarDevolucao(): void {
  if (!selecionada.value) return;
  const res = filas.devolverParaEspera(selecionada.value.id, motivoDevolucao.value);
  if (!res.ok) {
    toast.error(res.erro ?? 'Não foi possível devolver a solicitação.');
    return;
  }
  modalDevolucaoAberto.value = false;
  toast.success(
    res.vagaLiberada
      ? 'Solicitação devolvida à Fila de Espera e 1 vaga liberada na grade.'
      : 'Solicitação devolvida à Fila de Espera.',
  );
  void router.push('/fila-marcacao');
}

const indicadores = computed(() => [
  { titulo: 'Solicitações na fila', valor: filtradas.value.length, legenda: 'Conforme os filtros selecionados', icone: ClipboardDocumentListIcon },
  { titulo: 'Pendentes', valor: filtradas.value.filter(item => item.situacao === 'Pendente').length, legenda: 'Aguardando conferência', icone: ClockIcon },
  { titulo: 'Em análise', valor: filtradas.value.filter(item => item.situacao === 'Em análise').length, legenda: 'Em acompanhamento pela equipe', icone: MagnifyingGlassIcon },
]);

function formatarData(data: string): string {
  return data.split('-').reverse().join('/');
}
function limparFiltros(): void {
  Object.assign(filtros, { dataInicial: '', dataFinal: '', busca: '', exame: '', clinica: '', situacao: '' });
}
watch(filtros, () => { pagina.value = 1; });
watch([filtros, pagina], () => {
  if (!route.params.id) {
    void router.replace({ query: { ...filtros, pagina: String(pagina.value) } });
  }
}, { deep: true });
</script>

<style scoped>
.fila { color: #482225; }
.eyebrow { color: #8f252b; font-size: 11px; font-weight: 800; letter-spacing: .12em; }
h1 { font-size: clamp(25px, 3vw, 30px); font-weight: 800; margin-top: 4px; line-height: 1.25; }
h2 { font-size: 16px; font-weight: 800; }
.subtitulo { margin-top: 7px; font-size: 13px; color: #7d736d; }
.painel { border: 1px solid #e6dace; border-radius: 16px; background: #fffdfa; box-shadow: 0 5px 18px #643d2410; }
.rotulo { font-size: 13px; font-weight: 700; color: #776b65; }
.icone { width: 34px; height: 34px; padding: 8px; border-radius: 9px; color: #8f252b; background: #f2dfe0; }
.numero { font-size: 32px; font-weight: 800; margin: 8px 0 3px; }
.legenda { font-size: 12px; color: #8a817c; }
.demo { color: #8f252b; background: #f5e7dd; border: 1px solid #e8d3c4; border-radius: 20px; padding: 7px 13px; font-size: 11px; font-weight: 700; }
.filtros { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; margin-bottom: 20px; }
.filtros label { flex: 1 1 140px; }
.filtros .busca { flex: 2 1 240px; }
.filtros label span { display: block; font-size: 11px; color: #776b65; margin-bottom: 6px; font-weight: 700; }
input, select { width: 100%; height: 42px; border: 1px solid #ded5ce; border-radius: 9px; background: white; padding: 0 12px; color: #514843; font: inherit; font-size: 12px; }
:where(input, select, button, a):focus-visible { outline: 3px solid #b6686d; outline-offset: 3px; }
.acao { display: inline-flex; align-items: center; justify-content: center; border: 1px solid #9b555a; border-radius: 9px; padding: 8px 11px; color: #8f252b; background: #fffdfa; font-size: 11px; font-weight: 800; text-decoration: none; white-space: nowrap; cursor: pointer; }
.acao:hover { background: #f7e8df; }
.acao:disabled { opacity: .4; cursor: default; }
.limpar { height: 42px; border-color: #e6dace; }
.tabela { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; text-align: left; white-space: nowrap; }
th { background: #f5e8dc; padding: 13px 12px; font-size: 11px; color: #62463d; }
th:first-child { border-radius: 8px 0 0 0; }
th:last-child { border-radius: 0 8px 0 0; }
td { padding: 18px 12px; border-bottom: 1px solid #eee4db; font-size: 12px; color: #443b37; }
tbody tr:hover { background: #fcf7f0; }
.protocolo { font-weight: 800; }
.clinica { display: block; font-size: 11px; color: #8a817c; margin-top: 4px; }
.situacao { display: inline-block; padding: 5px 8px; border-radius: 7px; background: #fff0d9; color: #956022; font-size: 11px; font-weight: 700; }
.situacao.analise { background: #e5edf7; color: #3d6585; }
.rodape-tabela { display: flex; justify-content: space-between; align-items: center; gap: 16px; padding-top: 22px; font-size: 11px; color: #8a817c; flex-wrap: wrap; }
.vazio { text-align: center; padding: 50px 16px; white-space: normal; }
.vazio p { margin-top: 8px; color: #8a817c; }
.dados { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 22px; }
.dados div { background: #faf7f2; padding: 14px; border: 1px solid #eee4db; border-radius: 9px; }
dt { font-size: 11px; color: #8a817c; }
dd { margin-top: 6px; font-size: 13px; font-weight: 700; overflow-wrap: anywhere; }
.aviso { margin-top: 20px; padding: 12px; background: #fff3dd; color: #806139; font-size: 12px; border-radius: 8px; }
footer { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: 11px; color: #938780; }
.acao.primaria { background: #8f252b; border-color: #8f252b; color: #fff; }
.acao.primaria:hover { background: #741e23; }
.badge-incomp { display: inline-block; margin-left: 6px; padding: 3px 7px; border-radius: 6px; font-size: 10px; font-weight: 800; }
.badge-incomp.bloqueante { background: #fce8ea; color: #9f222d; }
.badge-incomp.alerta { background: #ffeed6; color: #89511a; }
.badge-incomp.ok { background: #e0eee2; color: #2d6a4f; }
.campo-modal { width: 100%; height: 40px; border: 1px solid #ded5ce; border-radius: 8px; background: #fff; padding: 0 12px; font-size: 12.5px; color: #514843; }
@media (max-width: 480px) { .dados { grid-template-columns: 1fr; } }
</style>
