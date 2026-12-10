<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import { identidadesDemo } from '../data/acessoSigexDemo';
import type { PreparoExame } from '../data/catalogoPreparos';
import { rotulosAcaoPreparo, rotulosSituacao, type AcaoPreparo, type SituacaoCatalogo, type VersaoPreparo } from '../domain/catalogoConfiguravel';
import { copiarPreparo, formatarPreparo } from '../services/preparoExames';
import { modoDemoHabilitado } from '../stores/acessoSigexDemo';
import { useAuthStore } from '../stores/auth';
import { useCatalogoConfiguravel } from '../stores/catalogoConfiguravel';
import { configuracaoService } from '../services/configuracaoService';

const auth = useAuthStore();
const catalogo = useCatalogoConfiguravel();
const busca = ref('');
const situacao = ref<SituacaoCatalogo | ''>('');
const chave = ref('');
const revisaoEdicao = ref(1);
const mensagem = ref('');
const erro = ref('');
const erroCadastro = ref('');
const sucessoCadastro = ref('');
const novoExame = reactive({ sistema: 'AGHU' as 'AGHU' | 'local', codigo: '', nomeExame: '', contexto: '' });
const erroCopia = ref(false);
const textoManual = ref<HTMLTextAreaElement>();
const motivoOperacao = ref('');
const operacao = ref<{ acao: AcaoPreparo; versao: VersaoPreparo; revisao: number } | null>(null);
const campos = reactive({
  tipo: 'instrucoes' as VersaoPreparo['tipo'], texto: '', recomendacoes: '', fonte: '', motivo: '',
});
const opcoes = ['vigente', 'rascunho', 'aguardando', 'autorizada', 'desativada', 'sem_preparo'] as const;
const listaApi = ref<any[]>([]);
const detalheApi = ref<any>(null);
const usarApi = computed(() => auth.sessaoSigex?.modo === 'institucional');
const setorId = computed(() => auth.sessaoSigex?.setorId ?? '');
async function carregarLista(){ if(!usarApi.value||!setorId.value) return; listaApi.value = (await configuracaoService.listarPreparos({setor_id:setorId.value,busca:busca.value||undefined,situacao:situacao.value||undefined})).itens ?? []; }
async function carregarDetalhe(){ if(!usarApi.value||!setorId.value||!chave.value){ detalheApi.value=null; return;} detalheApi.value = await configuracaoService.detalharPreparo({setor_id:setorId.value,chave:chave.value}); }
watch([busca,situacao,() => auth.sessaoSigex], () => { void carregarLista(); if(chave.value) void carregarDetalhe(); }, {immediate:true});
const lista = computed(() => usarApi.value ? listaApi.value : catalogo.buscar({ busca: busca.value, situacao: situacao.value || undefined }));
const detalhe = computed(() => usarApi.value ? detalheApi.value : catalogo.detalhar(chave.value));
const ultima = computed(() => detalhe.value?.versoes.at(-1));
const vigente = computed(() => detalhe.value?.versoes.find(versao => versao.estado === 'vigente'));
const horario = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Recife' });
const nomeAutora = (id?: string | null) =>
  id ? identidadesDemo.find(item => item.id === id)?.nome ?? id : 'Semente F03';
const validacao = (versao: VersaoPreparo) => {
  if (versao.autoraId === null) return 'Semente demonstrativa F03';
  if (versao.autorizadaPor) return 'Autorização sintética · ' + nomeAutora(versao.autorizadaPor);
  return 'Sem autorização sintética';
};
const modeloPrevia = computed<PreparoExame | undefined>(() => detalhe.value && campos.texto.trim() ? ({
  ...detalhe.value.exame, tipo: campos.tipo, instrucoes: campos.texto, recomendacoes: campos.recomendacoes,
  fonte: campos.fonte, validacao: 'demonstrativo',
}) : undefined);
const previa = computed(() => modeloPrevia.value ? formatarPreparo(modeloPrevia.value) : '');

