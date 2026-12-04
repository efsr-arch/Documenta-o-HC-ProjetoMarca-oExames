export function limitarPagina(pagina: number, total: number): number {
  const numero = Number.isFinite(pagina) ? Math.trunc(pagina) : 1;
  return Math.min(Math.max(1, numero), Math.max(1, total));
}

export function paginasVisiveis(pagina: number, total: number): Array<number | 'inicio' | 'fim'> {
  const ultima = Math.max(1, total);
  if (ultima <= 5) return Array.from({ length: ultima }, (_, indice) => indice + 1);

  const atual = limitarPagina(pagina, ultima);
  const inicio = Math.min(Math.max(atual - 1, 2), ultima - 3);
  const fim = inicio + 2;
  const paginas: Array<number | 'inicio' | 'fim'> = [1];
  if (inicio > 2) paginas.push('inicio');
  for (let numero = inicio; numero <= fim; numero++) paginas.push(numero);
  if (fim < ultima - 1) paginas.push('fim');
  paginas.push(ultima);
  return paginas;
}
