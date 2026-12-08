import { z } from 'zod';
import { identidadesDemo, lotacoesParaSolicitacaoDemo, setoresDemo, type VinculoDemo } from '../data/acessoSigexDemo';
import { limitarPagina } from '../data/paginacao';
import { pode, type SessaoSigex } from './acessoSigex';

export const dominioDemo = 'hc.example';
export const confirmacaoAcesso = 'Solicitação recebida para análise. O acesso depende da aprovação da coordenação.';

const textoNormalizado = z.string().transform(valor => valor.trim().normalize());

export const formularioAcesso = z.object({
  nome: textoNormalizado.pipe(z.string().min(1, 'Informe o nome completo.').max(120, 'Use até 120 caracteres.')
    .refine(valor => /\p{L}/u.test(valor) && !/\p{Cc}/u.test(valor), 'Informe um nome válido.')),
  email: z.string().trim().toLowerCase().max(254, 'Use até 254 caracteres.')
    .email('Informe um e-mail válido.')
    .refine(valor => valor.endsWith('@' + dominioDemo), 'Use um e-mail sintético do domínio ' + dominioDemo + '.'),
  identificacaoFuncional: textoNormalizado.pipe(z.string().toLowerCase().max(64, 'Use até 64 caracteres.')
    .regex(/^[\p{L}\p{N}][\p{L}\p{N}._-]*$/u, 'Informe uma identificação funcional válida.')),
  setorId: z.string().refine(id => setoresDemo.some(setor => setor.id === id), 'Selecione um setor.'),
}).strict();

export type DadosSolicitacaoAcesso = z.infer<typeof formularioAcesso>;

const decisoes = z.enum(['aprovado', 'recusado']);
const comandoDecisao = z.object({
  pedidoId: z.string().uuid(),
  revisao: z.number().int().positive(),
  decisao: decisoes,
  motivo: textoNormalizado.pipe(z.string().max(300)).optional(),
}).strict();

export type DecisaoAcesso = z.infer<typeof decisoes>;
export type SituacaoAcesso = 'pendente' | DecisaoAcesso;
export interface FiltrosAcesso {
  busca?: string;
  situacao?: SituacaoAcesso;
}

export interface PedidoDeAcesso extends DadosSolicitacaoAcesso {
  id: string;
  situacao: SituacaoAcesso;
  revisao: number;
  solicitadoEm: string;
  decididoPor?: string;
  decididoEm?: string;
  motivo?: string;
}

interface EventoDeAcesso {
  id: string;
  horario: string;
  atorId: string | null;
  origem: 'publica' | 'coordenacao';
  pedidoId: string;
  setorId: string;
  acao: 'solicitado' | DecisaoAcesso;
  motivo?: string;
  anterior: PedidoDeAcesso | null;
  novo: PedidoDeAcesso;
  vinculoNovo: VinculoDemo | null;
}

const pedidosPorPagina = 10;
const normalizarBusca = (valor: string) => valor.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');

function verificarIdentidade(pedido: PedidoDeAcesso): string {
  const id = pedido.identificacaoFuncional;
  if (!identidadesDemo.some(identidade => identidade.id === id)
      || pedido.email !== `${id}@${dominioDemo}`
      || lotacoesParaSolicitacaoDemo.get(id) !== pedido.setorId) {
    throw new Error('A identidade e a lotação não puderam ser verificadas no diretório sintético.');
  }
  return id;
}