watch(() => auth.sessaoSigex, () => {
  chave.value = '';
  operacao.value = null;
  mensagem.value = '';
  erro.value = '';
});

async function abrir(exame: string): Promise<void> {
  chave.value = exame;
  if (!detalhe.value) return;
  const versao = ultima.value;
  revisaoEdicao.value = detalhe.value.revisao;
  Object.assign(campos, {
    tipo: versao?.tipo ?? 'instrucoes', texto: versao?.instrucoes ?? '',
    recomendacoes: versao?.recomendacoes ?? '', fonte: versao?.fonte ?? '', motivo: '',
  });
  operacao.value = null;
  mensagem.value = '';
  erro.value = '';
  erroCopia.value = false;
  await nextTick();
  document.getElementById('titulo-editor-preparo')?.focus();
}

async function testarCopia(): Promise<void> {
  if (!modeloPrevia.value || !auth.pode('preparo.configurar')) return;
  erroCopia.value = false;
  try {
    await copiarPreparo(modeloPrevia.value, navigator.clipboard);
    mensagem.value = 'Prévia copiada.';
  } catch {
    mensagem.value = '';
    erroCopia.value = true;
    await nextTick();
    textoManual.value?.focus();
    textoManual.value?.select();
  }
}

function salvar(): void {
  if (!detalhe.value) return;
  erro.value = '';
  mensagem.value = '';
  try {
    catalogo.salvarRascunho({
      ...campos, chave: chave.value, setorId: detalhe.value.setorId, revisao: revisaoEdicao.value,
    });
    revisaoEdicao.value = detalhe.value.revisao;
    operacao.value = null;
    campos.motivo = '';
    mensagem.value = 'Rascunho salvo.';
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível salvar o rascunho.';
  }
}

function cadastrarExame(): void {
  erroCadastro.value = '';
  sucessoCadastro.value = '';
  try {
    const chaveNova = catalogo.cadastrarExame({ ...novoExame, contexto: novoExame.contexto || undefined });
    novoExame.codigo = '';
    novoExame.nomeExame = '';
    novoExame.contexto = '';
    chave.value = chaveNova;
    sucessoCadastro.value = 'Exame cadastrado. Associe uma mensagem de preparo fornecida pela equipe autorizada.';
  } catch (falha) {
    erroCadastro.value = falha instanceof Error ? falha.message : 'Não foi possível cadastrar o exame.';
  }
}

async function revisar(acao: AcaoPreparo, versao: VersaoPreparo): Promise<void> {
  if (!detalhe.value) return;
  operacao.value = { acao, versao, revisao: detalhe.value.revisao };
  motivoOperacao.value = '';
  mensagem.value = '';
  erro.value = '';
  await nextTick();
  document.getElementById('titulo-operacao-preparo')?.focus();
}

async function confirmar(): Promise<void> {
  if (!operacao.value || !detalhe.value) return;
  const acao = operacao.value.acao;
  erro.value = '';
  try {
    if (usarApi.value) {
      await configuracaoService.comando({ acao, versao_id: operacao.value.versao.id, revisao: operacao.value.revisao, chave: chave.value, setor_id: detalhe.value.setorId, motivo: motivoOperacao.value });
      await carregarLista(); await carregarDetalhe();
    } else {
      catalogo.transicionar({ acao, versaoId: operacao.value.versao.id, revisao: operacao.value.revisao, chave: chave.value, setorId: detalhe.value.setorId, motivo: motivoOperacao.value });
      revisaoEdicao.value = detalhe.value.revisao;
    }
    operacao.value = null;
    mensagem.value = { solicitar_validacao: 'Versão encaminhada para validação sintética.', autorizar_sinteticamente: 'Autorização sintética registrada.', publicar: 'Versão publicada.', desativar: 'Preparo desativado.' }[acao];
    await nextTick();
    document.getElementById('resultado-preparo')?.focus();
  } catch (falha) {
    erro.value = falha instanceof Error ? falha.message : 'Não foi possível confirmar a operação.';
  }
}
</script>

