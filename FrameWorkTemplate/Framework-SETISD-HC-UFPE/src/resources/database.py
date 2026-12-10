# src/resources/database.py

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import Request
from sqlalchemy import MetaData, event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, AsyncEngine
from sqlalchemy.orm import declarative_base, sessionmaker

# Convenção de nomes: restrições e índices estáveis entre SQLite e PostgreSQL,
# necessária para migrations reproduzíveis (batch/alter) e rollback previsível.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# Base para os modelos do banco de dados da aplicação (SQLite)
Base = declarative_base(metadata=MetaData(naming_convention=NAMING_CONVENTION))

# Opção de execução que marca a transação como de escrita (BEGIN IMMEDIATE no SQLite).
OPCAO_ESCRITA = "sigex_escrita"


def configurar_sqlite(engine: AsyncEngine) -> None:
    """
    Ajusta o SQLite para uso transacional seguro:
    chaves estrangeiras ativas, WAL, espera por bloqueio e BEGIN explícito.
    Transações de escrita usam BEGIN IMMEDIATE, serializando escritores e evitando
    atualizações perdidas entre sessões simultâneas.
    """
    sync_engine = engine.sync_engine

    @event.listens_for(sync_engine, "connect")
    def _ao_conectar(dbapi_connection, _registro):
        dbapi_connection.isolation_level = None  # controle explícito de transações
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    @event.listens_for(sync_engine, "begin")
    def _ao_iniciar(conexao):
        modo = "IMMEDIATE" if conexao.get_execution_options().get(OPCAO_ESCRITA) else "DEFERRED"
        conexao.exec_driver_sql(f"BEGIN {modo}")

class DatabaseManager:
    """
    Manages asynchronous database connections and sessions for a specific DSN.
    """
    def __init__(self, dsn: str):
        self.engine: AsyncEngine = create_async_engine(dsn, echo=False) # Set echo=False to reduce log verbosity
        if self.engine.dialect.name == "sqlite":
            configurar_sqlite(self.engine)
        self.async_session_maker = sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        Provides an asynchronous session for database operations.
        """
        async with self.async_session_maker() as session:
            try:
                yield session
            finally:
                await session.close()

    @asynccontextmanager
    async def unit_of_work(self) -> AsyncGenerator[AsyncSession, None]:
        """
        Unidade de trabalho transacional: confirma ao final ou desfaz tudo em caso de erro.
        Use para qualquer operação que altere mais de uma linha ou valide antes de gravar.
        """
        async with self.async_session_maker() as session:
            await session.connection(execution_options={OPCAO_ESCRITA: True})
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    async def close_connection(self):
        """
        Closes all connections in the engine's connection pool.
        """
        await self.engine.dispose()

async def get_aghu_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for FastAPI to get an AGHU database session from the app state.
    """
    aghu_db_manager: DatabaseManager = request.app.state.aghu_db
    async for session in aghu_db_manager.get_session():
        yield session

async def get_app_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for FastAPI to get an application database session (SQLite) from the app state.
    """
    app_db_manager: DatabaseManager = request.app.state.app_db
    async for session in app_db_manager.get_session():
        yield session
