import os
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Response, Request, status, Form
from fastapi.security import OAuth2PasswordRequestForm
from starlette.concurrency import run_in_threadpool
from sqlalchemy import select

from ..auth.auth import auth_handler, JWT_EXP_HOURS, REFRESH_TOKEN_EXP_DAYS
from ..auth.permissions import resolver_sessao
from ..config import settings
from ..models.acesso import Identidade
from ..resources.database import get_app_db_session
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/api", tags=["Authentication"])


def _cookie_seguro() -> bool:
    return settings.ENV == "production"

@router.post("/login")
async def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    remember_me: bool = Form(False),
    db: AsyncSession = Depends(get_app_db_session)
):
    """Autentica no AD quando configurado e só emite sessão para vínculo ativo."""
    try:
        user = await run_in_threadpool(auth_handler.authenticate_user, form_data.username, form_data.password)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"An unexpected error occurred: {e}")

    username = str(user.get("username") or "").strip().lower()
    if settings.ENV == "production" or os.getenv("AD_URL"):
        ident = (await db.execute(select(Identidade).where(Identidade.usuario == username))).scalar_one_or_none()
        if not ident:
            ident = Identidade(id=username, usuario=username, nome=(user.get("displayName") or [username])[0], email=(user.get("email") or [None])[0], ativo=True)
            db.add(ident)
            await db.commit()
        try:
            await resolver_sessao({"username": username}, db)
        except HTTPException:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")

    access_token_expires = timedelta(minutes=15) if remember_me else timedelta(hours=JWT_EXP_HOURS)
    access_token = auth_handler.create_access_token(
       data=user,
       expires_delta=access_token_expires
   )

    if remember_me:
        refresh_token = await auth_handler.create_refresh_token(user_id=user["username"], groups=user.get("groups", []), db=db)
        response.set_cookie(
            key="refresh_token",
            value=refresh_token,
            httponly=True,
            samesite="lax",
            secure=_cookie_seguro(),
            max_age=REFRESH_TOKEN_EXP_DAYS * 24 * 60 * 60
        )

    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/token/refresh")
async def refresh_token(request: Request, response: Response, db: AsyncSession = Depends(get_app_db_session)):
    """Renova access token; revoga se a conta/vínculo estiver desativado."""
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token not found")

    token_obj = await auth_handler.verify_refresh_token(refresh_token, db)
    username = str(token_obj.user_id).strip().lower()
    try:
        await resolver_sessao({"username": username}, db)
    except HTTPException:
        await auth_handler.invalidate_user_refresh_tokens(token_obj.user_id, db)
        response.delete_cookie(key="refresh_token", httponly=True, samesite="lax", secure=_cookie_seguro())
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")

    try:
       user_full_info = await run_in_threadpool(auth_handler.search_ad_user, token_obj.user_id)
       if not user_full_info.get("exists"):
           raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")
       user_full_info = {**user_full_info, "username": token_obj.user_id, "groups": token_obj.groups or []}
    except HTTPException:
        await auth_handler.invalidate_user_refresh_tokens(token_obj.user_id, db)
        raise
    except Exception:
        user_full_info = {"username": token_obj.user_id, "groups": token_obj.groups or []}

    await auth_handler.invalidate_refresh_token(refresh_token, db)
    new_access_token = auth_handler.create_access_token(data=user_full_info, expires_delta=timedelta(minutes=15))
    new_refresh_token = await auth_handler.create_refresh_token(
        user_id=user_full_info["username"], groups=user_full_info.get("groups", []), db=db
    )
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        samesite="lax",
        secure=_cookie_seguro(),
        max_age=REFRESH_TOKEN_EXP_DAYS * 24 * 60 * 60
    )
    return {"access_token": new_access_token, "token_type": "bearer"}

@router.post("/logout")
async def logout(response: Response, request: Request, db: AsyncSession = Depends(get_app_db_session)):
    """Encerra a sessão invalidando o refresh token."""
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        await auth_handler.invalidate_refresh_token(refresh_token, db)
    response.delete_cookie(key="refresh_token", httponly=True, samesite="lax", secure=_cookie_seguro())
    return {"message": "Logged out successfully"}

@router.get("/users/me")
async def read_users_me(
    current_user: dict = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
):
    """Retorna identidade autenticada; em institucional inclui sessão autorizada."""
    username = str(current_user.get("sub") or current_user.get("username") or "").strip().lower()
    ident = (await db.execute(select(Identidade).where(Identidade.usuario == username))).scalar_one_or_none()
    if ident:
        try:
            sessao = await resolver_sessao(current_user, db)
            return {**current_user, "sessao": sessao}
        except HTTPException:
            pass
    return current_user
