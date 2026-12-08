<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import PaginacaoTabela from '../components/PaginacaoTabela.vue';
import { identidadesDemo, setoresDemo } from '../data/acessoSigexDemo';
import type { AcaoEquipe, FiltrosEquipe, MarcadoraEquipe } from '../domain/equipeDemo';
import { modoDemoHabilitado, useAcessoSigexDemo } from '../stores/acessoSigexDemo';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';

const equipe = useAcessoSigexDemo();
const filas = useFilasAutorizadas();
const busca = ref('');
const situacao = ref<FiltrosEquipe['situacao'] | ''>('');
const pagina = ref(1);
const motivo = ref('');
const destinoId = ref('');
const erro = ref('');
const mensagem = ref('');
type Atribuicao = ReturnType<typeof filas.listarAtribuidas>[number];
type Operacao =
  | { acao: AcaoEquipe; marcadora: MarcadoraEquipe }
  | { acao: 'redistribuir'; marcadora: MarcadoraEquipe; atribuicao: Atribuicao };
const operacao = ref<Operacao | null>(null);

const lista = computed(() => equipe.listarEquipe({ busca: busca.value, situacao: situacao.value || undefined }, pagina.value));
const atribuicoes = computed(() => new Map(lista.value.marcadoras.map(item => [item.id, filas.listarAtribuidas(item.id)])));
const destinos = computed(() => equipe.marcadorasDoSetor().filter(item => item.ativo));
const redistribuicoes = computed(() => filas.eventosRedistribuicao());
const horario = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife' });
const nomeSetor = (id: string | null) => setoresDemo.find(item => item.id === id)?.nome ?? id;
const nomeAtor = (id: string) => identidadesDemo.find(item => item.id === id)?.nome ?? id;

watch([busca, situacao], () => {
  pagina.value = 1;
  operacao.value = null;
});
watch(() => equipe.sessao, () => {
  operacao.value = null;
  mensagem.value = '';
});

function mudarPagina(destino: number): void {
  pagina.value = destino;
  operacao.value = null;
}

async function revisar(proposta: Operacao): Promise<void> {
  operacao.value = proposta;
  motivo.value = '';
  destinoId.value = '';
  erro.value = '';
  mensagem.value = '';
  await nextTick();
  document.getElementById('titulo-operacao-equipe')?.focus();
}

async function cancelar(): Promise<void> {
  const { marcadora, acao } = operacao.value ?? {};
  const id = acao === 'redistribuir' && operacao.value?.acao === 'redistribuir'
    ? 'redistribuir-' + operacao.value.atribuicao.id : 'alterar-' + marcadora?.id;
  operacao.value = null;
  await nextTick();
  document.getElementById(id)?.focus();
}

async function confirmar(): Promise<void> {
  const proposta = operacao.value;
  if (!proposta) return;
  erro.value = '';
  try {
    if (proposta.acao === 'redistribuir') {
      filas.redistribuir({
        solicitacaoId: proposta.atribuicao.id, origemVinculoId: proposta.marcadora.id,
        destinoId: destinoId.value, revisao: proposta.atribuicao.revisao, motivo: motivo.value,
      });
      mensagem.value = 'Solicitação redistribuída.';
    } else {
      equipe.alterarVinculo({
        vinculoId: proposta.marcadora.id, revisao: proposta.marcadora.revisao, acao: proposta.acao, motivo: motivo.value,
      });
      mensagem.value = proposta.acao === 'desativar' ? 'Vínculo desativado.' : 'Vínculo reativado.';
    }
    operacao.value = null;
    await nextTick();
    document.getElementById('resultado-equipe')?.focus();
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível concluir a operação.';
  }
}
</script>

