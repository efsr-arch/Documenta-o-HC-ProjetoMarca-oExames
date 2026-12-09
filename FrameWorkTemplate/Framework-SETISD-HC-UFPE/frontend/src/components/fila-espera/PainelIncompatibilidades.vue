<template>
  <div class="painel-incompatibilidades">
    <!-- Barra de filtros e criação -->
    <div class="topo-filtros">
      <form class="filtros" @submit.prevent>
        <label class="busca">
          <span class="sr-only">Buscar regra de incompatibilidade</span>
          <MagnifyingGlassIcon class="icone-busca" aria-hidden="true" />
          <input v-model="filtros.busca" type="search" placeholder="Buscar por regra, exame ou condição" />
        </label>
        <label class="filtro">
          <span class="sr-only">Tipo de regra</span>
          <select v-model="filtros.tipo">
            <option value="">Todos os tipos</option>
            <option value="exame_exame">Entre exames</option>
            <option value="condicao_clinica">Condição clínica</option>
            <option value="recurso_grade">Requisito de grade</option>
          </select>
        </label>
        <label class="filtro">
          <span class="sr-only">Severidade</span>
          <select v-model="filtros.severidade">
            <option value="">Severidade</option>
            <option value="bloqueante">Bloqueante</option>
            <option value="alerta">Alerta</option>
          </select>
        </label>
        <label class="filtro">
          <span class="sr-only">Status da regra</span>
          <select v-model="filtros.ativa">
            <option value="">Status</option>
            <option value="ativa">Ativas</option>
            <option value="inativa">Inativas</option>
          </select>
        </label>
      </form>

      <button v-if="podeGerenciarRegras" type="button" class="acao primaria" @click="abrirNovaRegra">
        + Nova regra de incompatibilidade
      </button>
    </div>

    <div class="tabela" role="region" aria-label="Catálogo de regras de incompatibilidade">
      <table>
        <thead>
          <tr>
            <th scope="col">Regra e orientação</th>
            <th scope="col">Tipo</th>
            <th scope="col">Critério / Escopo</th>
            <th scope="col">Severidade</th>
            <th scope="col">Solicitações afetadas</th>
            <th scope="col">Status</th>
            <th scope="col">Ações</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="regra in regrasFiltradas" :key="regra.id">
            <td class="td-desc">
              <strong>{{ regra.titulo }}</strong>
              <p>{{ regra.descricao }}</p>
            </td>
            <td>
              <span class="chip-tipo">{{ rotuloTipo(regra.tipo) }}</span>
            </td>
            <td class="td-criterio">
              <template v-if="regra.tipo === 'exame_exame'">
                {{ regra.exameOrigem }} × {{ regra.exameConflitante }}
                <span class="sub">Intervalo mín.: {{ regra.intervaloMinimoDias ?? 0 }} dia(s)</span>
              </template>
              <template v-else-if="regra.tipo === 'condicao_clinica'">
                {{ regra.exameOrigem === '*' ? 'Todos os exames' : regra.exameOrigem }}
                <span class="sub">Condição: {{ regra.condicaoClinica }}</span>
              </template>
              <template v-else>
                {{ regra.exameOrigem === '*' ? 'Qualquer grade' : regra.exameOrigem }}
                <span class="sub">Exige {{ regra.recursoExigido === 'sedacao' ? 'suporte à sedação' : 'contraste habilitado' }}</span>
              </template>
            </td>
            <td>
              <span class="badge-sev" :class="regra.severidade">
                {{ regra.severidade === 'bloqueante' ? 'Bloqueante' : 'Alerta' }}
              </span>
            </td>
            <td>
              <strong>{{ contarImpactadas(regra.id) }}</strong> na fila
            </td>
            <td>
              <span class="badge-ativa" :class="regra.ativa ? 'ativa' : 'inativa'">
                {{ regra.ativa ? 'Ativa' : 'Inativa' }}
              </span>
            </td>
            <td class="td-acoes">
              <template v-if="podeGerenciarRegras">
                <button type="button" class="acao" @click="alternarStatus(regra)">
                  {{ regra.ativa ? 'Desativar' : 'Ativar' }}
                </button>

                <button type="button" class="acao" @click="abrirEdicaoRegra(regra)">
                  Editar
                </button>
              </template>

              <span v-else>Somente consulta</span>
            </td>
          </tr>
          <tr v-if="!regrasFiltradas.length">
            <td colspan="7" class="vazio">
              <strong>Nenhuma regra encontrada</strong>
              <p>Ajuste os filtros ou cadastre uma nova regra de incompatibilidade.</p>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Modal: Nova / Editar Regra -->
    <Modal :show="modalAberto" @close="modalAberto = false">
      <template #header>{{ editandoId ? 'Editar regra de incompatibilidade' : 'Nova regra de incompatibilidade'
      }}</template>
      <form id="form-regra" class="space-y-3" @submit.prevent="salvar">
        <div>
          <label class="campo-rotulo" for="regra-titulo">Título da regra</label>
          <input id="regra-titulo" v-model="form.titulo" class="campo" type="text" required
            placeholder="Ex: Contraste iodado em gestantes" />
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="campo-rotulo" for="regra-tipo">Tipo</label>
            <select id="regra-tipo" v-model="form.tipo" class="campo">
              <option value="condicao_clinica">Condição clínica</option>
              <option value="exame_exame">Conflito entre exames</option>
              <option value="recurso_grade">Requisito de grade</option>
            </select>
          </div>
          <div>
            <label class="campo-rotulo" for="regra-severidade">Severidade</label>
            <select id="regra-severidade" v-model="form.severidade" class="campo">
              <option value="bloqueante">Bloqueante (impede encaminhamento)</option>
              <option value="alerta">Alerta (exige parecer/justificativa)</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="campo-rotulo" for="regra-origem">Exame de origem</label>
            <select id="regra-origem" v-model="form.exameOrigem" class="campo">
              <option v-if="form.tipo !== 'exame_exame'" value="*">Todos os exames (*)</option>
              <option v-for="ex in examesDisponiveis" :key="ex" :value="ex">{{ ex }}</option>
            </select>
          </div>

          <div v-if="form.tipo === 'exame_exame'">
            <label class="campo-rotulo" for="regra-conflito">Exame conflitante</label>
            <select id="regra-conflito" v-model="form.exameConflitante" class="campo">
              <option v-for="ex in examesDisponiveis" :key="ex" :value="ex">{{ ex }}</option>
            </select>
          </div>

          <div v-else-if="form.tipo === 'condicao_clinica'">
            <label class="campo-rotulo" for="regra-condicao">Condição clínica</label>
            <input id="regra-condicao" v-model="form.condicaoClinica" list="lista-condicoes-clinicas" class="campo"
              type="text" placeholder="Selecione ou digite a condição" />
            <datalist id="lista-condicoes-clinicas">
              <option v-for="c in condicoesClinicasPadrao" :key="c" :value="c" />
            </datalist>
          </div>

          <div v-else>
            <label class="campo-rotulo" for="regra-recurso">Recurso exigido da grade</label>
            <select id="regra-recurso" v-model="form.recursoExigido" class="campo">
              <option value="sedacao">Suporte à sedação</option>
              <option value="contraste">Habilitação para contraste</option>
            </select>
          </div>
        </div>

        <div v-if="form.tipo === 'exame_exame'" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="campo-rotulo" for="regra-intervalo">Intervalo mínimo (dias)</label>
            <input id="regra-intervalo" v-model.number="form.intervaloMinimoDias" class="campo" type="number" min="0" />
          </div>
        </div>

        <div v-if="form.tipo === 'recurso_grade'">
          <label class="campo-rotulo" for="regra-cond-rec">Condição sinalizada que exige o recurso</label>
          <input id="regra-cond-rec" v-model="form.condicaoClinica" list="lista-condicoes-clinicas" class="campo"
            type="text" placeholder="Ex: Necessita sedação" />
        </div>

        <div>
          <label class="campo-rotulo" for="regra-desc">Descrição técnica</label>
          <textarea id="regra-desc" v-model="form.descricao" class="campo area" rows="2" required />
        </div>

        <div>
          <label class="campo-rotulo" for="regra-orient">Orientação / conduta recomendada</label>
          <textarea id="regra-orient" v-model="form.orientacao" class="campo area" rows="2" required />
        </div>

        <p v-if="erroModal" role="alert" class="text-xs font-bold text-[#8f252b]">{{ erroModal }}</p>
      </form>
      <template #footer>
        <button type="button" class="acao" @click="modalAberto = false">Cancelar</button>
        <button type="submit" form="form-regra" class="acao primaria">Salvar regra</button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { MagnifyingGlassIcon } from '@heroicons/vue/24/outline';
