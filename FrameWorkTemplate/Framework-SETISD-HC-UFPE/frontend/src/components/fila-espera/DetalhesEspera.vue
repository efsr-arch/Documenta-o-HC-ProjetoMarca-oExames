<template>
  <dl class="dados">
    <div v-for="campo in campos" :key="campo.rotulo" :class="{ amplo: campo.amplo }">
      <dt>{{ campo.rotulo }}</dt>
      <dd>{{ campo.valor }}</dd>
    </div>
  </dl>

  <section class="prioridade" aria-label="Indicador de prioridade">
    <p class="mb-2 font-semibold">Prioridade operacional demonstrativa</p>
    <IndicadorPrioridade :valor="prioridade?.pontuacao ?? null" />
    <p v-if="faltantes.length" class="legenda">Critérios a conferir · {{faltantes.map(criterio =>
      rotulosPrioridade[criterio]).join(', ') }}</p>
    <p class="legenda">O tempo de espera é informativo.</p>
  </section>

  <!-- Disponibilidade de Vagas e Capacidade -->
  <section class="bloco-gestao" aria-labelledby="titulo-vagas-detalhe">
    <div class="bloco-topo">
      <div>
        <h3 id="titulo-vagas-detalhe">Vagas e capacidade da grade</h3>
        <p class="subtexto" v-if="analise.disponibilidade.grade">
          {{ analise.disponibilidade.grade.equipamento }} · Turno {{ analise.disponibilidade.grade.turno }}
        </p>
      </div>
      <span class="badge-vaga" :class="classeStatusVaga(analise.disponibilidade.statusVaga)">
        {{ textoStatusVaga(analise.disponibilidade) }}
      </span>
    </div>

    <div v-if="analise.disponibilidade.grade" class="grade-resumo">
      <div class="grade-metricas">
        <span>
          Ocupação:
          <strong>{{ analise.disponibilidade.grade.vagasOcupadas }}/{{ analise.disponibilidade.capacidadeOperacional
            }}</strong>
          ({{ analise.disponibilidade.taxaOcupacao }}%)
        </span>
        <span>
          Extras: <strong>+{{ analise.disponibilidade.grade.vagasExtras }}</strong> ·
          Bloqueadas: <strong>{{ analise.disponibilidade.grade.vagasBloqueadas }}</strong>
        </span>
      </div>
      <div class="trilho-capacidade" aria-hidden="true">
        <span :class="{ critico: analise.disponibilidade.taxaOcupacao >= limiteOcupacaoCritica }"
          :style="{ width: analise.disponibilidade.taxaOcupacao + '%' }"></span>
      </div>
      <div class="recursos-grade">
        <span class="chip-recurso" :class="{ ativo: analise.disponibilidade.grade.aceitaContraste }">
          Contraste: {{ analise.disponibilidade.grade.aceitaContraste ? 'Habilitado' : 'Indisponível' }}
        </span>
        <span class="chip-recurso" :class="{ ativo: analise.disponibilidade.grade.suporteSedacao }">
          Sedação: {{ analise.disponibilidade.grade.suporteSedacao ? 'Com suporte' : 'Sem suporte' }}
        </span>
        <button
          v-if="podeGerenciarVagas && !analise.disponibilidade.temVaga && !analise.disponibilidade.grade.bloqueada"
          type="button" class="btn-mini" @click="emit('abrir-vaga-extra', analise.disponibilidade.grade.id)">
          + Abrir 1 vaga extra
        </button>
      </div>
      <p v-if="analise.disponibilidade.grade.bloqueada" class="alerta-inline erro">
        Grade bloqueada: {{ analise.disponibilidade.grade.motivoBloqueio || 'Motivo não informado.' }}
      </p>
    </div>
    <p v-else class="alerta-inline aviso">
      Nenhuma grade de capacidade configurada para {{ item.exame }}. Configure na aba "Vagas e Capacidade".
    </p>
  </section>

  <!-- Condições Clínicas e Incompatibilidades -->
  <section class="bloco-gestao" aria-labelledby="titulo-incomp-detalhe">
    <div class="bloco-topo">
      <div>
        <h3 id="titulo-incomp-detalhe">Incompatibilidades e triagem clínica</h3>
        <p class="subtexto">Verificação de conflitos entre exames, preparo e requisitos do equipamento.</p>
      </div>
      <span class="badge-vaga"
        :class="analise.bloqueantesPendentes > 0 ? 'bloqueante' : analise.alertasPendentes > 0 ? 'atencao' : 'ok'">
        {{
          analise.bloqueantesPendentes > 0
            ? analise.bloqueantesPendentes + ' bloqueante(s)'
            : analise.alertasPendentes > 0
              ? analise.alertasPendentes + ' alerta(s)'
              : 'Sem impedimentos'
        }}
      </span>
    </div>

    <!-- Condições sinalizadas neste protocolo -->
    <div class="condicoes-wrap">
      <p class="rotulo-mini">Condições clínicas / operacionais sinalizadas</p>
      <div class="chips-condicoes" v-if="condicoes.length">
        <span v-for="cond in condicoes" :key="cond" class="chip-condicao">
          {{ cond }}
          <button v-if="podeRegistrarParecer" type="button" class="remover-cond"
            :aria-label="'Remover condição ' + cond" @click="emit('remover-condicao', cond)">
            ×
          </button>
        </span>
      </div>
      <p v-else class="vazio-mini">Nenhuma condição clínica sinalizada nesta solicitação.</p>

      <div v-if="podeRegistrarCondicoes" class="adicionar-condicao">
        <select v-model="novaCondicao" aria-label="Selecionar condição clínica para sinalizar">
          <option value="">Sinalizar condição clínica…</option>
          <option v-for="op in condicoesDisponiveis" :key="op" :value="op">{{ op }}</option>
        </select>
        <button type="button" class="btn-mini" :disabled="!novaCondicao" @click="adicionarCondicao">
          Adicionar
        </button>
      </div>
    </div>

    <!-- Lista de incompatibilidades detectadas -->
    <div v-if="analise.incompatibilidades.length" class="lista-ocorrencias">
      <article v-for="occ in analise.incompatibilidades" :key="occ.regraId" class="ocorrencia"
        :class="occ.resolvida ? 'resolvida' : occ.severidade">
        <div class="ocorrencia-topo">
          <strong>{{ occ.titulo }}</strong>
          <span class="badge-sev" :class="occ.resolvida ? 'resolvida' : occ.severidade">
            {{ occ.resolvida ? 'Liberada' : occ.severidade === 'bloqueante' ? 'Bloqueante' : 'Alerta' }}
          </span>
        </div>
        <p class="ocorrencia-motivo">{{ occ.motivo }}</p>
        <p class="ocorrencia-orientacao"><strong>Conduta:</strong> {{ occ.orientacao }}</p>

        <div v-if="occ.resolvida" class="parecer-registrado">
          <p>
            <strong>Parecer registrado:</strong> {{ occ.justificativaResolucao }}
            <span class="meta-parecer">({{ occ.resolvidaPor }} · {{ occ.resolvidaEm }})</span>
          </p>
          <button v-if="podeRegistrarParecer" type="button" class="btn-link"
            @click="emit('reabrir-incompatibilidade', occ.regraId)">
            Reabrir pendência
          </button>
        </div>

        <div v-else-if="podeRegistrarParecer" class="acoes-ocorrencia">
          <template v-if="regraEmResolucao === occ.regraId">
            <input v-model="justificativaTexto" type="text"
              placeholder="Descreva a liberação técnica / parecer clínico…"
              aria-label="Justificativa para liberação da incompatibilidade" />
            <div class="acoes-parecer">
              <button type="button" class="btn-mini" @click="regraEmResolucao = ''; justificativaTexto = ''">
                Cancelar
              </button>
              <button type="button" class="btn-mini primario" :disabled="!justificativaTexto.trim()"
                @click="confirmarResolucao(occ.regraId)">
                Registrar liberação
              </button>
            </div>
          </template>
          <button v-else type="button" class="btn-mini"
            @click="regraEmResolucao = occ.regraId; justificativaTexto = ''">
            Registrar parecer / liberar
          </button>
        </div>
      </article>
    </div>
    <p v-else class="alerta-inline ok">
      Nenhuma incompatibilidade clínica, de recurso ou entre exames identificada para este protocolo.
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { condicoesClinicasPadrao } from '../../data/gestaoVagas';
import IndicadorPrioridade from '../IndicadorPrioridade.vue';
import { rotulosPrioridade, type ResultadoProtocolo } from '../../domain/prioridade';
import type { SolicitacaoEspera } from '../../types/filaEspera';
import type { AnaliseDisponibilidade, AnaliseSolicitacao } from '../../types/gestaoVagas';