export function criarRegistroDePedidos(
  vinculada: (dados: DadosSolicitacaoAcesso) => boolean,
  pedidos: PedidoDeAcesso[] = [],
  conceder?: (vinculo: VinculoDemo, ingressoEm: string) => void,
) {
  const eventos: EventoDeAcesso[] = [];
  const pedidosDoSetor = (sessao: SessaoSigex | null) =>
    pedidos.filter(pedido => pode(sessao, 'acesso.decidir', pedido));

  function prepararEvento(
    novo: PedidoDeAcesso, anterior: PedidoDeAcesso | null, vinculoNovo: VinculoDemo | null,
  ): EventoDeAcesso {
    return {
      id: crypto.randomUUID(),
      horario: novo.decididoEm ?? novo.solicitadoEm,
      atorId: novo.decididoPor ?? null,
      origem: anterior ? 'coordenacao' : 'publica',
      pedidoId: novo.id,
      setorId: novo.setorId,
      acao: novo.situacao === 'pendente' ? 'solicitado' : novo.situacao,
      motivo: novo.motivo,
      anterior: anterior && { ...anterior },
      novo: { ...novo },
      vinculoNovo: vinculoNovo && { ...vinculoNovo },
    };
  }

  return {
    solicitar(entrada: unknown): string {
      const dados = formularioAcesso.parse(entrada);
      const duplicada = pedidos.some(pedido =>
        pedido.email === dados.email || pedido.identificacaoFuncional === dados.identificacaoFuncional);
      if (!duplicada && !vinculada(dados)) {
        const pedido: PedidoDeAcesso = {
          ...dados, id: crypto.randomUUID(), situacao: 'pendente', revisao: 1, solicitadoEm: new Date().toISOString(),
        };
        const evento = prepararEvento(pedido, null, null);
        pedidos.push(pedido);
        eventos.push(evento);
      }
      return confirmacaoAcesso;
    },
    listarPendentes(sessao: SessaoSigex | null): readonly PedidoDeAcesso[] {
      return pedidosDoSetor(sessao).filter(pedido => pedido.situacao === 'pendente').map(pedido => ({ ...pedido }));
    },
    listarEventos(sessao: SessaoSigex | null, pedidoId: string): readonly EventoDeAcesso[] {
      return eventos.filter(evento => evento.pedidoId === pedidoId && pode(sessao, 'acesso.decidir', evento))
        .map(evento => ({
          ...evento, anterior: evento.anterior && { ...evento.anterior }, novo: { ...evento.novo },
          vinculoNovo: evento.vinculoNovo && { ...evento.vinculoNovo },
        }));
    },
    listarPedidos(sessao: SessaoSigex | null, filtros: FiltrosAcesso = {}, pagina = 1) {
      const setor = pedidosDoSetor(sessao);
      const busca = normalizarBusca(filtros.busca ?? '');
      const filtrados = setor.filter(pedido =>
        (!filtros.situacao || pedido.situacao === filtros.situacao)
        && [pedido.nome, pedido.email, pedido.identificacaoFuncional].some(campo => normalizarBusca(campo).includes(busca)));
      const totalPaginas = Math.max(1, Math.ceil(filtrados.length / pedidosPorPagina));
      const inicio = (limitarPagina(pagina, totalPaginas) - 1) * pedidosPorPagina;
      return {
        totalPendentes: setor.filter(pedido => pedido.situacao === 'pendente').length,
        totalPaginas,
        pedidos: filtrados.slice(inicio, inicio + pedidosPorPagina).map(pedido => ({ ...pedido })),
      };
    },
    decidirPedido(sessao: SessaoSigex | null, entrada: unknown): void {
      const resultado = comandoDecisao.safeParse(entrada);
      if (!resultado.success) throw new Error('Os dados da decisão são inválidos.');
      const { pedidoId, revisao, decisao, motivo } = resultado.data;
      const indice = pedidos.findIndex(pedido => pedido.id === pedidoId);
      const pedido = pedidos[indice];
      if (!sessao || !pedido || !pode(sessao, 'acesso.decidir', pedido)) {
        throw new Error('Acesso à solicitação indisponível para esta sessão.');
      }
      if (pedido.revisao !== revisao) throw new Error('A revisão mudou. Confira a solicitação novamente.');
      if (pedido.situacao !== 'pendente') throw new Error('Esta solicitação já foi decidida.');
      if (decisao === 'recusado' && !motivo) throw new Error('Informe o motivo da recusa.');
      const atualizado: PedidoDeAcesso = {
        ...pedido, situacao: decisao, revisao: revisao + 1,
        decididoPor: sessao.identidadeId, decididoEm: new Date().toISOString(), motivo: motivo || undefined,
      };
      let vinculoNovo: VinculoDemo | null = null;
      if (decisao === 'aprovado') {
        const identidadeId = verificarIdentidade(pedido);
        if (vinculada(pedido)) throw new Error('A identidade já possui vínculo. Nenhuma alteração foi realizada.');
        vinculoNovo = { identidadeId, perfil: 'marcadora', setorId: pedido.setorId, ativo: true };
      }
      const evento = prepararEvento(atualizado, pedido, vinculoNovo);
      if (vinculoNovo) {
        if (!conceder) throw new Error('O registro de vínculos está indisponível.');
        conceder(vinculoNovo, evento.horario);
      }
      pedidos[indice] = atualizado;
      eventos.push(evento);
    },
  };
}
