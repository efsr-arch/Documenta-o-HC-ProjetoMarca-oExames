<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import PaginacaoTabela from '../components/PaginacaoTabela.vue';
import { identidadesDemo, setoresDemo } from '../data/acessoSigexDemo';
import type { DecisaoAcesso, PedidoDeAcesso, SituacaoAcesso } from '../domain/solicitacaoAcesso';
import { useSolicitacoesAcesso } from '../stores/solicitacoesAcesso';
import { useAuthStore } from '../stores/auth';
import { acessoService, type PedidoAcesso } from '../services/acessoService';

const registro = useSolicitacoesAcesso();
const auth = useAuthStore();
const busca = ref('');
const situacao = ref<SituacaoAcesso | ''>('');
const pagina = ref(1);
const motivo = ref('');
const mensagem = ref('');
const falha = ref('');
const revisando = ref<Pick<PedidoDeAcesso, 'id' | 'revisao'> | null>(null);
const pedidosApi = ref<PedidoAcesso[]>([]);
const rotulos: Record<SituacaoAcesso, string> = { pendente: 'Pendente', aprovado: 'Aprovada', recusado: 'Recusada' };
const formatarData = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife' });

const usarApi = computed(() => auth.sessaoSigex?.modo === 'institucional');

async function carregar() {
  if (!usarApi.value) return;
  try { pedidosApi.value = await acessoService.listarPedidos({ situacao: situacao.value || undefined, busca: busca.value || undefined }); }
  catch { falha.value = 'Não foi possível carregar as solicitações.'; }
}
onMounted(carregar);
watch([busca, situacao], async () => { pagina.value = 1; revisando.value = null; await carregar(); });

const lista = computed(() => {
  if (usarApi.value) {
    const inicio = (pagina.value - 1) * 10;
    const paginaItens = pedidosApi.value.slice(inicio, inicio + 10).map(p => ({
      id: p.id, nome: p.nome, email: p.email, identificacaoFuncional: p.identificacao_funcional,
      setorId: p.setor_id, situacao: p.situacao, revisao: p.revisao, solicitadoEm: p.solicitado_em,
      decididoEm: p.decidido_em ?? undefined, decididoPor: p.decidido_por ?? undefined, motivo: p.motivo ?? undefined,
    } as PedidoDeAcesso));
    return { pedidos: paginaItens, totalPendentes: pedidosApi.value.filter(p=>p.situacao==='pendente').length, totalPaginas: Math.max(1, Math.ceil(pedidosApi.value.length/10)), pagina: pagina.value };
  }
  return registro.listarPedidos({ busca: busca.value, situacao: situacao.value || undefined }, pagina.value);
});
const textoPendentes = computed(() => lista.value.totalPendentes === 1 ? '1 solicitação pendente' : ${lista.value.totalPendentes} solicitações pendentes);

function mudarPagina(destino: number): void { pagina.value = destino; revisando.value = null; }
async function revisar(pedido: PedidoDeAcesso): Promise<void> { revisando.value = { id: pedido.id, revisao: pedido.revisao }; motivo.value=''; falha.value=''; mensagem.value=''; await nextTick(); document.getElementById('conferir-' + pedido.id)?.focus(); }
async function cancelar(): Promise<void> { const id = revisando.value?.id; revisando.value = null; falha.value=''; await nextTick(); document.getElementById('revisar-' + id)?.focus(); }

async function decidir(decisao: DecisaoAcesso): Promise<void> {
  if (!revisando.value) return;
  falha.value = '';
  try {
    if (usarApi.value) {
      await acessoService.decidir(revisando.value.id, { decisao, motivo: motivo.value || null, revisao: revisando.value.revisao });
      await carregar();
    } else {
      registro.decidirPedido({ pedidoId: revisando.value.id, revisao: revisando.value.revisao, decisao, motivo: motivo.value });
    }
    revisando.value = null;
    mensagem.value = decisao === 'aprovado' ? 'Solicitação aprovada.' : 'Solicitação recusada.';
    void nextTick(() => document.getElementById('resultado-decisao')?.focus());
  } catch (erro) {
    falha.value = erro instanceof Error ? erro.message : 'Não foi possível registrar a decisão.';
  }
}

const nomeSetor = (id: string) => setoresDemo.find(setor => setor.id === id)?.nome ?? id;
const nomeResponsavel = (id: string) => identidadesDemo.find(item => item.id === id)?.nome ?? id;
</script>

