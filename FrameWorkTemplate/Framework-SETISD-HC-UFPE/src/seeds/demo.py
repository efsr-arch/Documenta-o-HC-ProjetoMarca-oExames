"""
Seed sintético e reproduzível (F07.1)
=====================================
Espelha as fixtures demonstrativas do frontend (setores, identidades, vínculos, filas,
prioridade e preparos) com IDs e instantes fixos. É idempotente: reexecutar não duplica
nem altera linhas existentes. Nunca roda em produção e jamais contém dados reais.

Uso:  python -m src.seeds.demo
"""

import asyncio
import json
import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import app_db_dsn, settings
from ..models.acesso import Identidade, Setor, Vinculo
from ..models.configuracao import PreparoCatalogo, PreparoVersao, PrioridadeVersao
from ..models.fila import ItemSolicitacao, Solicitacao
from ..resources.database import DatabaseManager
from ..resources.migrations import atualizar_banco_async

logger = logging.getLogger("seed")

INSTANTE = datetime(2026, 10, 20, 12, 0, tzinfo=timezone.utc)
DOMINIO = "hc.example"
SETOR_A, SETOR_B = "setor-demo-a", "setor-demo-b"
REGRA_SINTETICA = "Valor normalizado sintético (0 a 100)"

SETORES = [(SETOR_A, "Setor sintético A"), (SETOR_B, "Setor sintético B")]

IDENTIDADES = [
    ("demo-marcadora", "marcadora01", "Marcadora A"),
    ("demo-coordenadora", "coordenadora", "Coordenadora A"),
    ("demo-setisd", "admin", "Administrador SETISD"),
    ("demo-marcadora-b", "marcadora02", "Marcadora B"),
    ("demo-marcadora-c", "marcadora03", "Marcadora C"),
    ("demo-inativa", "inativa", "Marcadora inativa"),
    ("demo-sem-vinculo", "sem-vinculo", "Coordenadora convidada"),
    ("demo-acesso-recusado", "recusa-demo", "Profissional sintética para recusa"),
]

# (identidade, perfil, setor, ativo)
VINCULOS = [
    ("demo-marcadora", "marcadora", SETOR_A, True),
    ("demo-coordenadora", "coordenadora", SETOR_A, True),
    ("demo-setisd", "administrador", None, True),
    ("demo-marcadora-b", "marcadora", SETOR_A, True),
    ("demo-marcadora-c", "marcadora", SETOR_B, True),
    ("demo-inativa", "marcadora", SETOR_A, False),
]

LEGADO = "Responsável legado não verificado"
# (protocolo, paciente, exame, clínica, data, situação, responsável, preparo local, (sid, loc, esp) | None)
SOLICITACOES = [
    ("000134", "Paciente 001", "Tomografia", "Oncologia", "2026-10-22", "Em análise", "Marcadora A", "demo-tomografia", (100, 0, 0)),
    ("000135", "Paciente 002", "Ressonância", "Neurologia", "2026-10-22", "Pendente", None, None, (0, 90, 80)),
    ("000136", "Paciente 003", "Ultrassonografia", "Nefrologia", "2026-10-23", "Pendente", LEGADO, None, (50, None, 50)),
    ("000137", "Paciente 004", "Tomografia", "Transplante", "2026-10-23", "Em análise", LEGADO, None, None),
    ("000138", "Paciente 005", "Ecocardiograma", "Cardiologia", "2026-10-24", "Pendente", None, None, None),
    ("000139", "Paciente 006", "Ressonância", "Oncologia", "2026-10-24", "Em análise", "Marcadora A", None, None),
    ("000140", "Paciente 007", "Ultrassonografia", "Pré-operatório", "2026-10-25", "Pendente", "Marcadora A", None, None),
    ("000141", "Paciente 008", "Tomografia", "Neurologia", "2026-10-25", "Pendente", None, None, None),
    ("000142", "Paciente 009", "Ecocardiograma", "Cardiologia", "2026-10-26", "Em análise", "Marcadora B", None, None),
    ("000143", "Paciente 010", "Ressonância", "Transplante", "2026-10-26", "Pendente", "Marcadora A", None, None),
    ("000144", "Paciente 011", "Ultrassonografia", "Nefrologia", "2026-10-27", "Pendente", None, None, None),
    ("000145", "Paciente 012", "Tomografia", "Oncologia", "2026-10-27", "Em análise", "Marcadora A", None, None),
]
RESPONSAVEIS = {"Marcadora A": "vinculo-demo-marcadora", "Marcadora B": "vinculo-demo-marcadora-b"}

PREPAROS = [
    ("local", "demo-tomografia", "Tomografia", "Exemplo local para verificar a cópia.\nSegunda linha para testar a formatação.",
     None, "Exemplo sintético do SIGEx-HC"),
    ("AGHU", "DEMA1", "Exame demonstrativo A", "Texto de teste do exame A.\nSegunda linha com acentuação.",
     "Observação fictícia do exemplo A.", "Exemplo sintético para o CSV de homologação da F02"),
    ("AGHU", "DEMB2", "Exame demonstrativo B", "Texto de teste do exame B.\nSegunda linha do exemplo B.",
     None, "Exemplo sintético para o CSV de homologação da F02"),
]


def _evidencias(valores: tuple | None) -> dict[str, Any] | None:
    if valores is None:
        return None
    nomes = ("sid", "localizacao", "especialidade")
    return {
        nome: {"valor": valor, "origem": "fixture_sintetico", "regraDeNormalizacao": REGRA_SINTETICA}
        for nome, valor in zip(nomes, valores)
    }


