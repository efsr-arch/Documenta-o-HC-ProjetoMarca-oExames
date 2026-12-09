<template>
  <div class="painel-capacidade">
    <!-- Barra de resumo global -->
    <div class="resumo-barra">
      <div class="resumo-metricas">
        <div class="metrica">
          <span>Capacidade operacional</span>
          <strong>{{ gestao.resumoCapacidade.totalCapacidade }} vagas</strong>
        </div>
        <div class="metrica">
          <span>Ocupadas</span>
          <strong>{{ gestao.resumoCapacidade.totalOcupadas }}</strong>
        </div>
        <div class="metrica">
          <span>Bloqueadas</span>
          <strong>{{ gestao.resumoCapacidade.totalBloqueadas }}</strong>
        </div>
        <div class="metrica">
          <span>Disponíveis</span>
          <strong class="destaque-livre">{{ gestao.resumoCapacidade.totalDisponiveis }}</strong>
        </div>
        <div class="metrica">
          <span>Ocupação global</span>
          <strong>{{ gestao.resumoCapacidade.taxaOcupacaoGlobal }}%</strong>
        </div>
      </div>

      <button v-if="podeGerenciarVagas" type="button" class="acao primaria" @click="abrirNovaGrade">
        + Nova grade de exame
      </button>
    </div>

    <!-- Lista de Grades por Exame -->
    <div class="grid-grades">
      <article v-for="grade in gestao.gradesCalculadas" :key="grade.id" class="card-grade"
        :class="{ bloqueada: grade.bloqueada }">
        <header class="grade-cabecalho">
          <div>
            <h3>{{ grade.exame }}</h3>
            <p>{{ grade.equipamento }} · Turno {{ grade.turno }}</p>
          </div>
          <span class="badge-status" :class="classeStatus(grade.status)">{{ grade.status }}</span>
        </header>

        <div class="grade-numeros">
          <div><span>Base</span><strong>{{ grade.capacidadeBase }}</strong></div>
          <div><span>Extras</span><strong>+{{ grade.vagasExtras }}</strong></div>
          <div><span>Bloqueadas</span><strong>{{ grade.vagasBloqueadas }}</strong></div>
          <div><span>Ocupadas</span><strong>{{ grade.vagasOcupadas }}</strong></div>
          <div>
            <span>Livres</span>
            <strong :class="grade.vagasDisponiveis > 0 ? 'livre' : 'esgotado'">{{ grade.vagasDisponiveis }}</strong>
          </div>
        </div>

        <div class="barra-ocupacao">
          <div class="barra-topo">
            <span>Ocupação da grade</span>
            <strong>{{ grade.vagasOcupadas }}/{{ grade.capacidadeOperacional }} ({{ grade.taxaOcupacao }}%)</strong>
          </div>
          <div class="trilho" aria-hidden="true">
            <span :class="{
              critico: grade.taxaOcupacao >= gestao.parametros.alertaOcupacaoCriticaPct || grade.bloqueada,
              atencao: grade.taxaOcupacao >= 70 && grade.taxaOcupacao < gestao.parametros.alertaOcupacaoCriticaPct,
            }" :style="{ width: grade.taxaOcupacao + '%' }"></span>
          </div>
        </div>

        <div class="chips-recursos">
          <span class="chip" :class="{ ativo: grade.aceitaContraste }">
            {{ grade.aceitaContraste ? 'Com contraste' : 'Sem contraste' }}
          </span>
          <span class="chip" :class="{ ativo: grade.suporteSedacao }">
            {{ grade.suporteSedacao ? 'Com sedação' : 'Sem sedação' }}
          </span>
          <span class="atualizacao">Atualizada em {{ grade.ultimaAtualizacao }}</span>
        </div>

        <p v-if="grade.motivoBloqueio" class="motivo-bloqueio">
          <strong>Observação / bloqueio:</strong> {{ grade.motivoBloqueio }}
        </p>

        <footer v-if="podeGerenciarVagas" class="grade-acoes">
          <div class="ajuste-rapido">
            <button type="button" class="acao"
              :disabled="grade.vagasExtras === 0 || (!grade.bloqueada && grade.capacidadeOperacional <= grade.vagasOcupadas)"
              :aria-label="'Remover 1 vaga extra de ' + grade.exame" @click="ajustarExtra(grade.id, -1)">
              -1 extra
            </button>
            <button type="button" class="acao" :aria-label="'Adicionar 1 vaga extra em ' + grade.exame"
              @click="ajustarExtra(grade.id, 1)">
              +1 vaga extra
            </button>
          </div>
          <div class="acoes-direita">
            <button type="button" class="acao" @click="abrirEdicaoGrade(grade)">Editar</button>
            <button type="button" class="acao" :class="{ alerta: !grade.bloqueada }" @click="abrirBloqueio(grade)">
              {{ grade.bloqueada ? 'Reativar' : 'Bloquear' }}
            </button>
          </div>
        </footer>
      </article>
    </div>

    <!-- Parâmetros de gestão de vagas e capacidade -->
    <section v-if="podeGerenciarVagas" class="painel-parametros" aria-labelledby="titulo-parametros-vagas">
      <h3 id="titulo-parametros-vagas">
        Parâmetros de gestão
      </h3>

      <p class="parametros-descricao">
        Configurações operacionais do setor autenticado.
      </p>

      <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div>
          <label class="campo-rotulo" for="param-ocupacao">
            Limite de alerta de ocupação crítica (%)
          </label>

          <input id="param-ocupacao" :value="gestao.parametros.alertaOcupacaoCriticaPct" @change="alterarLimiteOcupacao"
            class="campo" type="number" min="50" max="100" step="1" />
        </div>

        <div>
          <label class="campo-rotulo" for="param-contraste">
            Intervalo padrão entre exames com contraste (dias)
          </label>

          <input id="param-contraste" :value="gestao.parametros.intervaloPadraoContrasteDias" class="campo"
            type="number" readonly />
        </div>
      </div>

      <label class="parametro-checkbox">
        <input :checked="gestao.parametros.bloquearEncaminhamentoSemVaga" type="checkbox" disabled />
        Bloquear encaminhamento quando não houver vaga disponível
      </label>

      <label class="parametro-checkbox">
        <input :checked="gestao.parametros.exigirJustificativaAlerta" type="checkbox" disabled />
        Exigir justificativa clínica no encaminhamento com alerta
      </label>

      <p class="parametros-descricao">
        Alterações nos critérios clínicos e bloqueios dependem
        de validação com a equipe responsável do HC-UFPE.
      </p>
    </section>

    <!-- Histórico recente de movimentações de vagas -->
    <section class="movimentacoes-secao" aria-labelledby="titulo-mov-vagas">
      <div class="mov-topo">
        <h3 id="titulo-mov-vagas">Registro de movimentações de vagas e capacidade</h3>
        <span>{{ gestao.movimentacoes.length }} registro(s) nesta sessão</span>
      </div>
      <div class="tabela-mov" role="region" aria-label="Movimentações de vagas e capacidade">
        <table>
          <thead>
            <tr>
              <th scope="col">Data e hora</th>
              <th scope="col">Exame</th>
              <th scope="col">Ação</th>
              <th scope="col">Detalhe</th>
              <th scope="col">Responsável</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="mov in gestao.movimentacoes.slice(0, 8)" :key="mov.id">
              <td>{{ mov.dataHora }}</td>
              <td><strong>{{ mov.exame }}</strong><span v-if="mov.protocolo"> · #{{ mov.protocolo }}</span></td>
              <td>{{ mov.acao }}</td>
              <td class="td-detalhe">{{ mov.detalhe }}</td>
              <td>{{ mov.responsavel }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Modal: Nova ou Editar Grade -->
    <Modal :show="modalGradeAberto" @close="modalGradeAberto = false">
      <template #header>{{ editandoGradeId ? 'Editar capacidade da grade' : 'Nova grade de exame' }}</template>
      <form id="form-grade" class="space-y-3" @submit.prevent="salvarGrade">
        <div>
          <label class="campo-rotulo" for="grade-exame">Exame / Modalidade</label>
          <input id="grade-exame" v-model="formGrade.exame" class="campo" type="text" required
            placeholder="Ex: Densitometria Óssea" />
        </div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label class="campo-rotulo" for="grade-equipamento">Equipamento / Sala</label>
            <input id="grade-equipamento" v-model="formGrade.equipamento" class="campo" type="text" required
              placeholder="Ex: Sala 06" />
          </div>
          <div>
            <label class="campo-rotulo" for="grade-turno">Turno</label>
            <select id="grade-turno" v-model="formGrade.turno" class="campo">
              <option value="Manhã">Manhã</option>
              <option value="Tarde">Tarde</option>
              <option value="Integral">Integral</option>
            </select>
          </div>
        </div>
        <div class="grid grid-cols-3 gap-3">
          <div>
            <label class="campo-rotulo" for="grade-base">Capacidade base</label>
            <input id="grade-base" v-model.number="formGrade.capacidadeBase" class="campo" type="number" min="0"
              required />
          </div>
          <div>
            <label class="campo-rotulo" for="grade-extras">Vagas extras</label>
            <input id="grade-extras" v-model.number="formGrade.vagasExtras" class="campo" type="number" min="0"
              required />
          </div>
          <div>
            <label class="campo-rotulo" for="grade-bloq">Bloqueadas</label>
            <input id="grade-bloq" v-model.number="formGrade.vagasBloqueadas" class="campo" type="number" min="0"
              required />
          </div>
        </div>
        <div class="flex flex-wrap gap-4 pt-1 text-xs font-semibold text-[#514843]">
          <label class="inline-flex items-center gap-2 cursor-pointer">
            <input v-model="formGrade.aceitaContraste" type="checkbox" />
            Grade habilitada para contraste
          </label>
          <label class="inline-flex items-center gap-2 cursor-pointer">
            <input v-model="formGrade.suporteSedacao" type="checkbox" />
            Suporte anestésico / sedação
          </label>
        </div>
        <p v-if="erroModalGrade" role="alert" class="text-xs font-bold text-[#8f252b]">{{ erroModalGrade }}</p>
      </form>
      <template #footer>
        <button type="button" class="acao" @click="modalGradeAberto = false">Cancelar</button>
        <button type="submit" form="form-grade" class="acao primaria">Salvar grade</button>
      </template>
    </Modal>

    <!-- Modal: Bloquear / Reativar Grade -->
    <Modal :show="modalBloqueioAberto" @close="modalBloqueioAberto = false">
      <template #header>{{ gradeAlvoBloqueio?.bloqueada ? 'Reativar grade' : 'Bloquear grade de exame' }}</template>
      <div v-if="gradeAlvoBloqueio" class="space-y-3 text-sm">
        <p v-if="gradeAlvoBloqueio.bloqueada">
          Deseja reativar a grade de <strong>{{ gradeAlvoBloqueio.exame }}</strong> ({{ gradeAlvoBloqueio.equipamento
          }})
          para voltar a receber encaminhamentos?
        </p>
        <template v-else>
          <p>
            Bloquear a grade de <strong>{{ gradeAlvoBloqueio.exame }}</strong> impedirá novos encaminhamentos da Fila de
            Espera até a reativação.
          </p>
          <div>
            <label class="campo-rotulo" for="motivo-bloq">Motivo do bloqueio</label>
            <input id="motivo-bloq" v-model="motivoBloqueioInput" class="campo" type="text"
              placeholder="Ex: Manutenção corretiva do equipamento" />
          </div>
        </template>
        <p v-if="erroModalBloqueio" role="alert" class="text-xs font-bold text-[#8f252b]">{{ erroModalBloqueio }}</p>
      </div>
      <template #footer>
        <button type="button" class="acao" @click="modalBloqueioAberto = false">Cancelar</button>
        <button type="button" class="acao primaria" @click="confirmarBloqueio">
          {{ gradeAlvoBloqueio?.bloqueada ? 'Reativar grade' : 'Confirmar bloqueio' }}
        </button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { useToast } from 'vue-toastification';
import Modal from '../Modal.vue';
import { useFilasAutorizadas } from '../../stores/filasAutorizadas';
import { useAuthStore } from '../../stores/auth';
import type {
  GradeCalculada,
  StatusGrade,
  TurnoGrade,
} from '../../types/gestaoVagas';

const filas = useFilasAutorizadas();
const auth = useAuthStore();
const gestao = computed(() => filas.gestaoVagas);
const toast = useToast();

const podeGerenciarVagas = computed(() =>
  auth.pode('coordenacao.acessar'),
);

const modalGradeAberto = ref(false);
const editandoGradeId = ref<string | null>(null);
const erroModalGrade = ref('');
const formGrade = reactive<{
  exame: string;
  equipamento: string;
  turno: TurnoGrade;
  capacidadeBase: number;
  vagasExtras: number;
  vagasBloqueadas: number;
  aceitaContraste: boolean;
  suporteSedacao: boolean;
}>({
  exame: '',
  equipamento: '',
  turno: 'Integral',
  capacidadeBase: 10,
  vagasExtras: 0,
  vagasBloqueadas: 0,
  aceitaContraste: false,
  suporteSedacao: false,
});

const modalBloqueioAberto = ref(false);
const gradeAlvoBloqueio = ref<GradeCalculada | null>(null);
const motivoBloqueioInput = ref('');
const erroModalBloqueio = ref('');

function classeStatus(status: StatusGrade): string {
  if (status === 'Disponível') return 'ok';
  if (status === 'Últimas vagas') return 'atencao';
  return 'bloqueada';
}

function alterarLimiteOcupacao(evento: Event): void {
  const campo = evento.target as HTMLInputElement;

  if (!podeGerenciarVagas.value) {
    campo.value = String(
      gestao.value.parametros.alertaOcupacaoCriticaPct
    );
    return;
  }

  const resultado = filas.atualizarLimiteOcupacao(
    campo.valueAsNumber
  );

  if (!resultado.ok) {
    toast.error(resultado.erro ?? 'Não foi possível atualizar o parâmetro.');

    campo.value = String(
      gestao.value.parametros.alertaOcupacaoCriticaPct
    );

    return;
  }

  toast.success('Limite de ocupação crítica atualizado.');
}

function ajustarExtra(gradeId: string, delta: number): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  const res = gestao.value.ajustarVagasExtras(gradeId, delta, auth.sessaoSigex!.identidadeId,);
  if (!res.ok) {
    toast.error(res.erro ?? 'Não foi possível ajustar as vagas.');
    return;
  }
  toast.success(delta > 0 ? 'Vaga extra adicionada à grade.' : 'Vaga extra removida da grade.');
}

