import { dataCivilValida } from '../data/intervaloDatas';
import type { ItemExame, SolicitacaoFila } from '../types/solicitacao';

const CABECALHO = 'prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario';
const COLUNAS = CABECALHO.split(',').length;

interface RegistroCsv { linha: number; campos: string[] }

interface LinhaAghu {
  linha: number;
  prontuario: string | null;
  paciente: string | null;
  dataOriginal: string;
  unidade: string | null;
  exame: { codigo: string; nome: string | null };
  solicitante: { codigo: string | null; nome: string | null };
  motivos: string[];
}

export interface GrupoAghu {
  codigo: string;
  linhas: LinhaAghu[];
  motivos: string[];
}

export interface LoteAghu {
  arquivo: string;
  totalLinhas: number;
  totalSolicitacoes: number;
  totalItens: number;
  grupos: GrupoAghu[];
}

/** Lê CSV separado por vírgula, incluindo aspas escapadas e campos multilinha. */
function lerCsv(conteudo: string): RegistroCsv[] {
  const texto = conteudo.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n') + '\n';
  const registros: RegistroCsv[] = [];
  let campos: string[] = [];
  let campo = '';
  let estado: 'livre' | 'aspas' | 'fechado' = 'livre';
  let linha = 1;
  let inicio = 1;
  for (let posicao = 0; posicao < texto.length; posicao++) {
    const caractere = texto[posicao];
    if (estado === 'aspas') {
      if (caractere === '"' && texto[posicao + 1] === '"') {
        campo += '"';
        posicao++;
      } else if (caractere === '"') {
        estado = 'fechado';
      } else {
        campo += caractere;
        if (caractere === '\n') linha++;
      }
      continue;
    }
    if (caractere === ',' || caractere === '\n') {
      campos.push(campo);
      campo = '';
      estado = 'livre';
      if (caractere === '\n') {
        if (campos.length > 1 || campos[0].trim()) registros.push({ linha: inicio, campos });
        campos = [];
        inicio = ++linha;
      }
    } else if (caractere === '"' && estado === 'livre' && !campo) {
      estado = 'aspas';
    } else if (caractere === '"' || estado === 'fechado') {
      throw new Error('CSV com aspas inválidas na linha ' + linha + '.');
    } else {
      campo += caractere;
    }
  }
  if (estado === 'aspas') throw new Error('CSV com aspas abertas na linha ' + inicio + '.');
  return registros;
}

function validarData(valor: string): boolean {
  return /^\d{4}-\d{2}-\d{2} (?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d\.\d{3}$/.test(valor)
    && dataCivilValida(valor.slice(0, 10));
}

export function analisarCsvAghu(conteudo: string, arquivo = 'CSV do AGHU'): LoteAghu {
  const [cabecalho, ...registros] = lerCsv(conteudo);
  if (cabecalho?.campos.join(',') !== CABECALHO || cabecalho.campos.length !== COLUNAS) {
    throw new Error('Cabeçalho inválido. Selecione o CSV original do AGHU com as 12 colunas, incluindo data_solicitao.');
  }
  if (!registros.length) throw new Error('O CSV não contém registros.');

  const porCodigo = new Map<string, GrupoAghu>();
  const grupos: GrupoAghu[] = [];
  let totalItens = 0;
  for (const { linha, campos } of registros) {
    const [prontuario, paciente, , , , codigo = '', dataOriginal = '', unidade, codigoExame = '', nomeExame, idSolicitante, nomeSolicitante] =
      campos.map(valor => valor.trim());
    const motivos = [];
    if (campos.length !== COLUNAS) motivos.push('A linha precisa ter 12 colunas.');
    if (campos.length === COLUNAS && codigoExame) totalItens++;
    if (!codigo) motivos.push('Código da solicitação ausente.');
    if (!codigoExame) motivos.push('Código do exame ausente.');
    if (!validarData(dataOriginal)) motivos.push('Data inválida. Use AAAA-MM-DD HH:mm:ss.SSS.');
    let grupo = codigo ? porCodigo.get(codigo) : undefined;
    if (!grupo) {
      grupo = { codigo, linhas: [], motivos: [] };
      grupos.push(grupo);
      if (codigo) porCodigo.set(codigo, grupo);
    }
    grupo.linhas.push({
      linha, prontuario: prontuario || null, paciente: paciente || null, dataOriginal, unidade: unidade || null,
      exame: { codigo: codigoExame, nome: nomeExame || null },
      solicitante: { codigo: idSolicitante || null, nome: nomeSolicitante || null },
      motivos,
    });
  }

  for (const grupo of grupos) {
    const codigos = new Set<string>();
    for (const item of grupo.linhas) {
      grupo.motivos.push(...item.motivos.map(motivo => 'Linha ' + item.linha + ' · ' + motivo));
      if (item.exame.codigo && codigos.has(item.exame.codigo)) {
        grupo.motivos.push('Linha ' + item.linha + ' · Código de exame repetido nesta solicitação (' + item.exame.codigo + ').');
      }
      codigos.add(item.exame.codigo);
    }
    for (const [rotulo, obter] of [
      ['prontuário', (item: LinhaAghu) => item.prontuario],
      ['nome', (item: LinhaAghu) => item.paciente],
      ['data', (item: LinhaAghu) => item.dataOriginal],
      ['unidade solicitante', (item: LinhaAghu) => item.unidade],
      ['identificação do solicitante', (item: LinhaAghu) => item.solicitante.codigo],
      ['nome do solicitante', (item: LinhaAghu) => item.solicitante.nome],
    ] as const) {
      if (new Set(grupo.linhas.map(obter)).size > 1) grupo.motivos.push('Divergência de ' + rotulo + ' entre as linhas.');
    }
  }
  return { arquivo, totalLinhas: registros.length, totalSolicitacoes: porCodigo.size, totalItens, grupos };
}

/** Converte um grupo apto em uma solicitação operacional, preservando o dia civil do CSV. */
export function criarSolicitacaoAghu(grupo: GrupoAghu, loteId: number): SolicitacaoFila {
  const primeira = grupo.linhas[0];
  const exames: ItemExame[] = grupo.linhas.map(({ linha, exame }) => ({
    ...exame, linha, id: 'aghu-' + loteId + '-linha-' + linha,
  }));
  const informacoesPendentes = [];
  if (!primeira.prontuario) informacoesPendentes.push('Prontuário ausente no CSV. Vínculo com paciente não verificado.');
  if (!primeira.paciente) informacoesPendentes.push('Nome do paciente ausente no CSV.');
  if (!primeira.unidade) informacoesPendentes.push('Unidade solicitante ausente no CSV.');
  if (!primeira.solicitante.codigo || !primeira.solicitante.nome) informacoesPendentes.push('Dados do profissional solicitante incompletos.');
  if (exames.some(exame => !exame.nome)) informacoesPendentes.push('Há exames sem descrição no CSV.');
  return {
    id: 'aghu-' + grupo.codigo, codigoExterno: grupo.codigo, paciente: primeira.paciente || 'Não informado',
    prontuario: primeira.prontuario, codigoPaciente: null,
    exame: exames[0].nome || exames[0].codigo, exames, clinica: '', unidadeSolicitante: primeira.unidade,
    data: primeira.dataOriginal.slice(0, 10), dataOriginal: primeira.dataOriginal, origem: 'AGHU',
    solicitante: primeira.solicitante, responsavel: 'Não atribuído', situacao: 'Pendente', loteId, informacoesPendentes,
  };
}
