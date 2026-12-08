import { z } from 'zod';
import { dadosIniciaisDemo } from '../data/acessoSigexDemo';
import { catalogoPreparos, type PreparoExame } from '../data/catalogoPreparos';
import { definicoesExames, registrarExame, type DefinicaoExame } from '../data/examesConfiguraveis';
import { pode, type Capacidade, type SessaoSigex } from './acessoSigex';

export const chavePreparo = (sistema: PreparoExame['sistema'], codigo: string, contexto?: string): string =>
  JSON.stringify(contexto === undefined ? [sistema, codigo] : [sistema, codigo, contexto]);

type ExameCatalogo = DefinicaoExame;
export type EstadoVersao = 'rascunho' | 'aguardando' | 'autorizada' | 'vigente' | 'anterior' | 'substituida' | 'desativada';
export type SituacaoCatalogo = EstadoVersao | 'sem_preparo';
export interface VersaoPreparo extends PreparoExame {
  id: string;
  numero: number;
  tipo: 'instrucoes' | 'sem_preparo_explicito';
  estado: EstadoVersao;
  autoraId: string | null;
  motivo: string;
  criadaEm?: string;
  alteradoEm?: string;
  alteradoPor?: string;
  autorizadaPor?: string;
  autorizadaEm?: string;
}

export const rotulosSituacao: Record<SituacaoCatalogo, string> = {
  rascunho: 'Rascunho', aguardando: 'Aguardando validação', autorizada: 'Autorizada sinteticamente',
  vigente: 'Vigente', anterior: 'Anterior', substituida: 'Substituída antes da publicação',
  desativada: 'Desativada', sem_preparo: 'Sem preparo vigente',
};

const alvo = {
  chave: z.string().min(1),
  setorId: z.string().min(1),
  revisao: z.number().int().positive(),
  motivo: z.string().trim().min(1).max(300),
};
const comandoRascunho = z.object({
  ...alvo,
  tipo: z.enum(['instrucoes', 'sem_preparo_explicito']),
  texto: z.string().max(12000).refine(valor => Boolean(valor.trim())),
  recomendacoes: z.string().max(6000).optional(),
  fonte: z.string().trim().min(1).max(240),
}).strict();
const comando = z.object({
  ...alvo, versaoId: z.string().min(1),
  acao: z.enum(['solicitar_validacao', 'autorizar_sinteticamente', 'publicar', 'desativar']),
}).strict();

export type AcaoPreparo = z.infer<typeof comando>['acao'];
export const rotulosAcaoPreparo: Record<AcaoPreparo, string> = {
  solicitar_validacao: 'Enviar para validação',
  autorizar_sinteticamente: 'Aplicar autorização sintética',
  publicar: 'Publicar versão',
  desativar: 'Desativar preparo',
};

interface EventoPreparo {
  id: string;
  chave: string;
  setorId: string;
  acao: AcaoPreparo | 'salvar_rascunho';
  atorId: string;
  horario: string;
  motivo: string;
  anterior: VersaoPreparo[];
  novo: VersaoPreparo[];
}

export interface RegistroPreparo {
  revisao: number;
  versoes: VersaoPreparo[];
  eventos: EventoPreparo[];
}

const sementes = new Map(catalogoPreparos.map(preparo => [
  chavePreparo(preparo.sistema, preparo.codigo, preparo.contexto), preparo,
]));
const definicoes: ExameCatalogo[] = Array.from(sementes, ([chave, { sistema, codigo, nomeExame, contexto }]) =>
  ({ chave, sistema, codigo, nomeExame, contexto, cadastro: 'semente' as const }));
definicoes.push({
  sistema: 'AGHU', codigo: 'DEMC3', nomeExame: 'Exame demonstrativo C', chave: chavePreparo('AGHU', 'DEMC3'), cadastro: 'semente',
});
const exames = new Map(definicoes.map(exame => [exame.chave, exame]));
function incluirDefinicao(exame: DefinicaoExame): void {
  if (exames.has(exame.chave)) return;
  exames.set(exame.chave, exame);
  registrarExame(exame);
}
const transicoes = {
  solicitar_validacao: { anterior: 'rascunho', novo: 'aguardando' },
  autorizar_sinteticamente: { anterior: 'aguardando', novo: 'autorizada' },
  publicar: { anterior: 'autorizada', novo: 'vigente' },
  desativar: { anterior: 'vigente', novo: 'desativada' },
} as const;
const normalizar = (texto: string) => texto.trim().toLowerCase().normalize('NFD').replace(/\p{M}/gu, '');
const copiarVersoes = (versoes: readonly VersaoPreparo[]) => versoes.map(versao => ({ ...versao }));
const emValidacao = (versao: VersaoPreparo) => ['rascunho', 'aguardando', 'autorizada'].includes(versao.estado);