function abrirNovaGrade(): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  editandoGradeId.value = null;
  erroModalGrade.value = '';
  Object.assign(formGrade, {
    exame: '',
    equipamento: '',
    turno: 'Integral' as TurnoGrade,
    capacidadeBase: 10,
    vagasExtras: 0,
    vagasBloqueadas: 0,
    aceitaContraste: false,
    suporteSedacao: false,
  });
  modalGradeAberto.value = true;
}

function abrirEdicaoGrade(grade: GradeCalculada): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  editandoGradeId.value = grade.id;
  erroModalGrade.value = '';
  Object.assign(formGrade, {
    exame: grade.exame,
    equipamento: grade.equipamento,
    turno: grade.turno,
    capacidadeBase: grade.capacidadeBase,
    vagasExtras: grade.vagasExtras,
    vagasBloqueadas: grade.vagasBloqueadas,
    aceitaContraste: grade.aceitaContraste,
    suporteSedacao: grade.suporteSedacao,
  });
  modalGradeAberto.value = true;
}

function salvarGrade(): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  erroModalGrade.value = '';
  if (editandoGradeId.value) {
    const res = gestao.value.atualizarGrade(editandoGradeId.value, { ...formGrade }, auth.sessaoSigex!.identidadeId,);
    if (!res.ok) {
      erroModalGrade.value = res.erro ?? 'Erro ao atualizar a grade.';
      return;
    }
    toast.success(`Capacidade de ${formGrade.exame} atualizada.`);
  } else {
    const res = gestao.value.adicionarGrade(
      { ...formGrade },
      auth.sessaoSigex!.identidadeId,
    );
    if (!res.ok) {
      erroModalGrade.value = res.erro ?? 'Erro ao criar a grade.';
      return;
    }
    toast.success(`Grade de ${formGrade.exame} adicionada.`);
  }
  modalGradeAberto.value = false;
}

