import {
  formatarDataBr,
  type AcompanhamentoResumo,
  type AgendamentoExame,
  type PreparoExame,
} from '../types/acompanhamento';

export interface CampoAghu {
  id: string;
  rotulo: string;
  valor: string;
  copiavel: boolean;
}

export function montarCamposAghu(
  acompanhamento: Pick<
    AcompanhamentoResumo,
    | 'solicitacao_id'
    | 'codigo_externo'
    | 'paciente'
    | 'prontuario'
    | 'exame_codigo'
    | 'exame_nome'
    | 'clinica'
    | 'unidade_solicitante'
  >,
  agendamento: Pick<
    AgendamentoExame,
    'data_agendada' | 'hora_agendada' | 'local_execucao' | 'observacao_vaga'
  >,
): CampoAghu[] {
  const protocolo = acompanhamento.codigo_externo || acompanhamento.solicitacao_id;
  const origemUnidade = acompanhamento.unidade_solicitante || acompanhamento.clinica || '';
  const dataHora = `${formatarDataBr(agendamento.data_agendada)} às ${agendamento.hora_agendada}`;

  const campos: CampoAghu[] = [
    {
      id: 'prontuario',
      rotulo: 'Prontuário',
      valor: acompanhamento.prontuario || 'Não informado',
      copiavel: Boolean(acompanhamento.prontuario),
    },
    {
      id: 'paciente',
      rotulo: 'Paciente',
      valor: acompanhamento.paciente,
      copiavel: Boolean(acompanhamento.paciente),
    },
    {
      id: 'protocolo',
      rotulo: 'Solicitação / Protocolo',
      valor: protocolo,
      copiavel: Boolean(protocolo),
    },
    {
      id: 'exame',
      rotulo: 'Exame',
      valor: acompanhamento.exame_codigo
        ? `${acompanhamento.exame_codigo} · ${acompanhamento.exame_nome}`
        : acompanhamento.exame_nome,
      copiavel: Boolean(acompanhamento.exame_nome),
    },
    {
      id: 'unidade',
      rotulo: 'Unidade / Clínica solicitante',
      valor: origemUnidade || 'Não informada',
      copiavel: Boolean(origemUnidade),
    },
    {
      id: 'data_hora',
      rotulo: 'Data e horário confirmados',
      valor: dataHora,
      copiavel: true,
    },
    {
      id: 'local',
      rotulo: 'Sala / Unidade executante',
      valor: agendamento.local_execucao,
      copiavel: Boolean(agendamento.local_execucao),
    },
  ];

  if (agendamento.observacao_vaga) {
    campos.push({
      id: 'observacao',
      rotulo: 'Observação da vaga',
      valor: agendamento.observacao_vaga,
      copiavel: true,
    });
  }

  return campos;
}

export function montarResumoAghu(campos: readonly CampoAghu[]): string {
  return campos
    .filter((campo) => campo.copiavel && campo.valor)
    .map((campo) => `${campo.rotulo}: ${campo.valor}`)
    .join('\n');
}

export function montarMensagemPreparo(
  acompanhamento: Pick<AcompanhamentoResumo, 'paciente' | 'exame_nome'>,
  agendamento: Pick<AgendamentoExame, 'data_agendada' | 'hora_agendada' | 'local_execucao'>,
  preparo: Pick<PreparoExame, 'titulo' | 'instrucoes' | 'versao'> | string | null,
  incluirContextoAgendamento: boolean,
): string {
  const corpoPreparo = typeof preparo === 'string' ? preparo : preparo
    ? `${preparo.titulo} (v${preparo.versao})\n${preparo.instrucoes}`
    : 'Orientações de preparo ainda não cadastradas no catálogo local. Seguir a orientação da unidade executante.';

  if (!incluirContextoAgendamento) {
    return corpoPreparo;
  }

  return [
    `HC-UFPE · Confirmação de exame (${acompanhamento.exame_nome})`,
    `Paciente: ${acompanhamento.paciente}`,
    `Data e horário: ${formatarDataBr(agendamento.data_agendada)} às ${agendamento.hora_agendada}`,
    `Local: ${agendamento.local_execucao}`,
    '',
    corpoPreparo,
  ].join('\n');
}

/** Copia localmente para a área de transferência do navegador sem acionar o backend. */
export async function copiarTextoLocal(texto: string): Promise<boolean> {
  if (!texto) return false;
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(texto);
    return true;
  }
  if (typeof document !== 'undefined') {
    const area = document.createElement('textarea');
    area.value = texto;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    return ok;
  }
  return false;
}
