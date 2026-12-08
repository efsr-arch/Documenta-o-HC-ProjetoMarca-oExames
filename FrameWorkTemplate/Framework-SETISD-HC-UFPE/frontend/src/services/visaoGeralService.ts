import { dataNoIntervalo, type IntervaloDatas } from '../data/intervaloDatas';
import type { VisaoGeralResumo } from '../types/visaoGeral';

/**
 * Conjunto demonstrativo de indicadores da Visão Geral para validação visual.
 * Estruturado para futura substituição por chamada HTTP autenticada via `api.get`.
 */
const DADOS_SIMULACAO_VISAO_GERAL: VisaoGeralResumo = {
  atualizadoEmTexto: 'Atualizado: há 5 min (simulação)',
  totalSolicitacoes: 95,
  kpis: [
    {
      id: 'total',
      titulo: 'Total de solicitações',
      valor: 95,
      subtitulo: 'Base demonstrativa',
      icone: 'total',
    },
    {
      id: 'pendentes',
      titulo: 'Pendentes',
      valor: 52,
      subtitulo: 'Aguardando análise',
      icone: 'pendentes',
    },
    {
      id: 'analise',
      titulo: 'Em análise',
      valor: 19,
      subtitulo: 'Em conferência',
      icone: 'analise',
    },
    {
      id: 'aguardando',
      titulo: 'Aguardando vaga',
      valor: 8,
      subtitulo: 'Fila de espera',
      icone: 'aguardando',
    },
  ],
  porStatus: [
    {
      id: 'pendentes',
      label: 'Pendentes',
      quantidade: 52,
      cor: '#8B2329',
    },
    {
      id: 'analise',
      label: 'Em análise',
      quantidade: 19,
      cor: '#D86E43',
    },
    {
      id: 'aguardando',
      label: 'Aguardando vaga',
      quantidade: 8,
      cor: '#DBAA62',
    },
    {
      id: 'outras',
      label: 'Outras',
      quantidade: 16,
      cor: '#E6D9C6',
    },
  ],
  porClinica: [
    { id: 'oncologia', clinica: 'Oncologia', quantidade: 28 },
    { id: 'nefrologia', clinica: 'Nefrologia', quantidade: 20 },
    { id: 'transplante', clinica: 'Transplante', quantidade: 18 },
    { id: 'pre-operatorio', clinica: 'Pré-operatório', quantidade: 12 },
    { id: 'outras', clinica: 'Outras', quantidade: 17 },
  ],
  pendencias: [
    {
      id: 'dados-inconsistentes',
      texto: '5 solicitações com dados inconsistentes',
      variante: 'alerta',
      rotaDestino: '/fila-marcacao',
    },
    {
      id: 'aguardando-vaga',
      texto: '8 aguardando vaga',
      variante: 'atencao',
      rotaDestino: '/fila-espera',
    },
    {
      id: 'indicador-elevado',
      texto: '14 com indicador elevado (simulação)',
      variante: 'alerta',
      rotaDestino: '/fila-marcacao',
    },
  ],
};

/** Contrato agregado para o painel técnico de demonstração. */
export const indicadoresAgregadosDemo = DADOS_SIMULACAO_VISAO_GERAL.kpis
  .map(({ id, titulo, valor }) => ({ id, titulo, valor }));

/**
 * Obtém os dados consolidados da tela Visão Geral.
 * @returns Cópia tipada do resumo operacional em modo demonstrativo.
 */
export async function obterResumoVisaoGeral(): Promise<VisaoGeralResumo> {
  try {
    // Retorna cópia isolada para evitar mutação acidental do objeto de referência
    return structuredClone(DADOS_SIMULACAO_VISAO_GERAL);
  } catch (error) {
    console.error('[visaoGeralService] Erro ao carregar resumo da Visão Geral:', error);
    throw new Error('Não foi possível carregar os indicadores da Visão Geral.');
  }
}

/** O demonstrativo consolidado não possui datas. No recorte usamos as solicitações das filas. */
export function resumirFilasNoIntervalo(
  base: VisaoGeralResumo,
  filas: readonly { data: string; clinica: string; situacao: string }[],
  intervalo: IntervaloDatas,
): VisaoGeralResumo {
  const itens = filas.filter(item => dataNoIntervalo(item.data, intervalo));
  const clinicas = new Map<string, number>();
  for (const item of itens) {
    const clinica = item.clinica || 'Não informada';
    clinicas.set(clinica, (clinicas.get(clinica) ?? 0) + 1);
  }
  const pendentes = itens.filter(item => item.situacao === 'Pendente').length;
  const aguardando = itens.filter(item => item.situacao === 'Aguardando vaga').length;
  const analise = itens.filter(item => item.situacao === 'Em análise').length;
  const quantidades: Record<string, number> = { total: itens.length, pendentes, analise, aguardando, outras: itens.length - pendentes - analise - aguardando };
  return {
    ...base,
    totalSolicitacoes: itens.length,
    kpis: base.kpis.map(kpi => ({ ...kpi, valor: quantidades[kpi.id] })),
    porStatus: base.porStatus.filter(status => status.id in quantidades)
      .map(status => ({ ...status, quantidade: quantidades[status.id] })),
    porClinica: Array.from(clinicas, ([clinica, quantidade]) => ({ id: clinica, clinica, quantidade }))
      .sort((a, b) => b.quantidade - a.quantidade),
    pendencias: base.pendencias.filter(item => item.id === 'aguardando-vaga')
      .map(item => ({ ...item, texto: aguardando + ' aguardando vaga' })),
  };
}