function abrirBloqueio(grade: GradeCalculada): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  gradeAlvoBloqueio.value = grade;
  motivoBloqueioInput.value = grade.bloqueada ? '' : grade.motivoBloqueio;
  erroModalBloqueio.value = '';
  modalBloqueioAberto.value = true;
}

function confirmarBloqueio(): void {
  if (!podeGerenciarVagas.value) {
    toast.error('Apenas a coordenação pode gerenciar as grades.');
    return;
  }
  if (!gradeAlvoBloqueio.value) return;
  const res = gestao.value.alternarBloqueioGrade(gradeAlvoBloqueio.value.id, motivoBloqueioInput.value, auth.sessaoSigex!.identidadeId,);
  if (!res.ok) {
    erroModalBloqueio.value = res.erro ?? 'Erro ao alterar bloqueio da grade.';
    return;
  }
  toast.success(
    gradeAlvoBloqueio.value.bloqueada
      ? `Grade de ${gradeAlvoBloqueio.value.exame} reativada.`
      : `Grade de ${gradeAlvoBloqueio.value.exame} bloqueada.`,
  );
  modalBloqueioAberto.value = false;
}

watch(
  () => auth.sessaoSigex,
  () => {
    modalGradeAberto.value = false;
    modalBloqueioAberto.value = false;
    editandoGradeId.value = null;
    gradeAlvoBloqueio.value = null;
    motivoBloqueioInput.value = '';
    erroModalGrade.value = '';
    erroModalBloqueio.value = '';
  },
  { flush: 'sync' },
);

