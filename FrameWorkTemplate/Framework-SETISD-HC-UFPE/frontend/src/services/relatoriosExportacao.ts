import { formatarEspera, type FiltrosRelatorio, type ResumoRelatorio } from './relatoriosService';

import { formatarDataCivil } from '../data/intervaloDatas';

/** Serializa o recorte aplicado em CSV, com separador adequado aos decimais em pt-BR. */
export function criarCsvRelatorio(filtros: FiltrosRelatorio, resumo: ResumoRelatorio): string {
  const linhas = [
    ['Relatório demonstrativo SIGEx-HC'],
    ...(filtros.dataInicial ? [['Data inicial', formatarDataCivil(filtros.dataInicial)]] : []),
    ...(filtros.dataFinal ? [['Data final', formatarDataCivil(filtros.dataFinal)]] : []),
    ['Exame', filtros.exame || 'Todos'],
    ['Marcadora', filtros.marcadora || 'Todas'],
    [],
    ['Exame', 'Solicitações', 'Agendados', 'Realizados', 'Ausências', 'Espera média (dias)'],
    ...resumo.porExame.map((linha) => [
      linha.exame, linha.solicitacoes, linha.agendados, linha.realizados, linha.ausencias,
      formatarEspera(linha.esperaMedia),
    ]),
    [
      'Total', resumo.totais.solicitacoes, resumo.totais.agendados, resumo.totais.realizados,
      resumo.totais.ausencias, formatarEspera(resumo.totais.esperaMedia),
    ],
  ];

  return linhas.map((linha) => linha.map((valor) => `"${String(valor).replaceAll('"', '""')}"`).join(';')).join('\r\n');
}

/** Gera o download da simulação no navegador. */
export function baixarCsvRelatorio(filtros: FiltrosRelatorio, resumo: ResumoRelatorio): void {
  const arquivo = new Blob(['\uFEFF', criarCsvRelatorio(filtros, resumo)], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(arquivo);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'sigex-relatorio-demonstrativo.csv';
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function criarCsvAgregado(recorte: string, resumo: { solicitacoes: number; itens: number; porExame: (string | number)[][] }, adicionais: (string | number)[][] = []) {
  const linhas = [['Recorte', recorte], ['Solicitações', resumo.solicitacoes], ['Itens', resumo.itens], ['Exame', 'Itens'], ...resumo.porExame, ...adicionais];
  return linhas.map(linha => linha.map(valor => {
    const texto = String(valor).replace(/^([\s]*[=+@-])/, "'$1");
    return '"' + texto.replaceAll('"', '""') + '"';
  }).join(';')).join('\r\n');
}

export function baixarCsvAgregado(...args: Parameters<typeof criarCsvAgregado>) {
  const csv = criarCsvAgregado(...args);
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'sigex-entradas.csv';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