<template>
  <section class="min-w-0 space-y-5" aria-labelledby="titulo-equipe">
    <header class="space-y-2">
      <RouterLink v-if="modoDemoHabilitado" :to="{ name: 'Coordenação' }" class="text-sm font-semibold text-paper-primary underline">Voltar à Coordenação</RouterLink>
      <h1 id="titulo-equipe" class="text-2xl font-bold text-paper-text">Equipe</h1>
    </header>
    <p v-if="!modoDemoHabilitado" role="status" class="rounded-lg bg-white p-4 text-sm text-stone-700">
      A gestão institucional da equipe está indisponível no SIGEx-HC.
    </p>
    <template v-else>
      <dl class="grid grid-cols-3 gap-2 text-sm">
        <div class="rounded-lg bg-white p-3"><dt>Marcadoras</dt><dd class="text-xl font-bold">{{ lista.total }}</dd></div>
        <div class="rounded-lg bg-white p-3"><dt>Ativas</dt><dd class="text-xl font-bold">{{ lista.ativas }}</dd></div>
        <div class="rounded-lg bg-white p-3"><dt>Inativas</dt><dd class="text-xl font-bold">{{ lista.inativas }}</dd></div>
      </dl>
      <Card>
        <div class="grid gap-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div class="min-w-0">
            <label for="busca-equipe" class="block text-sm font-semibold">Buscar por nome, usuário, e-mail ou identificação</label>
            <input id="busca-equipe" v-model="busca" type="search" class="mt-1 w-full rounded border border-stone-400 p-2">
          </div>
          <div class="min-w-0">
            <label for="situacao-equipe" class="block text-sm font-semibold">Situação</label>
            <select id="situacao-equipe" v-model="situacao" class="mt-1 w-full rounded border border-stone-400 p-2">
              <option value="">Todas</option>
              <option value="ativa">Ativas</option>
              <option value="inativa">Inativas</option>
            </select>
          </div>
        </div>
      </Card>

      <p v-if="mensagem" id="resultado-equipe" role="status" tabindex="-1" class="rounded-lg bg-emerald-50 p-3 text-sm font-semibold text-emerald-900">{{ mensagem }}</p>
      <p v-if="!lista.marcadoras.length" class="rounded-lg bg-white p-4 text-sm text-stone-700">
        {{ busca.trim() || situacao ? 'Nenhuma marcadora corresponde aos filtros.' : 'Nenhuma marcadora vinculada a este setor.' }}
      </p>
      <article v-for="item in lista.marcadoras" :key="item.id" :aria-labelledby="'marcadora-' + item.id">
        <Card>
          <div class="flex flex-wrap items-center gap-2">
            <h2 :id="'marcadora-' + item.id" class="min-w-0 break-words text-lg font-bold text-paper-text">{{ item.nome }}</h2>
            <span class="rounded-full bg-stone-100 px-3 py-1 text-sm font-semibold">{{ item.ativo ? 'Ativa' : 'Inativa' }}</span>
          </div>
          <dl class="mt-3 grid gap-3 text-sm text-stone-700 sm:grid-cols-2">
            <div><dt class="font-semibold">Identificação funcional</dt><dd>{{ item.identidadeId }}</dd></div>
            <div><dt class="font-semibold">Usuário</dt><dd>{{ item.usuario }}</dd></div>
            <div class="min-w-0"><dt class="font-semibold">E-mail sintético</dt><dd class="break-words">{{ item.email }}</dd></div>
            <div><dt class="font-semibold">Setor</dt><dd>{{ nomeSetor(item.setorId) }}</dd></div>
            <div v-if="item.ingressoEm"><dt class="font-semibold">Ingresso</dt><dd><time :datetime="item.ingressoEm">{{ horario.format(new Date(item.ingressoEm)) }}</time></dd></div>
          </dl>
          <Button :id="'alterar-' + item.id" type="button" class="mt-4"
            @click="revisar({ acao: item.ativo ? 'desativar' : 'reativar', marcadora: item })">
            {{ item.ativo ? 'Desativar vínculo' : 'Reativar vínculo' }}
          </Button>

          <section v-if="!item.ativo || (operacao?.marcadora.id === item.id && operacao.acao === 'desativar')" class="mt-4 space-y-2">
            <h3 class="font-semibold">Solicitações com atribuição verificada</h3>
            <p v-if="!atribuicoes.get(item.id)?.length" class="text-sm text-stone-700">Nenhuma atribuição aberta identificada.</p>
            <ul v-else class="space-y-2 text-sm">
              <li v-for="atribuicao in atribuicoes.get(item.id)" :key="atribuicao.id" class="flex flex-wrap items-center gap-2">
                <span>{{ atribuicao.protocolo }} · {{ atribuicao.exame }} · {{ atribuicao.situacao }}</span>
                <Button v-if="!item.ativo && destinos.length" :id="'redistribuir-' + atribuicao.id" type="button" variant="secondary"
                  @click="revisar({ acao: 'redistribuir', marcadora: item, atribuicao })">Redistribuir {{ atribuicao.protocolo }}</Button>
              </li>
            </ul>
            <p v-if="!item.ativo && !destinos.length && atribuicoes.get(item.id)?.length" class="text-sm">Nenhuma marcadora ativa disponível neste setor.</p>
            <p class="text-sm text-stone-700">Atribuições legadas sem vínculo verificado precisam de conferência.</p>
          </section>

          <form v-if="operacao?.marcadora.id === item.id" class="mt-4 space-y-3 rounded-lg border border-stone-200 bg-stone-50 p-3" novalidate @submit.prevent="confirmar">
            <h3 id="titulo-operacao-equipe" tabindex="-1" class="font-bold text-paper-text">
              {{ operacao.acao === 'redistribuir' ? 'Redistribuir ' + operacao.atribuicao.protocolo : (operacao.acao === 'desativar' ? 'Desativar ' : 'Reativar ') + item.nome }}
            </h3>
            <p v-if="operacao.acao === 'desativar'" class="text-sm">O acesso da profissional será bloqueado. As solicitações já atribuídas e a autoria das operações anteriores serão preservadas.</p>
            <p v-else-if="operacao.acao === 'reativar'" class="text-sm">O vínculo de Marcadora será restaurado. A profissional precisará entrar com sua própria credencial.</p>
            <div v-else>
              <label for="nova-responsavel" class="block text-sm font-semibold">Nova responsável</label>
              <select id="nova-responsavel" v-model="destinoId" required class="mt-1 w-full rounded border border-stone-400 p-2">
                <option value="">Selecione uma marcadora</option>
                <option v-for="destino in destinos" :key="destino.id" :value="destino.id">{{ destino.nome }} · {{ destino.usuario }}</option>
              </select>
            </div>
            <label for="motivo-equipe" class="block text-sm font-semibold">{{ operacao.acao === 'redistribuir' ? 'Motivo da redistribuição' : 'Motivo da alteração' }}</label>
            <textarea id="motivo-equipe" v-model="motivo" required maxlength="300" rows="3" class="w-full rounded border border-stone-400 p-2 text-sm"></textarea>
            <p v-if="erro" role="alert" class="text-sm font-semibold text-paper-primary">{{ erro }}</p>
            <div class="flex flex-wrap gap-2">
              <Button type="submit">{{ operacao.acao === 'redistribuir' ? 'Confirmar redistribuição' : operacao.acao === 'desativar' ? 'Confirmar desativação' : 'Confirmar reativação' }}</Button>
              <Button type="button" variant="secondary" @click="cancelar">Cancelar</Button>
            </div>
          </form>
          <details v-if="equipe.eventosEquipe(item.id).length" class="mt-4 text-sm">
            <summary class="cursor-pointer font-semibold">Histórico do vínculo</summary>
            <ul class="mt-2 space-y-2">
              <li v-for="evento in equipe.eventosEquipe(item.id)" :key="evento.id" class="break-words">
                {{ evento.acao === 'desativar' ? 'Desativação' : 'Reativação' }} · {{ nomeAtor(evento.atorId) }} ·
                <time :datetime="evento.horario">{{ horario.format(new Date(evento.horario)) }}</time><br>{{ evento.motivo }}
              </li>
            </ul>
          </details>
        </Card>
      </article>
      <PaginacaoTabela v-if="lista.totalPaginas > 1" :pagina="pagina" :total="lista.totalPaginas" rotulo="Paginação da equipe" @update:pagina="mudarPagina" />
      <Card v-if="redistribuicoes.length">
        <details class="text-sm">
          <summary class="cursor-pointer font-semibold">Histórico de redistribuições</summary>
          <ul class="mt-2 space-y-2">
            <li v-for="evento in redistribuicoes" :key="evento.id" class="break-words">
              {{ evento.solicitacaoId }} · De {{ evento.anterior.nome }} para {{ evento.novo.nome }} · {{ nomeAtor(evento.atorId) }} ·
              <time :datetime="evento.horario">{{ horario.format(new Date(evento.horario)) }}</time><br><span>{{ evento.motivo }}</span>
            </li>
          </ul>
        </details>
      </Card>
    </template>
  </section>
</template>