import { useToast } from 'vue-toastification';
import Modal from '../Modal.vue';
import { condicoesClinicasPadrao } from '../../data/gestaoVagas';
import { normalizarTexto } from '../../services/gestaoVagasService';
import { useFilasAutorizadas } from '../../stores/filasAutorizadas';
import { useAuthStore } from '../../stores/auth';
import type {
  RegraIncompatibilidade,
  SeveridadeIncompatibilidade,
  TipoRegraIncompatibilidade,
} from '../../types/gestaoVagas';

const filas = useFilasAutorizadas();
const auth = useAuthStore();
const gestao = computed(() => filas.gestaoVagas);
const toast = useToast();

const podeGerenciarRegras = computed(() =>
  auth.pode('coordenacao.acessar'),
);

const filtros = reactive({
  busca: '',
  tipo: '',
  severidade: '',
  ativa: '',
});

const examesDisponiveis = computed(() =>
  [...new Set(gestao.value.grades.map(g => g.exame))].sort(),
);

const regrasFiltradas = computed(() => {
  const termo = normalizarTexto(filtros.busca);
  return gestao.value.regras.filter(regra => {
    if (termo) {
      const alvo = normalizarTexto(
        [regra.titulo, regra.descricao, regra.exameOrigem, regra.exameConflitante ?? '', regra.condicaoClinica ?? ''].join(' '),
      );
      if (!alvo.includes(termo)) return false;
    }
    if (filtros.tipo && regra.tipo !== filtros.tipo) return false;
    if (filtros.severidade && regra.severidade !== filtros.severidade) return false;
    if (filtros.ativa === 'ativa' && !regra.ativa) return false;
    if (filtros.ativa === 'inativa' && regra.ativa) return false;
    return true;
  });
});

