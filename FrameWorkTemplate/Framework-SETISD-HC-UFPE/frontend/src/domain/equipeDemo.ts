import { z } from 'zod';
import { idVinculoDemo, identidadesDemo, type VinculoDemo } from '../data/acessoSigexDemo';
import { limitarPagina } from '../data/paginacao';
import { pode, type SessaoSigex } from './acessoSigex';
import { dominioDemo } from './solicitacaoAcesso';

export interface VinculoEquipe extends VinculoDemo {
  id: string;
  revisao: number;
  ingressoEm?: string;
}

export interface MarcadoraEquipe extends VinculoEquipe {
  nome: string;
  usuario: string;
  email: string;
}

export interface FiltrosEquipe {
  busca?: string;
  situacao?: 'ativa' | 'inativa';
}

const acaoEquipe = z.enum(['desativar', 'reativar']);
export type AcaoEquipe = z.infer<typeof acaoEquipe>;
export const motivoOperacao = z.string().trim().min(1).max(300);
const comandoEquipe = z.object({
  vinculoId: z.string().min(1),
  revisao: z.number().int().positive(),
  acao: acaoEquipe,
  motivo: motivoOperacao,
}).strict();

export function criarVinculoEquipe(vinculo: VinculoDemo, ingressoEm?: string): VinculoEquipe {
  return { ...vinculo, id: idVinculoDemo(vinculo.identidadeId), revisao: 1, ingressoEm };
}

const normalizar = (texto: string) => texto.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');

export function criarRegistroEquipe(vinculos: VinculoEquipe[]) {
  const trilha: {
    id: string;
    atorId: string;
    horario: string;
    acao: AcaoEquipe;
    motivo: string;
    anterior: VinculoEquipe;
    novo: VinculoEquipe;
  }[] = [];

  function emEscopo(sessao: SessaoSigex | null, vinculo: VinculoEquipe): boolean {
    return vinculo.perfil === 'marcadora' && pode(sessao, 'equipe.gerenciar', vinculo);
  }

  function dadosMarcadora(vinculo: VinculoEquipe): MarcadoraEquipe | null {
    const identidade = identidadesDemo.find(item => item.id === vinculo.identidadeId);
    return identidade ? { ...vinculo, nome: identidade.nome, usuario: identidade.usuario,
      email: identidade.id + '@' + dominioDemo } : null;
  }

  function marcadorasDoSetor(sessao: SessaoSigex | null): MarcadoraEquipe[] {
    return vinculos.filter(vinculo => emEscopo(sessao, vinculo)).flatMap(vinculo => {
      const marcadora = dadosMarcadora(vinculo);
      return marcadora ? [marcadora] : [];
    });
  }

  return {
    listar(sessao: SessaoSigex | null, filtros: FiltrosEquipe = {}, pagina = 1) {
      const equipe = marcadorasDoSetor(sessao);
      const termo = normalizar(filtros.busca ?? '');
      const filtradas = equipe.filter(item =>
        (!filtros.situacao || item.ativo === (filtros.situacao === 'ativa'))
        && [item.nome, item.usuario, item.identidadeId, item.email].some(campo => normalizar(campo).includes(termo)));
      const porPagina = 10;
      const totalPaginas = Math.max(1, Math.ceil(filtradas.length / porPagina));
      const inicio = (limitarPagina(pagina, totalPaginas) - 1) * porPagina;
      const ativas = equipe.filter(item => item.ativo).length;
      return { marcadoras: filtradas.slice(inicio, inicio + porPagina), totalPaginas,
        total: equipe.length, ativas, inativas: equipe.length - ativas };
    },
    marcadorasDoSetor,
    alterar(sessao: SessaoSigex | null, entrada: unknown): void {
      const resultado = comandoEquipe.safeParse(entrada);
      if (!resultado.success) throw new Error('Informe uma operação válida e o motivo.');
      const { vinculoId, revisao, acao, motivo } = resultado.data;
      const indice = vinculos.findIndex(vinculo => vinculo.id === vinculoId);
      const anterior = vinculos[indice];
      if (!sessao || !anterior || !emEscopo(sessao, anterior) || !dadosMarcadora(anterior)) {
        throw new Error('Vínculo indisponível para esta sessão.');
      }
      if (anterior.revisao !== revisao) throw new Error('A revisão mudou. Confira o vínculo novamente.');
      const ativo = acao === 'reativar';
      if (anterior.ativo === ativo) throw new Error('A situação atual não permite essa operação.');
      const novo = { ...anterior, ativo, revisao: revisao + 1 };
      const evento = { id: crypto.randomUUID(), atorId: sessao.identidadeId,
        horario: new Date().toISOString(), acao, motivo, anterior: { ...anterior }, novo: { ...novo } };
      vinculos[indice] = novo;
      trilha.push(evento);
    },
    eventos(sessao: SessaoSigex | null, vinculoId: string) {
      return trilha.filter(item => item.novo.id === vinculoId && emEscopo(sessao, item.novo))
        .map(item => ({ ...item, anterior: { ...item.anterior }, novo: { ...item.novo } }));
    },
  };
}