const props = defineProps<{
  item: SolicitacaoEspera;
  analise: AnaliseSolicitacao;
  condicoes: readonly string[];
  prioridade?: ResultadoProtocolo;
  podeGerenciarVagas: boolean;
  podeRegistrarParecer: boolean;
  podeRegistrarCondicoes: boolean;
  limiteOcupacaoCritica: number;
}>();

const emit = defineEmits<{
  (e: 'abrir-vaga-extra', gradeId: string): void;
  (e: 'adicionar-condicao', condicao: string): void;
  (e: 'remover-condicao', condicao: string): void;
  (e: 'resolver-incompatibilidade', payload: { regraId: string; justificativa: string }): void;
  (e: 'reabrir-incompatibilidade', regraId: string): void;
}>();

const novaCondicao = ref('');
const regraEmResolucao = ref('');
const justificativaTexto = ref('');

const condicoesDisponiveis = computed(() =>
  condicoesClinicasPadrao.filter(c => !props.condicoes.includes(c)),
);

const faltantes = computed(() => [...new Set(props.prioridade?.itens.flatMap(item => item.resultado?.faltantes ?? []))]);
const campos = computed(() => {
  const item = props.item;
  return [
    { rotulo: 'Paciente', valor: item.paciente },
    { rotulo: 'Protocolo', valor: '#' + item.id },
    { rotulo: 'Exame solicitado', valor: item.exame },
    { rotulo: 'Clínica solicitante', valor: item.clinica },
    { rotulo: 'SID', valor: item.sid },
    { rotulo: 'Localização', valor: item.localizacao },
    { rotulo: 'Data original da solicitação', valor: item.data.split('-').reverse().join('/') },
    { rotulo: 'Tempo de espera', valor: item.diasCorridos + (item.diasCorridos === 1 ? ' dia corrido' : ' dias corridos') },
    { rotulo: 'Especialidade do solicitante', valor: item.especialidade },
    { rotulo: 'Correspondência com a área do exame', valor: item.correspondeAoExame ? 'Sim' : 'Não' },
    { rotulo: 'Situação', valor: item.situacao },
    { rotulo: 'Observações', valor: item.observacoes, amplo: true },
  ];
});

