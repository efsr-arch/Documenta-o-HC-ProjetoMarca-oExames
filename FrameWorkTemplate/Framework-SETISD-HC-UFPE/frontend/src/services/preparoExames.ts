import { AVISO_PREPARO_DEMONSTRATIVO, catalogoPreparos, type PreparoExame } from '../data/catalogoPreparos';
import type { SolicitacaoFila } from '../types/solicitacao';

interface ExameParaPreparo {
  id: string;
  codigo?: string;
  nome: string;
  preparo?: PreparoExame;
}

export function examesParaPreparo(
  solicitacao: Pick<SolicitacaoFila, 'id' | 'exame' | 'exames' | 'codigoPreparoLocal'>,
): ExameParaPreparo[] {
  if (solicitacao.exames?.length) {
    return solicitacao.exames.map(exame => ({
      id: exame.id,
      codigo: exame.codigo,
      nome: exame.nome || 'Descrição não informada',
      preparo: catalogoPreparos.find(preparo => preparo.sistema === 'AGHU' && preparo.codigo === exame.codigo),
    }));
  }
  return [{
    id: solicitacao.id,
    nome: solicitacao.exame,
    preparo: catalogoPreparos.find(preparo => preparo.sistema === 'local' && preparo.codigo === solicitacao.codigoPreparoLocal),
  }];
}

export function formatarPreparo(preparo: PreparoExame): string {
  const blocos = ['Preparo do exame — ' + preparo.nomeExame, preparo.instrucoes];
  if (preparo.validacao === 'demonstrativo') blocos.unshift(AVISO_PREPARO_DEMONSTRATIVO);
  if (preparo.recomendacoes) blocos.push('Recomendações\n' + preparo.recomendacoes);
  return blocos.join('\n\n');
}

export async function copiarPreparo(preparo: PreparoExame, clipboard: Pick<Clipboard, 'writeText'> | undefined): Promise<void> {
  if (!clipboard?.writeText) throw new Error('Área de transferência indisponível.');
  await clipboard.writeText(formatarPreparo(preparo));
}