const todasSolicitacoes = computed(() => [...filas.espera, ...filas.marcacao]);

const ocorrenciasPorRegra = computed(() => {
  const mapa = new Map<string, number>();
  for (const item of todasSolicitacoes.value) {
    const analise = gestao.value.analisarSolicitacao(item, todasSolicitacoes.value);
    for (const occ of analise.incompatibilidades) {
      if (!occ.resolvida) {
        mapa.set(occ.regraId, (mapa.get(occ.regraId) ?? 0) + 1);
      }
    }
  }
  return mapa;
});

function contarImpactadas(regraId: string): number {
  return ocorrenciasPorRegra.value.get(regraId) ?? 0;
}

function rotuloTipo(tipo: TipoRegraIncompatibilidade): string {
  if (tipo === 'exame_exame') return 'Entre exames';
  if (tipo === 'condicao_clinica') return 'Condição clínica';
  return 'Requisito de grade';
}

function alternarStatus(regra: RegraIncompatibilidade): void {
  if (!podeGerenciarRegras.value) {
    toast.error('Apenas a coordenação pode alterar regras.');
    return;
  }

  const resultado = gestao.value.alternarRegra(
    regra.id,
    auth.sessaoSigex!.identidadeId,
  );

  if (!resultado) {
    toast.error('Não foi possível alterar a regra.');
    return;
  }

  toast.success(
    `Regra "${regra.titulo}" ${regra.ativa ? 'ativada' : 'desativada'}.`
  );
}

