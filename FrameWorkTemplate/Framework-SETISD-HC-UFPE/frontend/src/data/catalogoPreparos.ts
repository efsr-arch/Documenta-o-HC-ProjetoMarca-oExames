export interface PreparoExame {
  sistema: 'AGHU' | 'local';
  codigo: string;
  contexto?: string;
  tipo?: 'instrucoes' | 'sem_preparo_explicito';
  numero?: number;
  nomeExame: string;
  instrucoes: string;
  recomendacoes?: string;
  fonte: string;
  validacao: 'demonstrativo' | 'oficial';
}

export const DECLARACAO_SEM_PREPARO = 'Declaração sintética de ausência de necessidade de preparo';

export const AVISO_PREPARO_DEMONSTRATIVO = 'CONTEÚDO DEMONSTRATIVO — IMPRÓPRIO PARA ENCAMINHAMENTO REAL';

/** Cada entrada é associada a um código dentro do seu sistema de origem. */
export const catalogoPreparos: readonly PreparoExame[] = [
  {
    sistema: 'local',
    codigo: 'demo-tomografia',
    nomeExame: 'Tomografia',
    instrucoes: 'Exemplo local para verificar a cópia.\nSegunda linha para testar a formatação.',
    fonte: 'Exemplo sintético do SIGEx-HC',
    validacao: 'demonstrativo',
  },
  {
    sistema: 'AGHU',
    codigo: 'DEMA1',
    nomeExame: 'Exame demonstrativo A',
    instrucoes: 'Texto de teste do exame A.\nSegunda linha com acentuação.',
    recomendacoes: 'Observação fictícia do exemplo A.',
    fonte: 'Exemplo sintético para o CSV de homologação da F02',
    validacao: 'demonstrativo',
  },
  {
    sistema: 'AGHU',
    codigo: 'DEMB2',
    nomeExame: 'Exame demonstrativo B',
    instrucoes: 'Texto de teste do exame B.\nSegunda linha do exemplo B.',
    fonte: 'Exemplo sintético para o CSV de homologação da F02',
    validacao: 'demonstrativo',
  },
];
