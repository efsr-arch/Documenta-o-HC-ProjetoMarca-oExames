import { z } from 'zod';
import type { AtribuicaoFila, SolicitacaoFila } from '../types/solicitacao';
import { pode, type SessaoSigex } from './acessoSigex';
import { motivoOperacao, type MarcadoraEquipe } from './equipeDemo';

export interface EventoRedistribuicao {
  id: string;
  setorId: string;
  solicitacaoId: string;
  atorId: string;
  horario: string;
  motivo: string;
  anterior: AtribuicaoFila & { nome: string };
  novo: AtribuicaoFila & { nome: string };
}

const comandoRedistribuicao = z.object({
  solicitacaoId: z.string().min(1),
  origemVinculoId: z.string().min(1),
  destinoId: z.string().min(1),
  revisao: z.number().int().positive(),
  motivo: motivoOperacao,
}).strict();

const aberta = (item: SolicitacaoFila) => ['Pendente', 'Em análise'].includes(item.situacao);

export function criarRegistroRedistribuicao(eventos: EventoRedistribuicao[]) {
  function projetar(setorId: string, solicitacoes: readonly SolicitacaoFila[]): SolicitacaoFila[] {
    const ultimas = new Map<string, EventoRedistribuicao>();
    for (const evento of eventos) {
      if (evento.setorId === setorId) ultimas.set(evento.solicitacaoId, evento);
    }
    return solicitacoes.map(item => {
      const alteracao = ultimas.get(item.id);
      if (!item.atribuicao || !alteracao) return item;
      const { vinculoId, revisao, nome } = alteracao.novo;
      return { ...item, responsavel: nome, atribuicao: { vinculoId, revisao } };
    });
  }

  return {
    projetar,
    listarAtribuidas(sessao: SessaoSigex | null, solicitacoes: readonly SolicitacaoFila[],
      equipe: readonly MarcadoraEquipe[], vinculoId: string) {
      if (!sessao?.setorId || !pode(sessao, 'equipe.gerenciar')
          || !equipe.some(item => item.id === vinculoId && item.perfil === 'marcadora' && item.setorId === sessao.setorId)) return [];
      return projetar(sessao.setorId, solicitacoes).flatMap(item => {
        const atribuicao = item.atribuicao;
        if (!atribuicao || atribuicao.vinculoId !== vinculoId || !aberta(item)) return [];
        return [{ id: item.id, protocolo: item.codigoExterno ?? item.id, exame: item.exame,
          situacao: item.situacao, revisao: atribuicao.revisao }];
      });
    },
    redistribuir(sessao: SessaoSigex | null, solicitacoes: readonly SolicitacaoFila[],
      equipe: readonly MarcadoraEquipe[], entrada: unknown): void {
      const validado = comandoRedistribuicao.safeParse(entrada);
      if (!validado.success) throw new Error('Informe um destino válido e o motivo.');
      if (!sessao?.setorId || !pode(sessao, 'equipe.gerenciar')) throw new Error('Redistribuição indisponível para esta sessão.');
      const { solicitacaoId, origemVinculoId, destinoId, revisao, motivo } = validado.data;
      const item = projetar(sessao.setorId, solicitacoes).find(solicitacao => solicitacao.id === solicitacaoId);
      if (!item?.atribuicao || !aberta(item)) throw new Error('Atribuição indisponível para redistribuição.');
      if (item.atribuicao.revisao !== revisao || item.atribuicao.vinculoId !== origemVinculoId) {
        throw new Error('A revisão da atribuição mudou. Confira a solicitação novamente.');
      }
      const marcadoraNoSetor = (vinculo: MarcadoraEquipe) =>
        vinculo.perfil === 'marcadora' && vinculo.setorId === sessao.setorId;
      const origem = equipe.find(vinculo => vinculo.id === origemVinculoId && marcadoraNoSetor(vinculo));
      if (!origem || origem.ativo) throw new Error('A responsável anterior deve estar inativa neste setor.');
      const destino = equipe.find(vinculo => vinculo.id === destinoId && vinculo.ativo && marcadoraNoSetor(vinculo));
      if (!destino) throw new Error('Selecione como destino uma marcadora ativa deste setor.');
      eventos.push({
        id: crypto.randomUUID(), setorId: sessao.setorId, solicitacaoId, atorId: sessao.identidadeId,
        horario: new Date().toISOString(), motivo,
        anterior: { ...item.atribuicao, nome: origem.nome },
        novo: { vinculoId: destino.id, revisao: revisao + 1, nome: destino.nome },
      });
    },
    eventosDoSetor(sessao: SessaoSigex | null): EventoRedistribuicao[] {
      return eventos.filter(evento => pode(sessao, 'equipe.gerenciar', evento))
        .map(evento => ({ ...evento, anterior: { ...evento.anterior }, novo: { ...evento.novo } }));
    },
  };
}
