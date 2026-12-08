import { z } from 'zod';
import { pode, type SessaoSigex } from './acessoSigex';
import { calcularPrioridade, esquemaPesos, esquemaValores, ordenarPorPrioridade, pesosIniciais, regraSintetica,
  type PesosPrioridade, type ProtocoloAvaliavel, type ResultadoProtocolo } from './prioridade';

export interface VersaoPrioridade {
  id: string;
  setorId: string;
  versao: number;
  revisao: number;
  pesos: PesosPrioridade;
  regras: typeof regraSintetica;
  autoraId: string | null;
  publicadaEm?: string;
  motivo: string;
  situacao: 'vigente' | 'anterior';
}

interface ComparacaoProtocolo {
  id: string;
  protocolo: string;
  fila: 'Marcação' | 'Espera';
  atual: number;
  proposta: number;
  resultadoAtual: ResultadoProtocolo;
  resultadoProposta: ResultadoProtocolo;
}

interface EventoPrioridade {
  id: string;
  setorId: string;
  autoraId: string;
  horario: string;
  motivo: string;
  anterior: VersaoPrioridade;
  nova: VersaoPrioridade;
  resultados: ComparacaoProtocolo[];
}

export interface RegistroSetorial {
  versoes: VersaoPrioridade[];
  eventos: EventoPrioridade[];
}

const alvo = {
  setorId: z.string().min(1), revisao: z.number().int().positive(), pesos: esquemaPesos,
};
const simulacao = z.object({ ...alvo, valores: esquemaValores.optional() }).strict();
const publicacao = z.object({
  ...alvo, confirmada: z.literal(true), motivo: z.string().trim().min(1).max(300),
}).strict();

const copiarVersao = (versao: VersaoPrioridade): VersaoPrioridade => ({ ...versao, pesos: { ...versao.pesos } });
const copiarResultado = (resultado: ResultadoProtocolo): ResultadoProtocolo => ({
  ...resultado, itens: resultado.itens.map(item => ({ ...item, resultado: item.resultado && {
    ...item.resultado, faltantes: [...item.resultado.faltantes], contribuicoes: { ...item.resultado.contribuicoes },
  } })),
});