const modalAberto = ref(false);
const editandoId = ref<string | null>(null);
const erroModal = ref('');
const form = reactive<{
  titulo: string;
  tipo: TipoRegraIncompatibilidade;
  exameOrigem: string;
  exameConflitante: string;
  condicaoClinica: string;
  recursoExigido: 'contraste' | 'sedacao';
  intervaloMinimoDias: number;
  severidade: SeveridadeIncompatibilidade;
  ativa: boolean;
  descricao: string;
  orientacao: string;
}>({
  titulo: '',
  tipo: 'condicao_clinica',
  exameOrigem: 'Tomografia',
  exameConflitante: 'Ressonância',
  condicaoClinica: '',
  recursoExigido: 'sedacao',
  intervaloMinimoDias: 3,
  severidade: 'alerta',
  ativa: true,
  descricao: '',
  orientacao: '',
});

function abrirNovaRegra(): void {
  if (!podeGerenciarRegras.value) {
    toast.error('Apenas a coordenação pode gerenciar regras.');
    return;
  }
  editandoId.value = null;
  erroModal.value = '';
  Object.assign(form, {
    titulo: '',
    tipo: 'condicao_clinica' as TipoRegraIncompatibilidade,
    exameOrigem: examesDisponiveis.value[0] ?? 'Tomografia',
    exameConflitante: examesDisponiveis.value[1] ?? 'Ressonância',
    condicaoClinica: '',
    recursoExigido: 'sedacao' as const,
    intervaloMinimoDias: 3,
    severidade: 'alerta' as SeveridadeIncompatibilidade,
    ativa: true,
    descricao: '',
    orientacao: '',
  });
  modalAberto.value = true;
}

function abrirEdicaoRegra(regra: RegraIncompatibilidade): void {
  if (!podeGerenciarRegras.value) {
    toast.error('Apenas a coordenação pode gerenciar regras.');
    return;
  }
  editandoId.value = regra.id;
  erroModal.value = '';
  Object.assign(form, {
    titulo: regra.titulo,
    tipo: regra.tipo,
    exameOrigem: regra.exameOrigem,
    exameConflitante: regra.exameConflitante ?? 'Ressonância',
    condicaoClinica: regra.condicaoClinica ?? '',
    recursoExigido: regra.recursoExigido ?? 'sedacao',
    intervaloMinimoDias: regra.intervaloMinimoDias ?? 3,
    severidade: regra.severidade,
    ativa: regra.ativa,
    descricao: regra.descricao,
    orientacao: regra.orientacao,
  });
  modalAberto.value = true;
}

function salvar(): void {
  if (!podeGerenciarRegras.value) {
    toast.error('Apenas a coordenação pode gerenciar regras.');
    return;
  }
  erroModal.value = '';
  if (form.tipo === 'exame_exame' && form.exameOrigem === '*') {
    erroModal.value = 'Selecione um exame específico de origem para regras entre exames.';
    return;
  }
  if (form.tipo === 'condicao_clinica' && !form.condicaoClinica.trim()) {
    erroModal.value = 'Informe a condição clínica avaliada pela regra.';
    return;
  }
  if (form.tipo === 'recurso_grade' && !form.condicaoClinica.trim()) {
    erroModal.value = 'Informe a condição que exige o recurso da grade.';
    return;
  }

  const res = gestao.value.salvarRegra({
    id: editandoId.value ?? undefined,
    titulo: form.titulo,
    tipo: form.tipo,
    exameOrigem: form.exameOrigem,
    exameConflitante: form.tipo === 'exame_exame' ? form.exameConflitante : undefined,
    condicaoClinica: form.tipo !== 'exame_exame' ? form.condicaoClinica.trim() : undefined,
    recursoExigido: form.tipo === 'recurso_grade' ? form.recursoExigido : undefined,
    intervaloMinimoDias: form.tipo === 'exame_exame' ? form.intervaloMinimoDias : undefined,
    severidade: form.severidade,
    ativa: form.ativa,
    descricao: form.descricao,
    orientacao: form.orientacao,
  }, auth.sessaoSigex!.identidadeId);

  if (!res.ok) {
    erroModal.value = res.erro ?? 'Não foi possível salvar a regra.';
    return;
  }
  toast.success(editandoId.value ? 'Regra de incompatibilidade atualizada.' : 'Nova regra de incompatibilidade cadastrada.');
  modalAberto.value = false;
}
watch(
  () => auth.sessaoSigex,
  () => {
    modalAberto.value = false;
    editandoId.value = null;
    erroModal.value = '';
  },
  { flush: 'sync' },
);
</script>