</script>

<style scoped>
.painel-capacidade {
  display: grid;
  gap: 18px;
}

.resumo-barra {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid #e8d6c6;
  border-radius: 12px;
  background: #faf7f2;
}

.resumo-metricas {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
}

.metrica span {
  display: block;
  font-size: 11px;
  color: #796963;
  font-weight: 700;
}

.metrica strong {
  font-size: 16px;
  font-weight: 800;
  color: #482225;
}

.metrica .destaque-livre {
  color: #2d6a4f;
}

.grid-grades {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 14px;
}

.card-grade {
  padding: 16px;
  border: 1px solid #e8d6c6;
  border-radius: 14px;
  background: #fffdfb;
  display: grid;
  gap: 12px;
}

.card-grade.bloqueada {
  border-color: #e4b6ba;
  background: #fff9f9;
}

.grade-cabecalho {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.grade-cabecalho h3 {
  font-size: 16px;
  font-weight: 800;
  color: #3b1c1d;
}

.grade-cabecalho p {
  font-size: 11.5px;
  color: #796963;
  margin-top: 2px;
}

.badge-status {
  padding: 4px 9px;
  border-radius: 7px;
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
}

.badge-status.ok {
  background: #e0eee2;
  color: #2d6a4f;
}

.badge-status.atencao {
  background: #ffeed6;
  color: #89511a;
}

.badge-status.bloqueada {
  background: #fce8ea;
  color: #9f222d;
}

.grade-numeros {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
  padding: 10px;
  border-radius: 10px;
  background: #faf7f2;
  border: 1px solid #eee4db;
  text-align: center;
}

.grade-numeros span {
  display: block;
  font-size: 10px;
  color: #796963;
  font-weight: 700;
}

.grade-numeros strong {
  font-size: 14px;
  font-weight: 800;
  color: #482225;
}

.grade-numeros strong.livre {
  color: #2d6a4f;
}

.grade-numeros strong.esgotado {
  color: #9f222d;
}

.barra-ocupacao {
  display: grid;
  gap: 5px;
}

.barra-topo {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #62463d;
}

.trilho {
  height: 9px;
  overflow: hidden;
  border-radius: 10px;
  background: #efe2d8;
}

.trilho span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: #328457;
  transition: width .2s ease;
}

