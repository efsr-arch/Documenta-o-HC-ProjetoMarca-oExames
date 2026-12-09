<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import { identidadesDemo, setoresDemo } from '../data/acessoSigexDemo';
import { modoDemoHabilitado, useAcessoSigexDemo } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';
import { acessoService } from '../services/acessoService';

const equipe = useAcessoSigexDemo();
const auth = useAuthStore();
const filas = useFilasAutorizadas();
const busca = ref('');
const situacao = ref('');
const motivo = ref('');
const erro = ref('');
const mensagem = ref('');
const membros = ref<any[]>([]);
const operacao = ref<any>(null);
const usarApi = computed(() => auth.sessaoSigex?.modo === 'institucional');

async function carregar() {
  if (!usarApi.value) return;
  try { membros.value = await acessoService.equipe(auth.sessaoSigex?.setorId ?? undefined); }
  catch { erro.value = 'Não foi possível carregar a equipe.'; }
}
onMounted(carregar);
watch(() => auth.sessaoSigex, carregar);

const lista = computed(() => {
  const base = usarApi.value ? membros.value.map(m => ({
    id: m.vinculo_id, identidadeId: m.identidade_id, nome: m.nome, usuario: m.usuario, email: m.email || '',
    setorId: m.setor_id, perfil: m.perfil, ativo: m.ativo, revisao: m.revisao, ingressoEm: m.ingresso_em,
  })) : equipe.listarEquipe({ busca: busca.value, situacao: (situacao.value as any) || undefined }, 1).marcadoras;
  const termo = busca.value.trim().toLowerCase();
  return base.filter((m: any) => (!situacao.value || (situacao.value === 'ativa' ? m.ativo : !m.ativo))
    && (!termo || [m.nome,m.usuario,m.email,m.identidadeId].some((v:string)=>String(v||'').toLowerCase().includes(termo))));
});
const ativas = computed(() => lista.value.filter((m:any)=>m.ativo).length);
const destinos = computed(() => lista.value.filter((m:any)=>m.ativo && m.perfil === 'marcadora'));

async function revisar(marcadora: any, acao: 'desativar'|'reativar') {
  operacao.value = { acao, marcadora }; motivo.value=''; erro.value=''; mensagem.value='';
  await nextTick(); document.getElementById('titulo-operacao-equipe')?.focus();
}
async function cancelar() { operacao.value = null; erro.value=''; }
async function confirmar() {
  const proposta = operacao.value; if (!proposta) return;
  erro.value = '';
  try {
    if (usarApi.value) {
      await acessoService.alterarVinculo(proposta.marcadora.id, { acao: proposta.acao, motivo: motivo.value, revisao: proposta.marcadora.revisao });
      await carregar();
    } else {
      equipe.alterarVinculo({ vinculoId: proposta.marcadora.id, revisao: proposta.marcadora.revisao, acao: proposta.acao, motivo: motivo.value });
    }
    mensagem.value = proposta.acao === 'desativar' ? 'Vínculo desativado.' : 'Vínculo reativado.';
    operacao.value = null;
  } catch (falha) { erro.value = falha instanceof Error ? falha.message : 'Não foi possível concluir a operação.'; }
}
const nomeSetor = (id: string | null) => setoresDemo.find(item => item.id === id)?.nome ?? id;
</script>

