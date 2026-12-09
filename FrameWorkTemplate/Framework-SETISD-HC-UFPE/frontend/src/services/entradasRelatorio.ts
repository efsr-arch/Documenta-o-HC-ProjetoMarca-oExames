import { dataNoIntervalo, type IntervaloDatas } from '../data/intervaloDatas';
import { nomesExames, type SolicitacaoFila } from '../types/solicitacao';

type Entrada = Pick<SolicitacaoFila, 'id' | 'data' | 'exame' | 'exames'> & { responsavel?: string; unidadeSolicitante?: string | null; clinica?: string };
type Filtros = IntervaloDatas & { exame?: string; marcadora?: string };

export function resumirEntradas(filas: readonly Entrada[], filtros: Filtros) {
  const porExame = new Map<string, number>();
  const porUnidade = new Map<string, number>();
  const porDia = new Map<string, number>();
  let solicitacoes = 0;
  let itens = 0;
  for (const fila of filas) {
    if (!dataNoIntervalo(fila.data, filtros)) continue;
    if (filtros.marcadora && fila.responsavel !== filtros.marcadora) continue;
    const nomes = nomesExames(fila).filter(nome => !filtros.exame || nome === filtros.exame);
    if (!nomes.length && filtros.exame) continue;
    solicitacoes++;
    const unidadeOrigem = fila.unidadeSolicitante || fila.clinica || "Não informada";
    porUnidade.set(unidadeOrigem, (porUnidade.get(unidadeOrigem) ?? 0) + 1);
    const dia = fila.data.slice(0, 10);
    porDia.set(dia, (porDia.get(dia) ?? 0) + 1);
    for (const nome of nomes) {
      itens++;
      porExame.set(nome, (porExame.get(nome) ?? 0) + 1);
    }
  }
  const dias = [...porDia.keys()].sort();
  const inicio = filtros.dataInicial || dias[0];
  const fim = filtros.dataFinal || dias[dias.length - 1];
  const diasNoPeriodo = (Date.parse(fim) - Date.parse(inicio)) / 86400000 + 1;
  const unidade = diasNoPeriodo <= 31 ? 'dia' : diasNoPeriodo <= 120 ? 'semana' : diasNoPeriodo <= 730 ? 'mês' : 'ano';
  const periodos = new Map<string, number>();
  for (const dia of dias) {
    let chave = dia;
    if (unidade === 'semana') {
      const segunda = new Date(dia);
      if (!Number.isFinite(segunda.getTime())) continue;
      segunda.setUTCDate(segunda.getUTCDate() - (segunda.getUTCDay() + 6) % 7);
      chave = segunda.toISOString().slice(0, 10);
    }
    if (unidade === 'mês') chave = dia.slice(0, 7);
    if (unidade === 'ano') chave = dia.slice(0, 4);
    periodos.set(chave, (periodos.get(chave) ?? 0) + porDia.get(dia)!);
  }
  const serie = [...periodos].map(([descricao, quantidade], i) => ({ semana: i + 1, descricao, solicitacoes: quantidade }));
  return { solicitacoes, itens, serie, unidade, porUnidade: [...porUnidade].sort(([a], [b]) => a.localeCompare(b)), porExame: [...porExame].sort(([a], [b]) => a.localeCompare(b, 'pt-BR')) };
}
