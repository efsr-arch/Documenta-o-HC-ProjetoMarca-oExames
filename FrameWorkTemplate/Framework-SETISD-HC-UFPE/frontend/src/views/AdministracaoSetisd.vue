<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import Card from '../components/Card.vue';
import Button from '../components/Button.vue';
import { setoresDemo } from '../data/acessoSigexDemo';
import { useAcessoSigexDemo } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { acessoService, type SetorOption } from '../services/acessoService';

const auth = useAuthStore();
const demo = useAcessoSigexDemo();
const identidadeId = ref('');
const setorId = ref('');
const erro = ref('');
const mensagem = ref('');
const identidadesDisponiveis = ref<any[]>([]);
const setores = ref<SetorOption[]>([...setoresDemo]);
const equipeTecnica = ref<any[]>([]);
const formatarHorario = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife' });

async function carregar() {
  if (!auth.pode('coordenadora.provisionar')) return;
  if (auth.sessaoSigex?.modo === 'institucional') {
    try {
      identidadesDisponiveis.value = await acessoService.identidadesDisponiveis();
      setores.value = await acessoService.setores();
      equipeTecnica.value = await acessoService.equipe();
    } catch { erro.value = 'Não foi possível carregar os dados administrativos.'; }
  } else {
    identidadesDisponiveis.value = demo.identidadesDisponiveis;
    equipeTecnica.value = demo.equipeTecnica;
  }
}
onMounted(carregar);
watch(() => auth.sessaoSigex, carregar);

async function provisionar(): Promise<void> {
  erro.value = ''; mensagem.value = '';
  try {
    if (auth.sessaoSigex?.modo === 'institucional') {
      await acessoService.provisionarCoordenadora({ identidade_id: identidadeId.value, setor_id: setorId.value });
      await carregar();
    } else {
      demo.provisionarCoordenadora(identidadeId.value, setorId.value);
      identidadesDisponiveis.value = demo.identidadesDisponiveis;
      equipeTecnica.value = demo.equipeTecnica;
    }
    identidadeId.value = ''; setorId.value = '';
    mensagem.value = 'Vínculo de coordenadora concedido.';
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
        <p class="mt-2 text-sm text-stone-600">Selecione uma identidade sem vínculo e o setor que ela poderá coordenar.</p>
        <form v-if="identidadesDisponiveis.length" class="mt-4 grid gap-4 sm:grid-cols-2" @submit.prevent="provisionar">
          <label class="text-sm font-semibold text-paper-text">
            Identidade sem vínculo
            <select v-model="identidadeId" required class="mt-1 block w-full rounded-lg border border-stone-300 p-2 text-sm">
              <option disabled value="">Selecione a identidade</option>
              <option v-for="item in identidadesDisponiveis" :key="item.id" :value="item.id">{{ item.nome }} ({{ item.usuario }})</option>
            </select>
          </label>
          <label class="text-sm font-semibold text-paper-text">
            Setor autorizado
            <select v-model="setorId" required class="mt-1 block w-full rounded-lg border border-stone-300 p-2 text-sm">
              <option disabled value="">Selecione o setor</option>
              <option v-for="setor in setores" :key="setor.id" :value="setor.id">{{ setor.nome }}</option>
            </select>
          </label>
          <Button type="submit" :disabled="!identidadeId || !setorId" class="w-fit">Conceder vínculo</Button>
        </form>
        <p v-else class="mt-4 text-sm text-stone-600">Todas as identidades já possuem vínculo.</p>
        <p v-if="mensagem" class="mt-3 text-sm text-green-800" role="status">{{ mensagem }}</p>
        <p v-if="erro" class="mt-3 text-sm text-paper-primary" role="alert">{{ erro }}</p>
      </Card>
      <Card>
        <h2 class="text-lg font-semibold text-paper-text">Vínculos</h2>
        <ul class="mt-3 divide-y divide-stone-200">
          <li v-for="item in equipeTecnica" :key="item.identidade_id || item.identidadeId" class="flex flex-wrap justify-between gap-2 py-2 text-sm">
            <span class="font-semibold text-paper-text">{{ item.nome }}</span>
            <span class="text-stone-600">{{ item.perfil }} · {{ item.setor_id || item.setorId || 'SETISD' }} · {{ item.ativo ? 'Ativo' : 'Inativo' }}</span>
          </li>
        </ul>
      </Card>
    </template>
    <Card v-else-if="auth.pode('configuracao.institucional')">
      <h2 class="text-lg font-semibold text-paper-text">Identidades institucionais</h2>
      <RouterLink to="/configuracoes" class="mt-3 inline-block font-semibold text-paper-primary underline">Abrir configurações do framework</RouterLink>
    </Card>
  </section>
</template>
