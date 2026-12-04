export interface IntervaloDatas {
  dataInicial?: string;
  dataFinal?: string;
}

const formatoRecife = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'America/Recife', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function dataCivilValida(data: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(data) || data.startsWith('0000')) return false;
  const instante = new Date(data + 'T00:00:00Z');
  return Number.isFinite(instante.getTime()) && instante.toISOString().slice(0, 10) === data;
}

export function intervaloValido({ dataInicial, dataFinal }: IntervaloDatas): boolean {
  return (!dataInicial || dataCivilValida(dataInicial))
    && (!dataFinal || dataCivilValida(dataFinal))
    && (!dataInicial || !dataFinal || dataInicial <= dataFinal);
}

/** Datas civis e horários sem offset já representam o calendário local do hospital. */
export function dataNoIntervalo(valor: string, intervalo: IntervaloDatas): boolean {
  const { dataInicial, dataFinal } = intervalo;
  if (!dataInicial && !dataFinal) return true;
  if (!intervaloValido(intervalo)) return false;
  let dia = valor.slice(0, 10);
  if (/T.*(?:Z|[+-]\d{2}:?\d{2})$/i.test(valor)) {
    const instante = new Date(valor);
    if (!Number.isFinite(instante.getTime())) return false;
    dia = formatoRecife.format(instante);
  }
  return dataCivilValida(dia) && (!dataInicial || dia >= dataInicial) && (!dataFinal || dia <= dataFinal);
}

export function formatarDataCivil(data: string): string {
  return data.split('-').reverse().join('/');
}
