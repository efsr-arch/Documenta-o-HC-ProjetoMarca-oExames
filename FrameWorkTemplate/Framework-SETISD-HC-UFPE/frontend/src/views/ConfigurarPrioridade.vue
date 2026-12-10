<script setup lang="ts">
import { computed, nextTick, reactive, ref, shallowRef, watch } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import IndicadorPrioridade from '../components/IndicadorPrioridade.vue';
import { identidadesDemo } from '../data/acessoSigexDemo';
import { criteriosPrioridade, esquemaPesos, esquemaValores, pesosIniciais, rotulosPrioridade,
  type CriterioPrioridade, type PesosPrioridade } from '../domain/prioridade';
import { modoDemoHabilitado } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { useFilasAutorizadas } from '../stores/filasAutorizadas';

const auth = useAuthStore();
const filas = useFilasAutorizadas();
const configuracao = computed(() => filas.configuracaoPrioridade());
const pesos = reactive<Record<CriterioPrioridade, number | string>>({ ...pesosIniciais });
const entradas = reactive<Record<CriterioPrioridade, number | string>>({ sid: 100, localizacao: 0, especialidade: 0 });
const simulacao = shallowRef<ReturnType<typeof filas.simularPrioridade>>();
const baseSimulada = ref<{ setorId: string; revisao: number; pesos: PesosPrioridade }>();
const confirmando = ref(false);
const confirmada = ref(false);
const motivo = ref('');
const erro = ref('');
const mensagem = ref('');
const formatar = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
const dataHora = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife' });
const nomeAutora = (id: string | null) => id ? identidadesDemo.find(item => item.id === id)?.nome ?? id : 'Configuração inicial';

const soma = computed(() => Object.values(pesos).reduce<number>((total, item) => total + (typeof item === 'number' ? item : 0), 0));
const pesosValidados = computed(() => esquemaPesos.safeParse(pesos));
const valoresValidados = computed(() => esquemaValores.safeParse(Object.fromEntries(
  criteriosPrioridade.map(criterio => [criterio, entradas[criterio] === '' ? null : entradas[criterio]]),
)));
const diferenca = computed(() => {
  const atual = simulacao.value?.atual.pontuacao;
  const proposta = simulacao.value?.proposta.pontuacao;
  return atual == null || proposta == null ? null : proposta - atual;
});
const amostra = computed(() => ['Marcação', 'Espera'].flatMap(fila =>
  simulacao.value?.ordenacao.filter(item => item.fila === fila).slice(0, 6) ?? []));
const nota = (valor: number | null) => valor === null ? 'Pendente de conferência' : formatar.format(valor);

function limparSimulacao(): void {
  simulacao.value = undefined;
  baseSimulada.value = undefined;
  confirmando.value = false;
  confirmada.value = false;
  motivo.value = '';
  erro.value = '';
}

watch([pesos, entradas], limparSimulacao, { flush: 'sync' });
watch(() => auth.sessaoSigex, () => {
  limparSimulacao();
  Object.assign(pesos, configuracao.value?.vigente.pesos ?? pesosIniciais);
  mensagem.value = '';
}, { immediate: true });

async function simular(): Promise<void> {
  const vigente = configuracao.value?.vigente;
  if (!vigente || !pesosValidados.value.success || !valoresValidados.value.success) return;
  limparSimulacao();
  mensagem.value = '';
  try {
    const dados = { setorId: vigente.setorId, revisao: vigente.revisao, pesos: pesosValidados.value.data };
    simulacao.value = filas.simularPrioridade({ ...dados, valores: valoresValidados.value.data });
    baseSimulada.value = dados;
    await nextTick();
    document.getElementById('titulo-simulacao-prioridade')?.focus();
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível simular a prioridade.';
  }
}

async function revisar(): Promise<void> {
  if (!baseSimulada.value) return;
  confirmando.value = true;
  await nextTick();
  document.getElementById('motivo-publicacao-prioridade')?.focus();
}

async function publicar(): Promise<void> {
  if (!baseSimulada.value) return;
  erro.value = '';
  try {
    if (usarApi.value) {
      await configuracaoService.publicarPrioridade({
        setor_id: baseSimulada.value.setorId, revisao: baseSimulada.value.revisao,
        peso_sid: baseSimulada.value.pesos.sid, peso_localizacao: baseSimulada.value.pesos.localizacao, peso_especialidade: baseSimulada.value.pesos.especialidade,
        confirmada: confirmada.value, motivo: motivo.value,
      });
      await carregar();
    } else {
      filas.publicarPrioridade({ ...baseSimulada.value, confirmada: confirmada.value, motivo: motivo.value });
    }
    limparSimulacao();
    mensagem.value = 'Nova versão de prioridade publicada.';
    await nextTick();
    document.getElementById('resultado-prioridade')?.focus();
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível publicar a configuração.';
  }
}
</script>

