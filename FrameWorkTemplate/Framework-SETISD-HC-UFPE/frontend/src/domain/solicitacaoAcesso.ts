import { z } from 'zod';
import { setoresDemo } from '../data/acessoSigexDemo';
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

export interface PedidoDeAcesso extends DadosSolicitacaoAcesso {
  id: string;
  situacao: 'pendente';
  revisao: number;
  solicitadoEm: string;
}

export function criarRegistroDePedidos(
  vinculada: (dados: DadosSolicitacaoAcesso) => boolean,
  pedidos: PedidoDeAcesso[] = [],
) {
  return {
    solicitar(entrada: unknown): string {
      const dados = formularioAcesso.parse(entrada);
      const duplicada = pedidos.some(pedido =>
        pedido.email === dados.email || pedido.identificacaoFuncional === dados.identificacaoFuncional);
      if (!duplicada && !vinculada(dados)) {
        pedidos.push({ ...dados, id: crypto.randomUUID(), situacao: 'pendente', revisao: 1, solicitadoEm: new Date().toISOString() });
      }
      return confirmacaoAcesso;
    },
    listarPendentes(sessao: SessaoSigex | null): readonly PedidoDeAcesso[] {
      return pedidos.filter(pedido => pode(sessao, 'acesso.decidir', pedido)).map(pedido => ({ ...pedido }));
    },
  };
}
