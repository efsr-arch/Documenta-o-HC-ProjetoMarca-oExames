import { AVISO_PREPARO_DEMONSTRATIVO, DECLARACAO_SEM_PREPARO, type PreparoExame } from '../data/catalogoPreparos';
import type { SolicitacaoFila } from '../types/solicitacao';

interface ExameParaPreparo {
  id: string;
  codigo?: string;
  nome: string;
  preparo?: PreparoExame;
}

export type ResolverPreparo = (sistema: PreparoExame['sistema'], codigo: string, contexto?: string) => PreparoExame | undefined;

export function examesParaPreparo(
  solicitacao: Pick<SolicitacaoFila, 'id' | 'exame' | 'exames' | 'codigoPreparoLocal' | 'contextoPreparo'>,
  resolver: ResolverPreparo,
): ExameParaPreparo[] {
  if (solicitacao.exames?.length) {
    return solicitacao.exames.map(exame => {
      const contextoSolicitacao = solicitacao.contextoPreparo;
      const contextoItem = exame.contextoPreparo;
      const conflito = contextoSolicitacao !== undefined && contextoItem !== undefined && contextoSolicitacao !== contextoItem;
      return {
        id: exame.id,
        codigo: exame.codigo,
        nome: exame.nome || 'Descrição não informada',
        preparo: conflito ? undefined : resolver('AGHU', exame.codigo, contextoItem ?? contextoSolicitacao),
      };
    });
  }
  return [{
    id: solicitacao.id,
    nome: solicitacao.exame,
    preparo: solicitacao.codigoPreparoLocal ? resolver('local', solicitacao.codigoPreparoLocal, solicitacao.contextoPreparo) : undefined,
  }];
}

export function formatarPreparo(preparo: PreparoExame): string {
  const blocos = ['Preparo do exame — ' + preparo.nomeExame];
  if (preparo.tipo === 'sem_preparo_explicito') blocos.push(DECLARACAO_SEM_PREPARO);
  blocos.push(preparo.instrucoes);
  if (preparo.validacao === 'demonstrativo') blocos.unshift(AVISO_PREPARO_DEMONSTRATIVO);
  if (preparo.recomendacoes) blocos.push('Recomendações\n' + preparo.recomendacoes);
  return blocos.join('\n\n');
}

export async function copiarPreparo(preparo: PreparoExame, clipboard: Pick<Clipboard, 'writeText'> | undefined): Promise<void> {
  if (!clipboard?.writeText) throw new Error('Área de transferência indisponível.');
  await clipboard.writeText(formatarPreparo(preparo));
}