<template>
  <section class="min-w-0 space-y-5" aria-labelledby="titulo-prioridade">
    <header class="space-y-2">
      <RouterLink v-if="modoDemoHabilitado" :to="{ name: 'Coordenação' }" class="text-sm font-semibold text-paper-primary underline">Voltar à Coordenação</RouterLink>
      <h1 id="titulo-prioridade" class="text-2xl font-bold text-paper-text">Configuração de prioridade</h1>
    </header>
    <p v-if="!modoDemoHabilitado" role="status" class="rounded-lg bg-white p-4 text-sm text-stone-700">
      A configuração institucional de prioridade está indisponível no SIGEx-HC.
    </p>
    <template v-else-if="configuracao">
      <p v-if="mensagem" id="resultado-prioridade" role="status" tabindex="-1" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{{ mensagem }}</p>
      <Card>
        <h2 class="text-lg font-bold">Configuração vigente · Versão {{ configuracao.vigente.versao }}</h2>
        <dl class="my-3 grid grid-cols-3 gap-2 text-sm">
          <div v-for="criterio in criteriosPrioridade" :key="criterio" class="min-w-0 break-words rounded bg-stone-50 p-2">
            <dt>{{ rotulosPrioridade[criterio] }}</dt><dd class="font-bold">{{ configuracao.vigente.pesos[criterio] }}%</dd>
          </div>
        </dl>
        <p class="text-sm text-stone-700">
          {{ nomeAutora(configuracao.vigente.autoraId) }}<span v-if="configuracao.vigente.publicadaEm">
            · <time :datetime="configuracao.vigente.publicadaEm">{{ dataHora.format(new Date(configuracao.vigente.publicadaEm)) }}</time>
          </span>
        </p>
        <p class="mt-2 text-sm">Prioridade = (SID × peso SID + Localização × peso Localização + Especialidade × peso Especialidade) ÷ 100.</p>
        <p class="mt-1 text-sm text-stone-700">Valores sintéticos de 0 a 100. Dias corridos são informativos. Os critérios dependem de validação institucional.</p>
      </Card>

      <Card>
        <form class="space-y-4" novalidate @submit.prevent="simular">
          <fieldset class="space-y-2">
            <legend class="text-lg font-bold">Pesos propostos</legend>
            <div class="grid gap-3 sm:grid-cols-3">
              <div v-for="criterio in criteriosPrioridade" :key="criterio" class="min-w-0">
                <label :for="'peso-' + criterio" class="block text-sm font-semibold">Peso {{ rotulosPrioridade[criterio] }}</label>
                <input :id="'peso-' + criterio" v-model.number="pesos[criterio]" type="number" inputmode="numeric" min="0" max="100" step="1"
                  aria-describedby="soma-pesos" class="mt-1 w-full rounded border border-stone-400 p-2">
              </div>
            </div>
            <p id="soma-pesos" role="status" :class="pesosValidados.success ? 'text-stone-700' : 'text-paper-primary'" class="text-sm font-semibold">
              Soma dos pesos · {{ soma }}%<span v-if="!pesosValidados.success">. Use pesos inteiros de 0 a 100 que somem 100%.</span>
            </p>
          </fieldset>
          <fieldset class="space-y-2">
            <legend class="font-bold">Valores sintéticos para simular</legend>
            <p class="text-sm text-stone-700">Deixe em branco para simular um critério ausente.</p>
            <div class="grid gap-3 sm:grid-cols-3">
              <div v-for="criterio in criteriosPrioridade" :key="criterio" class="min-w-0">
                <label :for="'valor-' + criterio" class="block text-sm font-semibold">Valor {{ rotulosPrioridade[criterio] }}</label>
                <input :id="'valor-' + criterio" v-model.number="entradas[criterio]" type="number" inputmode="decimal" min="0" max="100" step="any"
                  class="mt-1 w-full rounded border border-stone-400 p-2">
              </div>
            </div>
            <p v-if="!valoresValidados.success" role="alert" class="text-sm text-paper-primary">Informe valores finitos entre 0 e 100.</p>
          </fieldset>
          <Button type="submit" :disabled="!pesosValidados.success || !valoresValidados.success">Simular configuração</Button>
        </form>
      </Card>

      <template v-if="simulacao">
        <Card>
          <h2 id="titulo-simulacao-prioridade" tabindex="-1" class="text-lg font-bold">Resultado da simulação</h2>
          <div class="mt-3 grid gap-3 sm:grid-cols-2">
            <section v-for="(resultado, rotulo) in { Vigente: simulacao.atual, Proposta: simulacao.proposta }" :key="rotulo" class="rounded border border-stone-200 p-3">
              <h3 class="mb-2 font-semibold">{{ rotulo }}</h3>
              <IndicadorPrioridade :valor="resultado.pontuacao" />
              <p v-if="resultado.faltantes.length" class="mt-2 text-sm">
                Critérios a conferir · {{ resultado.faltantes.map(criterio => rotulosPrioridade[criterio]).join(', ') }}
              </p>
              <dl class="mt-2 space-y-1 text-sm">
                <div v-for="criterio in criteriosPrioridade" :key="criterio" class="flex justify-between gap-2">
                  <dt>{{ rotulosPrioridade[criterio] }}</dt><dd>{{ nota(resultado.contribuicoes[criterio]) }}</dd>
                </div>
              </dl>
            </section>
          </div>
          <p class="mt-3 text-sm font-semibold">
            {{ diferenca === null ? 'Dados insuficientes para comparar as pontuações.' : 'Diferença · ' + (diferenca > 0 ? '+' : '') + formatar.format(diferenca) + ' pontos' }}
          </p>
        </Card>
        <Card>
          <h2 class="text-lg font-bold">Impacto na ordenação</h2>
          <p v-if="!amostra.length" class="mt-2 text-sm">Nenhuma solicitação elegível para comparar.</p>
          <template v-else>
            <p class="mt-2 text-sm text-stone-700">Amostra de até seis solicitações por fila. As posições consideram a fila inteira antes e depois da proposta.</p>
            <p v-if="!simulacao.comparavel" class="mt-2 text-sm font-semibold text-paper-primary">
              Dados insuficientes para comparar a ordenação por pontuação.
            </p>
            <div class="mt-3 overflow-x-auto" tabindex="0" role="region" aria-label="Comparação das posições">
              <table class="w-full text-left text-sm">
                <thead><tr class="border-b border-stone-200">
                  <th scope="col" class="p-2">Protocolo</th><th scope="col" class="p-2">Fila</th>
                  <th scope="col" class="p-2">Nota vigente → proposta</th><th scope="col" class="p-2">Posição</th>
                </tr></thead>
                <tbody>
                  <tr v-for="item in amostra" :key="item.fila + item.id" class="border-b border-stone-200">
                    <th scope="row" class="p-2">#{{ item.protocolo }}</th><td class="p-2">{{ item.fila }}</td>
                    <td class="p-2">{{ nota(item.resultadoAtual.pontuacao) }} → {{ nota(item.resultadoProposta.pontuacao) }}</td>
                    <td class="whitespace-nowrap p-2">
                      <template v-if="item.resultadoAtual.pontuacao === null && item.resultadoProposta.pontuacao === null">Em conferência</template>
                      <template v-else>{{ item.atual }} → {{ item.proposta }}</template>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
          <Button type="button" class="mt-4" @click="revisar">Revisar publicação</Button>
        </Card>
      </template>

      <Card v-if="confirmando">
        <form class="space-y-3" novalidate @submit.prevent="publicar">
          <h2 class="text-lg font-bold">Publicar configuração</h2>
          <p class="text-sm">Os pesos simulados serão aplicados às solicitações elegíveis deste setor.</p>
          <div>
            <label for="motivo-publicacao-prioridade" class="block text-sm font-semibold">Motivo da publicação</label>
            <input id="motivo-publicacao-prioridade" v-model="motivo" required maxlength="300" class="mt-1 w-full rounded border border-stone-400 p-2">
          </div>
          <label class="flex items-center gap-2 text-sm"><input v-model="confirmada" type="checkbox">Confirmo a publicação desta configuração</label>
          <div class="flex flex-wrap gap-2">
            <Button type="submit" :disabled="!confirmada || !motivo.trim()">Publicar configuração</Button>
            <Button type="button" variant="secondary" @click="confirmando = false; confirmada = false">Cancelar</Button>
          </div>
        </form>
      </Card>
      <p v-if="erro" role="alert" class="rounded bg-white p-3 text-sm font-semibold text-paper-primary">{{ erro }}</p>

      <Card>
        <details>
          <summary class="cursor-pointer font-semibold">Histórico de configurações</summary>
          <ul class="mt-3 space-y-3 text-sm">
            <li v-for="versao in configuracao.versoes.slice().reverse()" :key="versao.id" class="min-w-0 rounded border border-stone-200 p-3">
              <p class="font-bold">Versão {{ versao.versao }} · {{ versao.situacao === 'vigente' ? 'Vigente' : 'Anterior' }}</p>
              <p>SID {{ versao.pesos.sid }}% · Localização {{ versao.pesos.localizacao }}% · Especialidade {{ versao.pesos.especialidade }}%</p>
              <p>{{ nomeAutora(versao.autoraId) }}<span v-if="versao.publicadaEm">
                · <time :datetime="versao.publicadaEm">{{ dataHora.format(new Date(versao.publicadaEm)) }}</time>
              </span></p>
              <p class="break-words">{{ versao.motivo }}</p>
            </li>
          </ul>
        </details>
      </Card>
    </template>
  </section>
</template>
