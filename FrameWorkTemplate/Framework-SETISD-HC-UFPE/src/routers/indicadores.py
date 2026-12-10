"""Rotas F07.6: indicadores agregados (admin) e resumo gerencial por setor."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.permissions import exigir_capacidade, exigir_setor_do_recurso
from ..models.fila import PendenciaSolicitacao, Solicitacao
from ..resources.database import get_app_db_session

router = APIRouter(prefix="/api/indicadores", tags=["Indicadores"])


@router.get("/agregados")
async def indicadores_agregados(
    db: AsyncSession = Depends(get_app_db_session),
    _sessao: dict = Depends(exigir_capacidade("indicador.agregado")),
):
    """Totais agregados sem dados individuais (visão técnica/administrativa)."""
    total = (await db.execute(select(func.count()).select_from(Solicitacao))).scalar_one()
    por_status = (await db.execute(
        select(Solicitacao.status, func.count()).group_by(Solicitacao.status)
    )).all()
    por_setor = (await db.execute(
        select(Solicitacao.setor_id, func.count()).group_by(Solicitacao.setor_id)
    )).all()
    pendencias_abertas = (await db.execute(
        select(func.count()).select_from(PendenciaSolicitacao).where(PendenciaSolicitacao.status == "aberta")
    )).scalar_one()
    return {
        "total_solicitacoes": total,
        "pendencias_abertas": pendencias_abertas,
        "por_status": {k: v for k, v in por_status},
        "por_setor": {k: v for k, v in por_setor},
    }


@router.get("/setor")
async def indicadores_setor(
    setor_id: str = Query(...),
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("relatorio.gerencial", "indicador.agregado")),
):
    """Resumo agregado do setor (sem identificar pacientes)."""
    exigir_setor_do_recurso(sessao, setor_id)
    base = select(func.count()).select_from(Solicitacao).where(Solicitacao.setor_id == setor_id)
    total = (await db.execute(base)).scalar_one()
    por_status = (await db.execute(
        select(Solicitacao.status, func.count()).where(Solicitacao.setor_id == setor_id).group_by(Solicitacao.status)
    )).all()
    pendencias_abertas = (await db.execute(
        select(func.count()).select_from(PendenciaSolicitacao)
        .join(Solicitacao, Solicitacao.id == PendenciaSolicitacao.solicitacao_id)
        .where(Solicitacao.setor_id == setor_id, PendenciaSolicitacao.status == "aberta")
    )).scalar_one()
    return {
        "setor_id": setor_id,
        "total_solicitacoes": total,
        "pendencias_abertas": pendencias_abertas,
        "por_status": {k: v for k, v in por_status},
    }