function classeStatusVaga(status: AnaliseDisponibilidade['statusVaga']): string {
  if (status === 'Disponível') return 'ok';
  if (status === 'Últimas vagas') return 'atencao';
  return 'bloqueante';
}

function textoStatusVaga(disp: AnaliseDisponibilidade): string {
  if (disp.statusVaga === 'Sem grade') return 'Sem grade';
  if (disp.statusVaga === 'Bloqueada') return 'Grade bloqueada';
  if (disp.vagasDisponiveis === 0) return 'Sem vaga (0/' + disp.capacidadeOperacional + ')';
  return disp.vagasDisponiveis + (disp.vagasDisponiveis === 1 ? ' vaga livre' : ' vagas livres');
}

function adicionarCondicao(): void {
  if (!props.podeRegistrarCondicoes || !novaCondicao.value) return;

  emit('adicionar-condicao', novaCondicao.value);
  novaCondicao.value = '';
}

function confirmarResolucao(regraId: string): void {
  if (!props.podeRegistrarParecer) return;

  const texto = justificativaTexto.value.trim();

  if (!texto) return;

  emit('resolver-incompatibilidade', {
    regraId,
    justificativa: texto,
  });

  regraEmResolucao.value = '';
  justificativaTexto.value = '';
}
</script>

<style scoped>
.dados {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.dados div {
  padding: 10px 12px;
  border: 1px solid #eee4db;
  border-radius: 9px;
  background: #faf7f2;
}

.dados .amplo {
  grid-column: 1 / -1;
}

dt,
.legenda {
  color: #796963;
  font-size: 11px;
}

dd {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.prioridade {
  border-top: 1px solid #eee4db;
  margin-top: 16px;
  padding-top: 12px;
  font-size: 13px;
}

.legenda {
  margin-top: 6px;
}

.bloco-gestao {
  border-top: 1px solid #eee4db;
  margin-top: 16px;
  padding-top: 14px;
  display: grid;
  gap: 10px;
}

.bloco-topo {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.bloco-topo h3 {
  font-size: 14px;
  font-weight: 800;
  color: #3b1c1d;
}

.subtexto {
  font-size: 11px;
  color: #796963;
  margin-top: 2px;
}

.badge-vaga {
  display: inline-flex;
  align-items: center;
  padding: 4px 9px;
  border-radius: 7px;
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
}

.badge-vaga.ok {
  background: #e0eee2;
  color: #2d6a4f;
}

.badge-vaga.atencao {
  background: #ffeed6;
  color: #89511a;
}

.badge-vaga.bloqueante {
  background: #fce8ea;
  color: #9f222d;
}

.grade-resumo {
  padding: 11px 12px;
  border: 1px solid #eee4db;
  border-radius: 10px;
  background: #faf7f2;
  display: grid;
  gap: 8px;
}

.grade-metricas {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: #514843;
}

.trilho-capacidade {
  height: 8px;
  overflow: hidden;
  border-radius: 10px;
  background: #efe2d8;
}

.trilho-capacidade span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: #328457;
  transition: width .2s ease;
}

.trilho-capacidade span.critico {
  background: #c53a32;
}

.recursos-grade {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.chip-recurso {
  padding: 3px 8px;
  border-radius: 6px;
  background: #efe8e1;
  color: #6f655f;
  font-size: 10.5px;
  font-weight: 700;
}

.chip-recurso.ativo {
  background: #e5edf7;
  color: #335877;
}

.condicoes-wrap {
  padding: 10px 12px;
  border: 1px solid #eee4db;
  border-radius: 10px;
  background: #faf7f2;
  display: grid;
  gap: 8px;
}

.rotulo-mini {
  font-size: 11px;
  font-weight: 700;
  color: #62463d;
}

.vazio-mini {
  font-size: 11px;
  color: #827770;
}

.chips-condicoes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chip-condicao {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 7px;
  background: #fff0d9;
  color: #7e4b18;
  font-size: 11px;
  font-weight: 700;
}

.remover-cond {
  background: none;
  border: 0;
  color: inherit;
  font-weight: 800;
  cursor: pointer;
  line-height: 1;
  padding: 0 2px;
}

.adicionar-condicao {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.adicionar-condicao select {
  flex: 1 1 200px;
  height: 34px;
  border: 1px solid #dfd0c4;
  border-radius: 8px;
  background: #fffdfc;
  padding: 0 10px;
  font-size: 11.5px;
  color: #514843;
}

.lista-ocorrencias {
  display: grid;
  gap: 8px;
}

.ocorrencia {
  padding: 11px 12px;
  border-radius: 10px;
  border: 1px solid #eee4db;
  background: #fffdfc;
  display: grid;
  gap: 5px;
  font-size: 12px;
}

.ocorrencia.bloqueante {
  border-color: #f0b9be;
  background: #fff6f7;
}

.ocorrencia.alerta {
  border-color: #f1ce98;
  background: #fff8eb;
}

.ocorrencia.resolvida {
  border-color: #cde3d1;
  background: #f4faf5;
}

.ocorrencia-topo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.badge-sev {
  padding: 3px 7px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 800;
  text-transform: uppercase;
}

.badge-sev.bloqueante {
  background: #f7d7da;
  color: #8f252b;
}

.badge-sev.alerta {
  background: #ffeed6;
  color: #89511a;
}

.badge-sev.resolvida {
  background: #e0eee2;
  color: #2d6a4f;
}

.ocorrencia-motivo {
  color: #403533;
  line-height: 1.45;
}

.ocorrencia-orientacao {
  color: #6f655f;
  font-size: 11px;
}

.parecer-registrado {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 6px;
  border-top: 1px dashed #cde3d1;
  font-size: 11px;
  color: #2d6a4f;
}

.meta-parecer {
  color: #5c7c68;
}

.acoes-ocorrencia {
  display: grid;
  gap: 6px;
  padding-top: 4px;
}

.acoes-ocorrencia input {
  height: 34px;
  border: 1px solid #dfd0c4;
  border-radius: 8px;
  background: #fff;
  padding: 0 10px;
  font-size: 12px;
  color: #403533;
}

.acoes-parecer {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
}

.btn-mini {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 5px 10px;
  border: 1px solid var(--color-paper-primary);
  border-radius: 8px;
  background: #fffdfc;
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
}

.btn-mini:hover:not(:disabled) {
  background: #f7e8df;
}

.btn-mini:disabled {
  opacity: .5;
  cursor: default;
}

.btn-mini.primario {
  background: var(--color-paper-primary);
  color: #fff;
}

.btn-mini.primario:hover:not(:disabled) {
  background: var(--color-paper-primary-hover);
}

.btn-link {
  background: none;
  border: 0;
  color: var(--color-paper-primary);
  font-size: 11px;
  font-weight: 700;
  text-decoration: underline;
  cursor: pointer;
}

.alerta-inline {
  padding: 9px 11px;
  border-radius: 8px;
  font-size: 11.5px;
}

.alerta-inline.ok {
  background: #eaf5ec;
  color: #2d6a4f;
  border: 1px solid #d5e6d8;
}

.alerta-inline.aviso {
  background: #fff2dd;
  color: #805724;
  border: 1px solid #f1ce98;
}

.alerta-inline.erro {
  background: #fce8ea;
  color: #8f252b;
  border: 1px solid #f0b9be;
}
</style>