<template>
  <section class="min-w-0 space-y-5" aria-labelledby="titulo-preparos">
    <header class="space-y-2">
      <RouterLink v-if="modoDemoHabilitado" :to="{ name: 'Coordenação' }" class="text-sm font-semibold text-paper-primary underline">Voltar à Coordenação</RouterLink>
      <h1 id="titulo-preparos" class="text-2xl font-bold text-paper-text">Preparos dos exames</h1>
    </header>
    <p v-if="!modoDemoHabilitado" role="status" class="rounded-lg bg-white p-4 text-sm text-stone-700">
      A configuração institucional de preparos está indisponível no SIGEx-HC.
    </p>
    <template v-else>
      <Card>
        <form class="space-y-3" @submit.prevent="cadastrarExame">
          <h2 class="text-lg font-bold">Cadastrar tipo de exame</h2>
          <p class="text-sm">Informe a origem, o código e o contexto exatos. Nenhuma associação é feita pelo nome.</p>
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="text-sm font-semibold">Origem
              <select v-model="novoExame.sistema" class="mt-1 w-full rounded border border-stone-400 p-2"><option value="AGHU">AGHU</option><option value="local">Local</option></select>
            </label>
            <label class="text-sm font-semibold">Código<input v-model="novoExame.codigo" required maxlength="80" class="mt-1 w-full rounded border border-stone-400 p-2"></label>
            <label class="text-sm font-semibold">Nome do exame<input v-model="novoExame.nomeExame" required maxlength="240" class="mt-1 w-full rounded border border-stone-400 p-2"></label>
            <label class="text-sm font-semibold">Contexto (opcional)<input v-model="novoExame.contexto" maxlength="160" class="mt-1 w-full rounded border border-stone-400 p-2"></label>
          </div>
          <p v-if="erroCadastro" role="alert">{{ erroCadastro }}</p><p v-if="sucessoCadastro" role="status">{{ sucessoCadastro }}</p>
          <Button type="submit">Cadastrar exame</Button>
        </form>
      </Card>
      <Card>
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="min-w-0">
            <label for="busca-preparos" class="block text-sm font-semibold">Buscar por código ou nome</label>
            <input id="busca-preparos" v-model="busca" type="search" class="mt-1 w-full rounded border border-stone-400 p-2">
          </div>
          <div class="min-w-0">
            <label for="situacao-preparo" class="block text-sm font-semibold">Situação do preparo</label>
            <select id="situacao-preparo" v-model="situacao" class="mt-1 w-full rounded border border-stone-400 p-2">
              <option value="">Todas</option>
              <option v-for="opcao in opcoes" :key="opcao" :value="opcao">{{ rotulosSituacao[opcao] }}</option>
            </select>
          </div>
        </div>
      </Card>
      <p v-if="!lista.length" class="rounded-lg bg-white p-4 text-sm">Nenhum exame corresponde aos filtros.</p>
      <ul v-else class="grid gap-3 lg:grid-cols-2">
        <li v-for="exame in lista" :key="exame.chave" class="min-w-0">
          <Card>
            <h2 class="text-lg font-bold break-words">{{ exame.nomeExame }}</h2>
            <p class="text-sm text-stone-700">{{ exame.sistema }} · {{ exame.codigo }}<span v-if="exame.contexto"> · {{ exame.contexto }}</span></p>
            <p class="text-xs text-stone-600">{{ exame.cadastro === 'importacao_confirmada' ? 'Identificado em importação confirmada' : exame.cadastro === 'manual' ? 'Cadastro manual' : 'Catálogo sintético inicial' }}</p>
            <p class="mt-2 text-sm font-semibold">{{ exame.vigente ? 'Versão ' + exame.vigente.numero + ' vigente' : exame.ultima ? 'Sem preparo vigente' : 'Sem preparo cadastrado' }}</p>
            <p v-if="exame.ultima && exame.situacao !== 'vigente'" class="text-sm">Versão {{ exame.ultima.numero }} · {{ rotulosSituacao[exame.situacao] }}</p>
            <Button type="button" class="mt-3" :aria-label="'Configurar ' + exame.codigo" @click="abrir(exame.chave)">Configurar</Button>
          </Card>
        </li>
      </ul>

      <Card v-if="detalhe">
        <section class="min-w-0 space-y-4" aria-labelledby="titulo-editor-preparo">
          <h2 id="titulo-editor-preparo" tabindex="-1" class="text-xl font-bold">{{ detalhe.exame.nomeExame }}</h2>
          <p class="text-sm">{{ detalhe.exame.sistema }} · {{ detalhe.exame.codigo }}<span v-if="detalhe.exame.contexto"> · {{ detalhe.exame.contexto }}</span></p>
          <p class="text-sm text-paper-primary font-semibold">Use somente texto sintético. Nenhuma autorização nesta tela corresponde à validação clínica institucional.</p>
          <p v-if="mensagem" id="resultado-preparo" role="status" tabindex="-1" class="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{{ mensagem }}</p>

          <form class="space-y-4" novalidate @submit.prevent="salvar">
            <div>
              <label for="tipo-preparo" class="block text-sm font-semibold">Tipo de mensagem</label>
              <select id="tipo-preparo" v-model="campos.tipo" class="mt-1 w-full rounded border border-stone-400 p-2">
                <option value="instrucoes">Mensagem de preparo</option>
                <option value="sem_preparo_explicito">Declaração sintética de ausência de necessidade</option>
              </select>
            </div>
            <div>
              <label for="texto-preparo" class="block text-sm font-semibold">Mensagem de preparo</label>
              <textarea id="texto-preparo" v-model="campos.texto" rows="5" maxlength="12000" required class="mt-1 w-full rounded border border-stone-400 p-2"></textarea>
            </div>
            <div>
              <label for="recomendacoes-preparo" class="block text-sm font-semibold">Recomendações (opcional)</label>
              <textarea id="recomendacoes-preparo" v-model="campos.recomendacoes" rows="2" maxlength="6000" class="mt-1 w-full rounded border border-stone-400 p-2"></textarea>
            </div>
            <div class="grid gap-4 sm:grid-cols-2">
              <div>
                <label for="fonte-preparo" class="block text-sm font-semibold">Fonte da orientação</label>
                <input id="fonte-preparo" v-model="campos.fonte" maxlength="240" required class="mt-1 w-full rounded border border-stone-400 p-2">
              </div>
              <div>
                <label for="motivo-preparo" class="block text-sm font-semibold">Motivo da alteração</label>
                <input id="motivo-preparo" v-model="campos.motivo" maxlength="300" required class="mt-1 w-full rounded border border-stone-400 p-2">
              </div>
            </div>
            <div class="space-y-2 rounded-lg border border-stone-200 bg-stone-50 p-3">
              <h3 class="text-sm font-bold">Prévia da mensagem</h3>
              <pre v-if="previa" aria-label="Prévia da mensagem" class="whitespace-pre-wrap [overflow-wrap:anywhere] font-sans text-sm">{{ previa }}</pre>
              <p v-else class="text-sm">Informe uma mensagem para visualizar a prévia.</p>
              <Button type="button" variant="secondary" :disabled="!previa" @click="testarCopia">Testar cópia</Button>
              <div v-if="erroCopia">
                <p role="alert" class="text-sm text-paper-primary">A área de transferência está indisponível. Copie o texto manualmente.</p>
                <textarea ref="textoManual" aria-label="Prévia para copiar manualmente" :value="previa" readonly rows="4" class="w-full rounded border border-stone-400 p-2"></textarea>
              </div>
            </div>
            <Button type="submit">Salvar rascunho</Button>
            <p class="text-sm text-stone-700">A nova versão ficará em rascunho, com validação sintética pendente.</p>
          </form>

          <section v-if="ultima" class="space-y-2 border-t border-stone-200 pt-4" aria-label="Publicação e vigência">
            <p class="text-sm font-semibold">Versão {{ ultima.numero }} · {{ rotulosSituacao[ultima.estado] }} · {{ validacao(ultima) }}</p>
            <div class="flex flex-wrap gap-2">
              <Button v-if="ultima.estado === 'rascunho'" type="button" @click="revisar('solicitar_validacao', ultima)">Enviar para validação</Button>
              <Button v-if="ultima.estado === 'aguardando'" type="button" @click="revisar('autorizar_sinteticamente', ultima)">Aplicar autorização sintética</Button>
              <Button v-if="ultima.estado === 'autorizada'" type="button" @click="revisar('publicar', ultima)">Publicar versão</Button>
              <Button v-if="vigente" type="button" variant="secondary" @click="revisar('desativar', vigente)">Desativar preparo</Button>
            </div>
          </section>
          <form v-if="operacao" class="space-y-3 rounded-lg border border-stone-200 bg-stone-50 p-3" novalidate @submit.prevent="confirmar">
            <h3 id="titulo-operacao-preparo" tabindex="-1" class="font-bold">{{ rotulosAcaoPreparo[operacao.acao] }}</h3>
            <p v-if="operacao.acao === 'desativar'" class="text-sm">O exame ficará sem preparo vigente. O histórico será preservado.</p>
            <div v-if="operacao.acao === 'publicar' || operacao.acao === 'autorizar_sinteticamente'" class="space-y-2 text-sm">
              <p>Versão {{ operacao.versao.numero }} · Fonte · {{ operacao.versao.fonte }}</p>
              <pre class="whitespace-pre-wrap [overflow-wrap:anywhere] font-sans">{{ formatarPreparo(operacao.versao) }}</pre>
            </div>
            <label for="motivo-operacao-preparo" class="block text-sm font-semibold">Motivo da operação</label>
            <input id="motivo-operacao-preparo" v-model="motivoOperacao" maxlength="300" required class="w-full rounded border border-stone-400 p-2">
            <div class="flex flex-wrap gap-2">
              <Button type="submit">Confirmar operação</Button>
              <Button type="button" variant="secondary" @click="operacao = null; erro = ''">Cancelar</Button>
            </div>
          </form>
          <p v-if="erro" role="alert" class="text-sm font-semibold text-paper-primary">{{ erro }}</p>

          <details v-if="detalhe.versoes.length" class="space-y-3 border-t border-stone-200 pt-4">
            <summary class="cursor-pointer font-semibold">Histórico de versões</summary>
            <article v-for="versao in detalhe.versoes.slice().reverse()" :key="versao.id" class="min-w-0 space-y-2 rounded border border-stone-200 p-3 text-sm">
              <h3 class="font-bold">Versão {{ versao.numero }} · {{ rotulosSituacao[versao.estado] }}</h3>
              <p class="break-words">Autora · {{ nomeAutora(versao.autoraId) }} · Fonte · {{ versao.fonte }}</p>
              <p>{{ validacao(versao) }}</p>
              <p v-if="versao.alteradoEm">
                Última alteração · {{ nomeAutora(versao.alteradoPor) }} ·
                <time :datetime="versao.alteradoEm">{{ horario.format(new Date(versao.alteradoEm)) }}</time>
              </p>
              <p class="break-words">Motivo do cadastro · {{ versao.motivo }}</p>
              <pre class="whitespace-pre-wrap [overflow-wrap:anywhere] font-sans">{{ formatarPreparo(versao) }}</pre>
            </article>
            <ul v-if="detalhe.eventos.length" class="space-y-2 text-sm">
              <li v-for="evento in detalhe.eventos.slice().reverse()" :key="evento.id" class="break-words">
                {{ evento.acao === 'salvar_rascunho' ? 'Rascunho salvo' : rotulosAcaoPreparo[evento.acao] }} ·
                {{ nomeAutora(evento.atorId) }} · <time :datetime="evento.horario">{{ horario.format(new Date(evento.horario)) }}</time> · {{ evento.motivo }}
              </li>
            </ul>
          </details>
        </section>
      </Card>
    </template>
  </section>
</template>