<template>
  <section class="min-w-0 space-y-5" aria-labelledby="titulo-equipe">
    <header class="space-y-2">
      <RouterLink :to="{ name: 'Coordenação' }" class="text-sm font-semibold text-paper-primary underline">Voltar à Coordenação</RouterLink>
      <h1 id="titulo-equipe" class="text-2xl font-bold text-paper-text">Equipe</h1>
    </header>
    <template v-if="!modoDemoHabilitado && auth.sessaoSigex?.modo !== 'institucional'">
      <p role="status" class="rounded-lg bg-white p-4 text-sm text-stone-700">A gestão da equipe está indisponível.</p>
    </template>
    <template v-else>
      <dl class="grid grid-cols-3 gap-2 text-sm">
        <div class="rounded-lg bg-white p-3"><dt>Marcadoras</dt><dd class="text-xl font-bold">{{ lista.length }}</dd></div>
        <div class="rounded-lg bg-white p-3"><dt>Ativas</dt><dd class="text-xl font-bold">{{ ativas }}</dd></div>
        <div class="rounded-lg bg-white p-3"><dt>Inativas</dt><dd class="text-xl font-bold">{{ lista.length - ativas }}</dd></div>
      </dl>
      <Card>
        <div class="grid gap-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div class="min-w-0"><label for="busca-equipe" class="block text-sm font-semibold">Buscar por nome, usuário ou identificação</label>
            <input id="busca-equipe" v-model="busca" type="search" class="mt-1 w-full rounded border border-stone-400 p-2"></div>
          <div class="min-w-0"><label for="situacao-equipe" class="block text-sm font-semibold">Situação</label>
            <select id="situacao-equipe" v-model="situacao" class="mt-1 w-full rounded border border-stone-400 p-2">
              <option value="">Todas</option><option value="ativa">Ativas</option><option value="inativa">Inativas</option></select></div>
        </div>
      </Card>
      <p v-if="mensagem" id="resultado-equipe" role="status" tabindex="-1" class="rounded-lg bg-emerald-50 p-3 text-sm font-semibold text-emerald-900">{{ mensagem }}</p>
      <p v-if="erro && !operacao" role="alert" class="rounded-lg bg-red-50 p-3 text-sm font-semibold text-red-900">{{ erro }}</p>
      <article v-for="item in lista" :key="item.id" :aria-labelledby="'marcadora-' + item.id">
        <Card>
          <div class="flex flex-wrap items-center gap-2">
            <h2 :id="'marcadora-' + item.id" class="min-w-0 break-words text-lg font-bold text-paper-text">{{ item.nome }}</h2>
            <span class="rounded-full bg-stone-100 px-3 py-1 text-sm font-semibold">{{ item.ativo ? 'Ativa' : 'Inativa' }}</span>
            <span class="rounded-full bg-stone-100 px-3 py-1 text-sm">{{ item.perfil }}</span>
          </div>
          <dl class="mt-3 grid gap-3 text-sm text-stone-700 sm:grid-cols-2">
            <div><dt class="font-semibold">Identificação</dt><dd>{{ item.identidadeId }}</dd></div>
            <div><dt class="font-semibold">Usuário</dt><dd>{{ item.usuario }}</dd></div>
            <div><dt class="font-semibold">Setor</dt><dd>{{ nomeSetor(item.setorId) }}</dd></div>
          </dl>
          <Button :id="'alterar-' + item.id" type="button" class="mt-4" @click="revisar(item, item.ativo ? 'desativar' : 'reativar')">
            {{ item.ativo ? 'Desativar vínculo' : 'Reativar vínculo' }}
          </Button>
          <form v-if="operacao?.marcadora.id === item.id" class="mt-4 space-y-3 rounded-lg border border-stone-200 bg-stone-50 p-3" novalidate @submit.prevent="confirmar">
            <h3 id="titulo-operacao-equipe" tabindex="-1" class="font-bold text-paper-text">{{ operacao.acao === 'desativar' ? 'Desativar ' : 'Reativar ' }}{{ item.nome }}</h3>
            <p class="text-sm">{{ operacao.acao === 'desativar' ? 'O acesso será bloqueado. A autoria das operações anteriores será preservada.' : 'O vínculo será restaurado.' }}</p>
            <label for="motivo-equipe" class="block text-sm font-semibold">Motivo da alteração</label>
            <textarea id="motivo-equipe" v-model="motivo" required maxlength="300" rows="3" class="w-full rounded border border-stone-400 p-2 text-sm"></textarea>
            <p v-if="erro" role="alert" class="text-sm font-semibold text-paper-primary">{{ erro }}</p>
            <div class="flex flex-wrap gap-2">
              <Button type="submit">{{ operacao.acao === 'desativar' ? 'Confirmar desativação' : 'Confirmar reativação' }}</Button>
              <Button type="button" variant="secondary" @click="cancelar">Cancelar</Button>
            </div>
          </form>
        </Card>
      </article>
    </template>
  </section>
</template>