<style scoped>
.painel-incompatibilidades {
  display: grid;
  gap: 16px;
}

.topo-filtros {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 12px;
}

.filtros {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  flex: 1 1 540px;
}

.busca {
  position: relative;
  flex: 2 1 220px;
}

.icone-busca {
  position: absolute;
  top: 14px;
  left: 12px;
  width: 12px;
  height: 12px;
  color: #8a7c75;
  pointer-events: none;
}

.filtro {
  flex: 1 1 130px;
  min-width: 0;
}

input,
select,
textarea {
  width: 100%;
  height: 40px;
  border: 1px solid #dfd0c4;
  border-radius: 9px;
  background: #fffdfc;
  padding: 0 12px;
  color: #514843;
  font-size: 12px;
}

.busca input {
  padding-left: 30px;
}

.tabela {
  overflow-x: auto;
  border: 1px solid #e8d6c6;
  border-radius: 10px;
}

table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}

th {
  padding: 10px 12px;
  background: #f5e8db;
  border-bottom: 1px solid #ebd4c3;
  color: #593d37;
  font-size: 11px;
  white-space: nowrap;
}

td {
  padding: 12px;
  border-bottom: 1px solid #eee2d7;
  color: #403533;
  font-size: 12px;
  vertical-align: top;
}

tbody tr:last-child td {
  border-bottom: 0;
}

tbody tr:hover {
  background: #fcf7f0;
}

.td-desc {
  min-width: 240px;
  max-width: 340px;
}

.td-desc strong {
  display: block;
  color: #3b1c1d;
}

.td-desc p {
  margin-top: 3px;
  font-size: 11px;
  color: #6f655f;
  line-height: 1.4;
}

.td-criterio {
  white-space: nowrap;
  font-weight: 700;
}

.td-criterio .sub {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  font-weight: 400;
  color: #796963;
}

.chip-tipo {
  display: inline-block;
  padding: 3px 8px;
  border-radius: 6px;
  background: #f5ebe2;
  color: #62463d;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.badge-sev {
  display: inline-block;
  padding: 4px 8px;
  border-radius: 7px;
  font-size: 10.5px;
  font-weight: 800;
  text-transform: uppercase;
  white-space: nowrap;
}

.badge-sev.bloqueante {
  background: #fce8ea;
  color: #9f222d;
}

.badge-sev.alerta {
  background: #ffeed6;
  color: #89511a;
}

.badge-ativa {
  display: inline-block;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 700;
}

.badge-ativa.ativa {
  background: #e0eee2;
  color: #2d6a4f;
}

.badge-ativa.inativa {
  background: #efedeb;
  color: #6f6a66;
}

.td-acoes {
  display: flex;
  gap: 6px;
  white-space: nowrap;
}

.acao {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 34px;
  padding: 6px 11px;
  border: 1px solid var(--color-paper-primary);
  border-radius: 9px;
  background: #fffdfc;
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.acao:hover:not(:disabled) {
  background: #f7e8df;
}

.acao.primaria {
  background: var(--color-paper-primary);
  border-color: var(--color-paper-primary);
  color: #fff;
  min-height: 40px;
}

.acao.primaria:hover:not(:disabled) {
  background: var(--color-paper-primary-hover);
}

.vazio {
  text-align: center;
  padding: 32px 16px;
}

.vazio p {
  margin-top: 6px;
  color: #796963;
}

.campo-rotulo {
  display: block;
  margin-bottom: 4px;
  font-size: 12px;
  font-weight: 700;
  color: #62463d;
}

.campo {
  width: 100%;
  height: 38px;
  border: 1px solid #ded5ce;
  border-radius: 8px;
  background: #fff;
  padding: 0 11px;
  font-size: 12.5px;
  color: #514843;
}

.campo.area {
  height: auto;
  padding: 8px 11px;
  resize: vertical;
}
</style>
