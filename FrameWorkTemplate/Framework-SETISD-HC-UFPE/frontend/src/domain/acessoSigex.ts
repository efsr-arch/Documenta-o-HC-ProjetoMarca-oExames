export const nomesDosPerfis = {
  marcadora: 'Marcadora',
  coordenadora: 'Coordenadora',
  administrador: 'Administrador SETISD',
} as const;

export type PerfilSigex = keyof typeof nomesDosPerfis;

export interface SessaoSigex {
  identidadeId: string;
  perfil: PerfilSigex;
  setorId: string | null;
  modo: 'demonstracao' | 'institucional';
  ativo: boolean;
}

export interface RecursoSetorial {
  setorId: string | null;
}

const operacional = [
  'visao.operacional', 'fila.operar', 'solicitacao.ler', 'solicitacao.importar',
  'historico.operacional', 'preparo.copiar',
] as const;

const gestao = [
  'coordenacao.acessar', 'acesso.decidir', 'equipe.gerenciar',
  'preparo.configurar', 'prioridade.configurar', 'relatorio.gerencial',
] as const;

const tecnica = ['tecnica.acessar', 'indicador.agregado'] as const;
const porPerfil = {
  marcadora: operacional,
  coordenadora: [...operacional, ...gestao],
  administrador: [...tecnica, 'coordenadora.provisionar'],
} as const;

export type Capacidade = (typeof porPerfil)[PerfilSigex][number] | 'configuracao.institucional';

const setoriais: ReadonlySet<Capacidade> = new Set([...operacional, ...gestao]);
const institucionais: readonly Capacidade[] = [...tecnica, 'configuracao.institucional'];

/** Avalia a capacidade no contexto do vínculo e, quando informado, do recurso. */
export function pode(
  sessao: SessaoSigex | null,
  capacidade: Capacidade,
  recurso?: RecursoSetorial,
): boolean {
  if (!sessao?.ativo || !Object.hasOwn(porPerfil, sessao.perfil)) return false;

  if (sessao.modo === 'institucional') {
    return sessao.perfil === 'administrador'
      && institucionais.includes(capacidade);
  }

  if (sessao.modo !== 'demonstracao') return false;
  const permissoes: readonly Capacidade[] = porPerfil[sessao.perfil];
  if (!permissoes.includes(capacidade)) return false;
  return !setoriais.has(capacidade) || Boolean(sessao.setorId && (!recurso || sessao.setorId === recurso.setorId));
}