.trilho span.atencao {
  background: #d97706;
}

.trilho span.critico {
  background: #a71f2a;
}

.chips-recursos {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.chip {
  padding: 3px 8px;
  border-radius: 6px;
  background: #efe8e1;
  color: #6f655f;
  font-size: 10.5px;
  font-weight: 700;
}

.chip.ativo {
  background: #e5edf7;
  color: #335877;
}

.atualizacao {
  margin-left: auto;
  font-size: 10.5px;
  color: #8a817c;
}

.motivo-bloqueio {
  padding: 8px 10px;
  border-radius: 8px;
  background: #fff2dd;
  color: #805724;
  font-size: 11px;
}

.grade-acoes {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid #eee4db;
}

.ajuste-rapido,
.acoes-direita {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.acao {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 6px 11px;
  border: 1px solid var(--color-paper-primary);
  border-radius: 9px;
  background: #fffdfc;
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}

.acao:hover:not(:disabled) {
  background: #f7e8df;
}

.acao:disabled {
  opacity: .45;
  cursor: default;
}

.acao.primaria {
  background: var(--color-paper-primary);
  border-color: var(--color-paper-primary);
  color: #fff;
}

.acao.primaria:hover:not(:disabled) {
  background: var(--color-paper-primary-hover);
}

.acao.alerta {
  border-color: #c27829;
  color: #89511a;
}

.movimentacoes-secao {
  display: grid;
  gap: 10px;
  padding-top: 6px;
}

.mov-topo {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.mov-topo h3 {
  font-size: 14px;
  font-weight: 800;
  color: #3b1c1d;
}

.mov-topo span {
  font-size: 11px;
  color: #796963;
}

.tabela-mov {
  overflow-x: auto;
  border: 1px solid #e8d6c6;
  border-radius: 10px;
}

.tabela-mov table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  white-space: nowrap;
}

.tabela-mov th {
  padding: 9px 12px;
  background: #f5e8db;
  border-bottom: 1px solid #ebd4c3;
  color: #593d37;
  font-size: 11px;
}

.tabela-mov td {
  padding: 10px 12px;
  border-bottom: 1px solid #eee2d7;
  font-size: 11.5px;
  color: #403533;
}

.tabela-mov .td-detalhe {
  white-space: normal;
  min-width: 240px;
}

.tabela-mov tbody tr:last-child td {
  border-bottom: 0;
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

.painel-parametros {
  display: grid;
  gap: 14px;
  padding: 16px;
  border: 1px solid #e8d6c6;
  border-radius: 14px;
  background: #faf7f2;
}

.painel-parametros h3 {
  font-size: 14px;
  font-weight: 800;
  color: #3b1c1d;
}

.parametros-descricao {
  font-size: 11.5px;
  color: #796963;
}

.parametro-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: #514843;
}
</style>
