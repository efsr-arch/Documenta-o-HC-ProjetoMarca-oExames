from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Import load_dotenv to load environment variables
from dotenv import load_dotenv
import os
import asyncio
from sqlalchemy.ext.asyncio import AsyncEngine

# Load environment variables
load_dotenv()

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging (apenas na CLI; no app preserva o logging existente).
if config.config_file_name is not None and "dsn" not in config.attributes:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
from src.resources.database import Base
import src.models.refresh_token  # noqa: F401
import src.models.audit_log  # noqa: F401
import src.models.acompanhamento  # noqa: F401
import src.models.acesso  # noqa: F401
import src.models.fila  # noqa: F401
import src.models.configuracao  # noqa: F401
from src.config import app_db_dsn
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.

# DSN: informado pelo app (attributes) ou resolvido do ambiente (SQLITE_DSN > APP_DB_URL > padrão).
sqlite_dsn = config.attributes.get("dsn") or app_db_dsn()

# Set the sqlalchemy.url in the config to the SQLite DSN
config.set_main_option("sqlalchemy.url", sqlite_dsn)


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection):
    context.configure(
        connection=connection, target_metadata=target_metadata,
        compare_type=True, render_as_batch=connection.dialect.name == "sqlite",
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = AsyncEngine(engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    ))

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