def chave_preparo(sistema: str, codigo: str, contexto: str | None = None) -> str:
    """Mesma chave do frontend (`chavePreparo`): JSON compacto sem espaços extras."""
    partes = [sistema, codigo] + ([contexto] if contexto is not None else [])
    return json.dumps(partes, ensure_ascii=False, separators=(",", ":"))


async def _um(session: AsyncSession, modelo: Any, *condicoes: Any) -> Any:
    return (await session.execute(select(modelo).where(*condicoes))).scalar_one_or_none()


async def semear_demo(session: AsyncSession) -> dict[str, int]:
    """Insere os dados sintéticos ausentes e retorna quantas linhas novas foram criadas."""
    if settings.ENV == "production":
        raise RuntimeError("O seed demonstrativo não pode ser executado em produção.")
    novos: dict[str, int] = {}

    def criado(tabela: str) -> None:
        novos[tabela] = novos.get(tabela, 0) + 1

    for setor_id, nome in SETORES:
        if not await session.get(Setor, setor_id):
            session.add(Setor(id=setor_id, nome=nome, criado_em=INSTANTE)); criado("setores")
    for identidade_id, usuario, nome in IDENTIDADES:
        if not await session.get(Identidade, identidade_id):
            session.add(Identidade(id=identidade_id, usuario=usuario, nome=nome,
                                   email=f"{identidade_id}@{DOMINIO}", criado_em=INSTANTE)); criado("identidades")
    await session.flush()

    for identidade_id, perfil, setor_id, ativo in VINCULOS:
        vinculo_id = f"vinculo-{identidade_id}"
        if not await session.get(Vinculo, vinculo_id):
            session.add(Vinculo(id=vinculo_id, identidade_id=identidade_id, perfil=perfil, setor_id=setor_id,
                                ativo=ativo, revisao=1, ingresso_em=INSTANTE, criado_em=INSTANTE,
                                atualizado_em=INSTANTE)); criado("vinculos")
    await session.flush()

    for protocolo, paciente, exame, clinica, data, situacao, responsavel, preparo, valores in SOLICITACOES:
        if await _um(session, Solicitacao, Solicitacao.setor_id == SETOR_A, Solicitacao.protocolo == protocolo):
            continue
        evidencias = _evidencias(valores)
        solicitacao = Solicitacao(
            setor_id=SETOR_A, protocolo=protocolo, paciente=paciente, exame=exame, clinica=clinica,
            data_solicitacao=date.fromisoformat(data), situacao=situacao,
            atribuicao_vinculo_id=RESPONSAVEIS.get(responsavel),
            responsavel_legado=responsavel if responsavel == LEGADO else None,
            codigo_preparo_local=preparo, evidencias_prioridade=evidencias,
            criado_em=INSTANTE, atualizado_em=INSTANTE,
        )
        session.add(solicitacao); await session.flush()
        session.add(ItemSolicitacao(solicitacao_id=solicitacao.id, linha=1, codigo=preparo or f"demo-{exame.lower()}",
                                    nome=exame, evidencias_prioridade=evidencias))
        criado("solicitacoes")

    for setor_id, _ in SETORES:
        if not await _um(session, PrioridadeVersao, PrioridadeVersao.setor_id == setor_id, PrioridadeVersao.versao == 1):
            session.add(PrioridadeVersao(setor_id=setor_id, versao=1, revisao=1, peso_sid=34, peso_localizacao=33,
                                         peso_especialidade=33, regras=REGRA_SINTETICA, autora_id=None,
                                         publicada_em=INSTANTE, motivo="Configuração inicial sintética",
                                         situacao="vigente")); criado("prioridade_versoes")

    for sistema, codigo, nome, instrucoes, recomendacoes, fonte in PREPAROS:
        chave = chave_preparo(sistema, codigo)
        catalogo = await _um(session, PreparoCatalogo, PreparoCatalogo.chave == chave)
        if not catalogo:
            catalogo = PreparoCatalogo(chave=chave, sistema=sistema, codigo=codigo, nome_exame=nome, criado_em=INSTANTE)
            session.add(catalogo); await session.flush(); criado("preparos_catalogo")
        if not await _um(session, PreparoVersao, PreparoVersao.catalogo_id == catalogo.id,
                         PreparoVersao.setor_id == SETOR_A, PreparoVersao.numero == 1):
            session.add(PreparoVersao(catalogo_id=catalogo.id, setor_id=SETOR_A, numero=1, tipo="instrucoes",
                                      estado="vigente", instrucoes=instrucoes, recomendacoes=recomendacoes, fonte=fonte,
                                      validacao="demonstrativo", motivo="Versão inicial sintética",
                                      criada_em=INSTANTE, publicada_em=INSTANTE)); criado("preparos_versao")
    await session.flush()
    return novos


async def executar() -> dict[str, int]:
    """Migra o banco da aplicação e aplica o seed em uma única transação."""
    dsn = app_db_dsn()
    await atualizar_banco_async(dsn)
    gerenciador = DatabaseManager(dsn)
    try:
        async with gerenciador.unit_of_work() as session:
            return await semear_demo(session)
    finally:
        await gerenciador.close_connection()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(asyncio.run(executar()) or "Seed já aplicado: nenhuma linha nova.")