export function criarCatalogoConfiguravel(registros = new Map<string, RegistroPreparo>()) {
  const sincronizarDefinicoes = () => definicoesExames.forEach(incluirDefinicao);
  sincronizarDefinicoes();
  const indice = (setorId: string, chave: string) => JSON.stringify([setorId, chave]);

  function consultar(setorId: string, chave: string): RegistroPreparo {
    const existente = registros.get(indice(setorId, chave));
    if (existente) return existente;
    const semente = setorId === dadosIniciaisDemo.setorId ? sementes.get(chave) : undefined;
    const versoes: VersaoPreparo[] = semente ? [{
      ...semente, id: 'f03:' + chave, numero: 1, tipo: 'instrucoes', estado: 'vigente',
      autoraId: null, motivo: 'Semente sintética homologada na F03',
    }] : [];
    return { revisao: 1, versoes, eventos: [] };
  }

  function escopo(sessao: SessaoSigex | null, capacidade: Capacidade, setorId = sessao?.setorId) {
    return setorId && pode(sessao, capacidade, { setorId }) ? setorId : null;
  }

  type AlvoPreparo = z.infer<z.ZodObject<typeof alvo>>;

  function prepararComando(sessao: SessaoSigex | null, dados: AlvoPreparo) {
    const exame = exames.get(dados.chave);
    if (!sessao || !exame || !escopo(sessao, 'preparo.configurar', dados.setorId)) {
      throw new Error('Exame indisponível para configuração nesta sessão.');
    }
    const registro = consultar(dados.setorId, dados.chave);
    if (registro.revisao !== dados.revisao) throw new Error('A revisão mudou. Confira o preparo novamente.');
    return { exame, registro, atorId: sessao.identidadeId, horario: new Date().toISOString() };
  }

  function registrar(dados: AlvoPreparo, registro: RegistroPreparo,
    versoes: VersaoPreparo[], acao: EventoPreparo['acao'], atorId: string, horario: string): void {
    const alteradas = versoes.filter((versao, indice) => versao !== registro.versoes[indice]);
    const idsAlterados = new Set(alteradas.map(versao => versao.id));
    const evento: EventoPreparo = {
      id: crypto.randomUUID(), chave: dados.chave, setorId: dados.setorId, acao, atorId, horario,
      motivo: dados.motivo, anterior: copiarVersoes(registro.versoes.filter(versao => idsAlterados.has(versao.id))),
      novo: copiarVersoes(alteradas),
    };
    registros.set(indice(dados.setorId, dados.chave),
      { revisao: registro.revisao + 1, versoes, eventos: [...registro.eventos, evento] });
  }

  return {
    cadastrarExame(sessao: SessaoSigex | null, entrada: unknown) {
      const schema = z.object({ sistema: z.enum(['AGHU', 'local']), codigo: z.string().trim().min(1).max(80),
        nomeExame: z.string().trim().min(1).max(240), contexto: z.string().trim().min(1).max(160).optional() }).strict();
      const resultado = schema.safeParse(entrada);
      const setorId = escopo(sessao, 'preparo.configurar');
      if (!resultado.success || !setorId) throw new Error('Informe origem, código e nome do exame válidos.');
      const dados = resultado.data;
      const chave = chavePreparo(dados.sistema, dados.codigo, dados.contexto);
      const existente = exames.get(chave);
      if (existente) {
        if (existente.nomeExame !== dados.nomeExame) throw new Error('Este código, origem e contexto já estão associados a outro nome.');
        return chave;
      }
      incluirDefinicao({ ...dados, chave, cadastro: 'manual' });
      return chave;
    },
    registrarImportados(examesImportados: readonly { codigo: string; nome: string | null }[]) {
      for (const item of examesImportados) {
        if (!item.codigo.trim() || !item.nome?.trim()) continue;
        const chave = chavePreparo('AGHU', item.codigo);
        const existente = exames.get(chave);
        if (existente && existente.nomeExame !== item.nome) continue;
        if (!existente) incluirDefinicao({ sistema: 'AGHU', codigo: item.codigo, nomeExame: item.nome, chave,
          cadastro: 'importacao_confirmada' });
      }
    },
    buscar(sessao: SessaoSigex | null, filtros: { busca?: string; situacao?: SituacaoCatalogo } = {}) {
      sincronizarDefinicoes();
      const setorId = escopo(sessao, 'preparo.configurar');
      if (!setorId) return [];
      const termo = normalizar(filtros.busca ?? '');
      return Array.from(exames.values()).filter(item => [item.codigo, item.nomeExame].some(campo => normalizar(campo).includes(termo)))
        .flatMap(exame => {
          const { versoes } = consultar(setorId, exame.chave);
          const vigente = versoes.find(versao => versao.estado === 'vigente');
          const ultima = versoes.at(-1);
          const situacao: SituacaoCatalogo = ultima?.estado ?? 'sem_preparo';
          const filtro = filtros.situacao;
          if (filtro && !(filtro === 'sem_preparo' ? !vigente : filtro === 'vigente' ? vigente : filtro === situacao)) return [];
          return [{ ...exame, situacao, vigente: vigente && { ...vigente }, ultima: ultima && { ...ultima } }];
        });
    },
    detalhar(sessao: SessaoSigex | null, chave: string) {
      sincronizarDefinicoes();
      const setorId = escopo(sessao, 'preparo.configurar');
      const exame = exames.get(chave);
      if (!setorId || !exame) return null;
      const { revisao, versoes, eventos } = consultar(setorId, chave);
      return { exame: { ...exame }, setorId, revisao, versoes: copiarVersoes(versoes),
        eventos: eventos.map(evento => ({ ...evento, anterior: copiarVersoes(evento.anterior), novo: copiarVersoes(evento.novo) })) };
    },
    lerVigente(sessao: SessaoSigex | null, chave: string, setor?: string): PreparoExame | undefined {
      sincronizarDefinicoes();
      const setorId = escopo(sessao, 'preparo.copiar', setor);
      if (!setorId || !exames.has(chave)) return undefined;
      const vigente = consultar(setorId, chave).versoes.find(versao => versao.estado === 'vigente');
      if (!vigente) return undefined;
      const { sistema, codigo, contexto, nomeExame, instrucoes, recomendacoes, fonte, validacao, tipo, numero } = vigente;
      return { sistema, codigo, contexto, nomeExame, instrucoes, recomendacoes, fonte, validacao, tipo, numero };
    },
    salvarRascunho(sessao: SessaoSigex | null, entrada: unknown): string {
      const resultado = comandoRascunho.safeParse(entrada);
      if (!resultado.success) throw new Error('Informe o tipo, o texto, a fonte e o motivo da alteração.');
      const dados = resultado.data;
      const { exame, registro, atorId, horario } = prepararComando(sessao, dados);
      const ultima = registro.versoes.at(-1);
      if (ultima && (emValidacao(ultima) || ultima.estado === 'vigente')
          && ultima.instrucoes === dados.texto && ultima.tipo === dados.tipo
          && ultima.fonte === dados.fonte && ultima.recomendacoes === (dados.recomendacoes || undefined)) {
        throw new Error('Já existe uma versão idêntica para este exame.');
      }
      const novo: VersaoPreparo = {
        ...exame, id: crypto.randomUUID(), numero: (ultima?.numero ?? 0) + 1,
        tipo: dados.tipo, estado: 'rascunho', instrucoes: dados.texto, recomendacoes: dados.recomendacoes || undefined,
        fonte: dados.fonte, validacao: 'demonstrativo', autoraId: atorId, motivo: dados.motivo,
        criadaEm: horario, alteradoEm: horario, alteradoPor: atorId,
      };
      const versoes = registro.versoes.map(item =>
        item === ultima && emValidacao(item)
          ? { ...item, estado: 'substituida' as const, alteradoEm: horario, alteradoPor: atorId }
          : item);
      registrar(dados, registro, [...versoes, novo], 'salvar_rascunho', atorId, horario);
      return novo.id;
    },
    transicionar(sessao: SessaoSigex | null, entrada: unknown): void {
      const resultado = comando.safeParse(entrada);
      if (!resultado.success) throw new Error('Informe o motivo e uma operação válida.');
      const dados = resultado.data;
      const { registro, atorId, horario } = prepararComando(sessao, dados);
      const versao = registro.versoes.find(item => item.id === dados.versaoId);
      const transicao = transicoes[dados.acao];
      if (!versao || versao.estado !== transicao.anterior
          || (dados.acao !== 'desativar' && versao !== registro.versoes.at(-1))
          || (dados.acao === 'publicar' && !versao.autorizadaPor)) {
        throw new Error(dados.acao === 'publicar' ? 'A versão precisa de autorização sintética vigente.' :
          'A situação da versão não permite esta operação.');
      }
      const versoes = registro.versoes.map(item => {
        if (item.id === versao.id) return {
          ...item, estado: transicao.novo, alteradoEm: horario, alteradoPor: atorId,
          ...(dados.acao === 'autorizar_sinteticamente' ? { autorizadaPor: atorId, autorizadaEm: horario } : {}),
        };
        if (dados.acao === 'publicar' && item.estado === 'vigente') {
          return { ...item, estado: 'anterior' as const, alteradoEm: horario, alteradoPor: atorId };
        }
        return item;
      });
      registrar(dados, registro, versoes, dados.acao, atorId, horario);
    },
  };
}
