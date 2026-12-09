<script setup lang="ts">
import { nextTick, onMounted, reactive, ref } from 'vue';
import { ZodError } from 'zod';
import Card from '../components/Card.vue';
import Button from '../components/Button.vue';
import { setoresDemo } from '../data/acessoSigexDemo';
import { dominioDemo, type DadosSolicitacaoAcesso } from '../domain/solicitacaoAcesso';
import { modoDemoHabilitado } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { useSolicitacoesAcesso } from '../stores/solicitacoesAcesso';
import { acessoService, type SetorOption } from '../services/acessoService';

const pedidos = useSolicitacoesAcesso();
const auth = useAuthStore();
const dados = reactive<DadosSolicitacaoAcesso>({ nome: '', email: '', identificacaoFuncional: '', setorId: '' });
const setores = ref<SetorOption[]>([...setoresDemo]);
const erros = ref<Partial<Record<keyof DadosSolicitacaoAcesso, string[]>>>({});
const confirmacao = ref('');
const falha = ref('');
const titulo = ref<HTMLElement>();
const status = ref<HTMLElement>();
const formulario = ref<HTMLFormElement>();
const campos = [
  { id: 'nome', rotulo: 'Nome completo', tipo: 'text', limite: 120 },
  { id: 'email', rotulo: 'E-mail institucional', tipo: 'email', limite: 254 },
  { id: 'identificacaoFuncional', rotulo: 'Identificação funcional', tipo: 'text', limite: 64 },
] as const;

onMounted(async () => {
  titulo.value?.focus();
  if (modoDemoHabilitado) return;
  try { setores.value = await acessoService.setoresPublicos(); } catch { /* mantém vazio/indisponível */ }
});

async function enviar(): Promise<void> {
  falha.value = '';
  erros.value = {};
  try {
    confirmacao.value = await pedidos.solicitar({ ...dados });
    Object.assign(dados, { nome: '', email: '', identificacaoFuncional: '', setorId: '' });
    await nextTick();
    status.value?.focus();
  } catch (erro) {
    if (erro instanceof ZodError) {
      erros.value = erro.flatten().fieldErrors;
      await nextTick();
      formulario.value?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
    } else {
      falha.value = 'Não foi possível registrar a solicitação. Tente novamente.';
    }
  }
}
</script>

<template>
  <section class="w-full max-w-md px-4 py-5" aria-labelledby="titulo-solicitacao">
    <Card>
      <template #header>
        <h1 id="titulo-solicitacao" ref="titulo" tabindex="-1" class="text-xl font-semibold">Solicitar acesso</h1>
      </template>
      <p v-if="!modoDemoHabilitado && setores.length === 0" role="status" class="text-sm text-stone-700">
        A solicitação institucional de acesso está indisponível no SIGEx-HC.
      </p>
      <p v-else-if="auth.isAuthenticated" role="status" class="text-sm text-stone-700">
        Encerre a sessão atual para solicitar acesso.
      </p>
      <p v-else-if="confirmacao" ref="status" tabindex="-1" role="status" class="text-sm font-semibold text-paper-text">
        {{ confirmacao }}
      </p>
      <form v-else ref="formulario" novalidate class="space-y-4" @submit.prevent="enviar">
        <p class="text-sm text-stone-700">
          {{ modoDemoHabilitado ? Demonstração. Use apenas dados sintéticos e um e-mail do domínio . : 'Informe seus dados institucionais para análise da coordenação.' }}
        </p>
        <div v-for="campo in campos" :key="campo.id">
          <label :for="campo.id" class="block text-sm font-semibold">{{ campo.rotulo }}</label>
          <input :id="campo.id" v-model="dados[campo.id]" :type="campo.tipo" :maxlength="campo.limite"
            required autocomplete="off" :aria-invalid="Boolean(erros[campo.id]?.length)"
            :aria-describedby="erros[campo.id]?.length ? campo.id + '-erro' : undefined"
            class="mt-1 w-full rounded border border-stone-400 p-2 text-sm">
          <p v-if="erros[campo.id]?.length" :id="campo.id + '-erro'" class="mt-1 text-sm text-paper-primary">
            {{ erros[campo.id]?.[0] }}
          </p>
        </div>
        <div>
          <label for="setor" class="block text-sm font-semibold">Setor</label>
          <select id="setor" v-model="dados.setorId" required
            :aria-invalid="Boolean(erros.setorId?.length)" :aria-describedby="erros.setorId?.length ? 'setor-erro' : undefined"
            class="mt-1 w-full rounded border border-stone-400 p-2 text-sm">
            <option disabled value="">Selecione o setor</option>
            <option v-for="setor in setores" :key="setor.id" :value="setor.id">{{ setor.nome }}</option>
          </select>
          <p v-if="erros.setorId?.length" id="setor-erro" class="mt-1 text-sm text-paper-primary">{{ erros.setorId[0] }}</p>
        </div>
        <p v-if="falha" role="alert" class="text-sm text-paper-primary">{{ falha }}</p>
        <Button type="submit">Enviar solicitação</Button>
      </form>
      <RouterLink to="/login" class="mt-5 inline-block text-sm font-semibold text-paper-primary underline">Voltar ao login</RouterLink>
    </Card>
  </section>
</template>
