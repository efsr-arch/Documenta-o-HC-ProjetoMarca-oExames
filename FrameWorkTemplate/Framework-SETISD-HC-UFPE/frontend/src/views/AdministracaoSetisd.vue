<script setup lang="ts">
import { ref } from 'vue';
import Card from '../components/Card.vue';
import Button from '../components/Button.vue';
import { setoresDemo } from '../data/acessoSigexDemo';
import { useAcessoSigexDemo } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';

const auth = useAuthStore();
const demo = useAcessoSigexDemo();
const identidadeId = ref('');
const setorId = ref('');
const erro = ref('');
const mensagem = ref('');
const formatarHorario = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife',
});

/** Confirma o vínculo técnico usando somente identidades sintéticas elegíveis. */
function provisionar(): void {
  erro.value = '';
  mensagem.value = '';
  try {
    demo.provisionarCoordenadora(identidadeId.value, setorId.value);
    identidadeId.value = '';
    setorId.value = '';
    mensagem.value = 'Vínculo demonstrativo de coordenadora concedido.';
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível conceder o vínculo.';
  }
}
</script>

<template>
  <section class="space-y-5" aria-labelledby="titulo-setisd">
    <h1 id="titulo-setisd" class="text-2xl font-bold text-paper-text">Administração SETISD</h1>
    <template v-if="auth.pode('coordenadora.provisionar')">
      <Card>
        <h2 class="text-lg font-semibold text-paper-text">Provisionar coordenadora</h2>
        <p class="mt-2 text-sm text-stone-600">Selecione uma identidade sintética sem vínculo e o setor que ela poderá coordenar.</p>
        <form v-if="demo.identidadesDisponiveis.length" class="mt-4 grid gap-4 sm:grid-cols-2" @submit.prevent="provisionar">
          <label class="text-sm font-semibold text-paper-text">
            Identidade sem vínculo
            <select v-model="identidadeId" required class="mt-1 block w-full rounded-lg border border-stone-300 p-2 text-sm">
              <option disabled value="">Selecione a identidade</option>
              <option v-for="item in demo.identidadesDisponiveis" :key="item.id" :value="item.id">{{ item.nome }}</option>
            </select>
          </label>
          <label class="text-sm font-semibold text-paper-text">
            Setor autorizado
            <select v-model="setorId" required class="mt-1 block w-full rounded-lg border border-stone-300 p-2 text-sm">
              <option disabled value="">Selecione o setor</option>
              <option v-for="setor in setoresDemo" :key="setor.id" :value="setor.id">{{ setor.nome }}</option>
            </select>
          </label>
          <Button type="submit" :disabled="!identidadeId || !setorId" class="w-fit">Conceder vínculo</Button>
        </form>
        <p v-else class="mt-4 text-sm text-stone-600">Todas as identidades sintéticas já possuem vínculo.</p>
        <p v-if="mensagem" class="mt-3 text-sm text-green-800" role="status">{{ mensagem }}</p>
        <p v-if="erro" class="mt-3 text-sm text-paper-primary" role="alert">{{ erro }}</p>
      </Card>
      <Card>
        <h2 class="text-lg font-semibold text-paper-text">Vínculos sintéticos</h2>
        <ul class="mt-3 divide-y divide-stone-200">
          <li v-for="item in demo.equipeTecnica" :key="item.identidadeId" class="flex flex-wrap justify-between gap-2 py-2 text-sm">
            <span class="font-semibold text-paper-text">{{ item.nome }}</span>
            <span class="text-stone-600">{{ item.perfilNome }} · {{ item.setorNome }} · {{ item.ativo ? 'Ativo' : 'Inativo' }}</span>
            <small v-if="item.provisionamento" class="basis-full text-stone-600">
              Provisionado por {{ item.provisionamento.responsavelId }} em {{ formatarHorario.format(new Date(item.provisionamento.registradoEm)) }}
            </small>
          </li>
        </ul>
      </Card>
    </template>
    <Card v-else-if="auth.pode('configuracao.institucional')">
      <h2 class="text-lg font-semibold text-paper-text">Identidades institucionais</h2>
      <RouterLink to="/configuracoes" class="mt-3 inline-block font-semibold text-paper-primary underline">
        Abrir configurações do framework
      </RouterLink>
    </Card>
  </section>
</template>
