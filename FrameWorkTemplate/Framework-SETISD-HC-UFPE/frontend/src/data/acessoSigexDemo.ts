import type { RecursoSetorial, SessaoSigex } from '../domain/acessoSigex';

export const dadosIniciaisDemo = { setorId: 'setor-demo-a' } as const satisfies RecursoSetorial;

export const setoresDemo = [
  { id: dadosIniciaisDemo.setorId, nome: 'Setor sintético A' },
  { id: 'setor-demo-b', nome: 'Setor sintético B' },
] as const;

export const identidadesDemo = [
  { id: 'demo-marcadora', nome: 'Marcadora A' },
  { id: 'demo-coordenadora', nome: 'Coordenadora A' },
  { id: 'demo-setisd', nome: 'Administrador SETISD' },
  { id: 'demo-marcadora-b', nome: 'Marcadora B' },
  { id: 'demo-inativa', nome: 'Marcadora inativa' },
  { id: 'demo-sem-vinculo', nome: 'Coordenadora convidada' },
] as const;

export type VinculoDemo = Pick<SessaoSigex, 'identidadeId' | 'perfil' | 'setorId' | 'ativo'>;

export const vinculosIniciaisDemo: readonly VinculoDemo[] = [
  { identidadeId: 'demo-marcadora', perfil: 'marcadora', setorId: dadosIniciaisDemo.setorId, ativo: true },
  { identidadeId: 'demo-coordenadora', perfil: 'coordenadora', setorId: dadosIniciaisDemo.setorId, ativo: true },
  { identidadeId: 'demo-setisd', perfil: 'administrador', setorId: null, ativo: true },
  { identidadeId: 'demo-marcadora-b', perfil: 'marcadora', setorId: 'setor-demo-b', ativo: true },
  { identidadeId: 'demo-inativa', perfil: 'marcadora', setorId: dadosIniciaisDemo.setorId, ativo: false },
];