<template>
  <section class="min-w-0 space-y-5" aria-labelledby="titulo-pedidos">
    <header class="space-y-2">
      <RouterLink to="/coordenacao" class="text-sm font-semibold text-paper-primary underline">Voltar à Coordenação</RouterLink>
      <h1 id="titulo-pedidos" class="text-2xl font-bold text-paper-text">Solicitações de acesso</h1>
      <p role="status" class="font-semibold text-paper-primary">{{ textoPendentes }}</p>
    </header>

    <Card>
      <div class="grid gap-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div class="min-w-0">
          <label for="busca-acesso" class="block text-sm font-semibold">Buscar por nome, identificação ou e-mail</label>
          <input id="busca-acesso" v-model="busca" type="search" class="mt-1 w-full rounded border border-stone-400 p-2">
        </div>
        <div class="min-w-0">
          <label for="situacao-acesso" class="block text-sm font-semibold">Situação</label>
          <select id="situacao-acesso" v-model="situacao" class="mt-1 w-full rounded border border-stone-400 p-2">
            <option value="">Todas</option>
            <option v-for="(rotulo, valor) in rotulos" :key="valor" :value="valor">{{ rotulo }}</option>
          </select>
        </div>
      </div>
    </Card>

    <p v-if="mensagem" id="resultado-decisao" role="status" tabindex="-1" class="rounded-lg bg-emerald-50 p-3 text-sm font-semibold text-emerald-900">{{ mensagem }}</p>
    <p v-if="falha" role="alert" class="rounded-lg bg-red-50 p-3 text-sm font-semibold text-red-900">{{ falha }}</p>
    <p v-if="!lista.pedidos.length" class="rounded-lg bg-white p-4 text-sm text-stone-700">
      {{ busca.trim() || situacao ? 'Nenhuma solicitação corresponde aos filtros.' : 'Nenhuma solicitação recebida neste setor.' }}
    </p>
    <article v-for="pedido in lista.pedidos" :key="pedido.id" :aria-labelledby="'pedido-' + pedido.id">
      <Card>
        <div class="flex flex-wrap items-start justify-between gap-2">
          <h2 :id="'pedido-' + pedido.id" class="min-w-0 break-words text-lg font-bold text-paper-text">{{ pedido.nome }}</h2>
          <span class="rounded-full bg-stone-100 px-3 py-1 text-sm font-semibold text-stone-800">{{ rotulos[pedido.situacao] }}</span>
        </div>
        <dl class="mt-3 grid gap-3 text-sm text-stone-700 sm:grid-cols-2">
          <div class="min-w-0"><dt class="font-semibold">E-mail institucional</dt><dd class="break-words">{{ pedido.email }}</dd></div>
          <div class="min-w-0"><dt class="font-semibold">Identificação funcional</dt><dd class="break-words">{{ pedido.identificacaoFuncional }}</dd></div>
          <div><dt class="font-semibold">Setor</dt><dd>{{ nomeSetor(pedido.setorId) }}</dd></div>
          <div><dt class="font-semibold">Solicitada em</dt><dd><time :datetime="pedido.solicitadoEm">{{ formatarData.format(new Date(pedido.solicitadoEm)) }}</time></dd></div>
          <template v-if="pedido.decididoPor && pedido.decididoEm">
            <div><dt class="font-semibold">Responsável pela decisão</dt><dd>{{ nomeResponsavel(pedido.decididoPor) }}</dd></div>
            <div><dt class="font-semibold">Decidida em</dt><dd><time :datetime="pedido.decididoEm">{{ formatarData.format(new Date(pedido.decididoEm)) }}</time></dd></div>
            <div v-if="pedido.motivo" class="min-w-0 sm:col-span-2"><dt class="font-semibold">Motivo</dt><dd class="whitespace-pre-wrap break-words">{{ pedido.motivo }}</dd></div>
          </template>
        </dl>
        <div v-if="pedido.situacao === 'pendente'" class="mt-4">
          <Button v-if="revisando?.id !== pedido.id" :id="'revisar-' + pedido.id" type="button" @click="revisar(pedido)">Revisar solicitação</Button>
          <section v-else class="space-y-3 rounded-lg border border-stone-200 bg-stone-50 p-3" :aria-labelledby="'conferir-' + pedido.id">
            <h3 :id="'conferir-' + pedido.id" tabindex="-1" class="font-bold text-paper-text">Conferir solicitação</h3>
            <p class="text-sm text-stone-700">A aprovação concede o perfil de Marcadora no setor indicado. Informe um motivo para recusar.</p>
            <div>
              <label for="motivo-decisao" class="block text-sm font-semibold">Motivo da decisão</label>
              <textarea id="motivo-decisao" v-model="motivo" maxlength="300" rows="3" class="mt-1 w-full rounded border border-stone-400 p-2 text-sm"></textarea>
            </div>
            <p v-if="falha" role="alert" class="text-sm font-semibold text-paper-primary">{{ falha }}</p>
            <div class="flex flex-wrap gap-2">
              <Button type="button" @click="decidir('aprovado')">Confirmar aprovação</Button>
              <Button type="button" variant="secondary" @click="decidir('recusado')">Confirmar recusa</Button>
              <Button type="button" variant="secondary" @click="cancelar">Cancelar</Button>
            </div>
          </section>
        </div>
      </Card>
    </article>
    <PaginacaoTabela v-if="lista.totalPaginas > 1" :pagina="pagina" :total="lista.totalPaginas" rotulo="Paginação de solicitações de acesso" @update:pagina="mudarPagina" />
  </section>
</template>