export function criarRegistroPrioridade(registros = new Map<string, RegistroSetorial>()) {
  function registroDoSetor(setorId: string): RegistroSetorial {
    return registros.get(setorId) ?? { eventos: [], versoes: [{
      id: setorId + ':prioridade:1', setorId, versao: 1, revisao: 1, pesos: { ...pesosIniciais },
      regras: regraSintetica, autoraId: null, motivo: 'Configuração inicial sintética', situacao: 'vigente',
    }] };
  }

  function preparar(sessao: SessaoSigex | null, setorId: string, revisao: number) {
    if (!sessao || !pode(sessao, 'prioridade.configurar', { setorId })) {
      throw new Error('Configuração indisponível para esta sessão.');
    }
    const registro = registroDoSetor(setorId);
    const vigente = registro.versoes[registro.versoes.length - 1];
    if (vigente.revisao !== revisao) throw new Error('A revisão mudou. Simule novamente com a configuração vigente.');
    return { registro, vigente, autoraId: sessao.identidadeId };
  }

  function compararFila(fila: readonly ProtocoloAvaliavel[], nome: ComparacaoProtocolo['fila'],
    vigente: VersaoPrioridade, pesos: PesosPrioridade): ComparacaoProtocolo[] {
    const atual = ordenarPorPrioridade(fila, vigente.pesos, vigente.versao);
    const proposta = ordenarPorPrioridade(fila, pesos, vigente.versao + 1);
    const porId = (itens: typeof atual) => new Map(itens.map((item, indice) => [item.solicitacao.id, { ...item, posicao: indice + 1 }]));
    const atuais = porId(atual);
    const propostas = porId(proposta);
    return fila.flatMap(solicitacao => {
      const antes = atuais.get(solicitacao.id);
      const depois = propostas.get(solicitacao.id);
      if (!antes?.resultado.elegivel || !depois) return [];
      return [{ id: solicitacao.id, protocolo: solicitacao.codigoExterno ?? solicitacao.id,
        fila: nome, atual: antes.posicao, proposta: depois.posicao, resultadoAtual: antes.resultado, resultadoProposta: depois.resultado }];
    });
  }

  function comparar(marcacao: readonly ProtocoloAvaliavel[], espera: readonly ProtocoloAvaliavel[],
    vigente: VersaoPrioridade, pesos: PesosPrioridade) {
    return [...compararFila(marcacao, 'Marcação', vigente, pesos), ...compararFila(espera, 'Espera', vigente, pesos)];
  }

  return {
    ordenar<T extends ProtocoloAvaliavel>(sessao: SessaoSigex | null, fila: readonly T[]) {
      if (!sessao?.setorId || !pode(sessao, 'fila.operar', { setorId: sessao.setorId })) return [];
      const { versoes } = registroDoSetor(sessao.setorId);
      const vigente = versoes[versoes.length - 1];
      return ordenarPorPrioridade(fila, vigente.pesos, vigente.versao);
    },
    consultar(sessao: SessaoSigex | null) {
      if (!sessao?.setorId || !pode(sessao, 'prioridade.configurar', { setorId: sessao.setorId })) return null;
      const { versoes, eventos } = registroDoSetor(sessao.setorId);
      return {
        vigente: copiarVersao(versoes[versoes.length - 1]), versoes: versoes.map(copiarVersao),
        eventos: eventos.map(evento => ({
          ...evento, anterior: copiarVersao(evento.anterior), nova: copiarVersao(evento.nova),
          resultados: evento.resultados.map(item => ({ ...item,
            resultadoAtual: copiarResultado(item.resultadoAtual), resultadoProposta: copiarResultado(item.resultadoProposta) })),
        })),
      };
    },
    simular(sessao: SessaoSigex | null, entrada: unknown, marcacao: readonly ProtocoloAvaliavel[], espera: readonly ProtocoloAvaliavel[] = []) {
      const resultado = simulacao.safeParse(entrada);
      if (!resultado.success) throw new Error('Informe pesos inteiros que somem 100% e valores normalizados válidos.');
      const { setorId, revisao, pesos, valores = {} } = resultado.data;
      const { vigente } = preparar(sessao, setorId, revisao);
      const ordenacao = comparar(marcacao, espera, vigente, pesos);
      const comparavel = (['Marcação', 'Espera'] as const).some(fila => ordenacao.filter(item =>
        item.fila === fila && item.resultadoAtual.pontuacao !== null && item.resultadoProposta.pontuacao !== null).length >= 2);
      return {
        atual: calcularPrioridade(vigente.pesos, valores), proposta: calcularPrioridade(pesos, valores),
        ordenacao, comparavel,
      };
    },
    publicar(sessao: SessaoSigex | null, entrada: unknown, marcacao: readonly ProtocoloAvaliavel[],
      espera: readonly ProtocoloAvaliavel[] = []): void {
      const resultado = publicacao.safeParse(entrada);
      if (!resultado.success) throw new Error('Verifique os pesos, informe o motivo e confirme a publicação.');
      const { setorId, revisao, pesos, motivo } = resultado.data;
      const { registro, vigente, autoraId } = preparar(sessao, setorId, revisao);
      if (pesos.sid === vigente.pesos.sid && pesos.localizacao === vigente.pesos.localizacao
          && pesos.especialidade === vigente.pesos.especialidade) throw new Error('Esta configuração já está vigente.');
      const horario = new Date().toISOString();
      const nova: VersaoPrioridade = { ...vigente, id: crypto.randomUUID(), pesos,
        versao: vigente.versao + 1, revisao: vigente.revisao + 1, autoraId, publicadaEm: horario, motivo };
      const evento: EventoPrioridade = {
        id: crypto.randomUUID(), setorId, autoraId, horario, motivo, anterior: vigente, nova,
        resultados: comparar(marcacao, espera, vigente, pesos),
      };
      registros.set(setorId, { versoes: [...registro.versoes.slice(0, -1), { ...vigente, situacao: 'anterior' }, nova],
        eventos: [...registro.eventos, evento] });
    },
  };
}
