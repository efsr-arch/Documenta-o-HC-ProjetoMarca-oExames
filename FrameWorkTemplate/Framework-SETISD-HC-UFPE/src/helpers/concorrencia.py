"""
Controle de concorrência otimista (F07.1)
=========================================
Atualiza uma linha apenas se a revisão enviada ainda for a vigente, incrementando-a de forma
atômica. Mantém o contrato `revisao` já usado pelas telas ("A revisão mudou. Confira novamente").
"""

from typing import Any, Mapping

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession


class ConflitoDeRevisao(Exception):
    """A linha não existe ou foi alterada por outra sessão desde a leitura."""


async def atualizar_por_revisao(
    session: AsyncSession,
    entidade: Any,
    chave: Mapping[str, Any],
    revisao_esperada: int,
    valores: Mapping[str, Any],
    coluna_revisao: str = "revisao",
) -> int:
    """
    Executa `UPDATE ... WHERE chave AND revisao = esperada` e incrementa a revisão.
    Retorna a nova revisão ou lança `ConflitoDeRevisao` quando nenhuma linha foi afetada.
    """
    coluna = getattr(entidade, coluna_revisao)
    condicoes = [getattr(entidade, nome) == valor for nome, valor in chave.items()]
    resultado = await session.execute(
        update(entidade)
        .where(*condicoes, coluna == revisao_esperada)
        .values(**valores, **{coluna_revisao: coluna + 1})
        .execution_options(synchronize_session=False)
    )
    if resultado.rowcount != 1:
        raise ConflitoDeRevisao("A revisão mudou. Confira o registro novamente.")
    return revisao_esperada + 1
