"""Implementação SQLite/SQLAlchemy do provedor de acompanhamento de exames."""

import unicodedata
from typing import List, Optional
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...models.acompanhamento import (
    AcompanhamentoExame,
    AgendamentoExame,
    ContatoPaciente,
    EventoAcompanhamento,
    PreparoExame,
)
from ..interfaces.acompanhamento_provider_interface import AcompanhamentoProviderInterface


PREPAROS_DEMONSTRATIVOS = [
    {
        "exame_chave": "tomografia",
        "exame_nome": "Tomografia",
        "versao": 1,
        "titulo": "Orientações gerais de preparo — Tomografia (demonstrativo)",
        "instrucoes": (
            "1. Comparecer com 30 minutos de antecedência portando documento oficial com foto, "
            "cartão SUS e pedido médico original.\n"
            "2. Caso o exame seja com contraste, manter jejum alimentar de 4 horas (água permitida em pequenas quantidades).\n"
            "3. Trazer exames de imagem anteriores e exame recente de creatinina, se solicitado pela equipe médica.\n"
            "4. Informar à equipe em caso de alergia a contraste, asma, diabetes ou suspeita de gestação."
        ),
    },
    {
        "exame_chave": "ressonancia",
        "exame_nome": "Ressonância",
        "versao": 1,
        "titulo": "Orientações gerais de preparo — Ressonância Magnética (demonstrativo)",
        "instrucoes": (
            "1. Chegar com 30 minutos de antecedência com documento com foto, cartão SUS e solicitação médica.\n"
            "2. Retirar todos os objetos metálicos (joias, relógio, piercing, grampos e moedas) antes do exame.\n"
            "3. Informar obrigatoriamente se possui marcapasso, implantes metálicos, clipes cirúrgicos ou próteses.\n"
            "4. Para exames de abdome ou com contraste, seguir jejum de 4 horas conforme orientação da unidade."
        ),
    },
    {
        "exame_chave": "ultrassonografia",
        "exame_nome": "Ultrassonografia",
        "versao": 1,
        "titulo": "Orientações gerais de preparo — Ultrassonografia (demonstrativo)",
        "instrucoes": (
            "1. Comparecer com 20 minutos de antecedência levando documento oficial com foto, cartão SUS e pedido do exame.\n"
            "2. Para ultrassonografia de abdome total, manter jejum de 6 horas antes do horário marcado.\n"
            "3. Para avaliação pélvica ou de vias urinárias, ingerir água 1 hora antes e evitar urinar até a realização.\n"
            "4. Trazer exames anteriores relacionados para comparação."
        ),
    },
    {
        "exame_chave": "ecocardiograma",
        "exame_nome": "Ecocardiograma",
        "versao": 1,
        "titulo": "Orientações gerais de preparo — Ecocardiograma (demonstrativo)",
        "instrucoes": (
            "1. Comparecer com 20 minutos de antecedência com documento oficial, cartão SUS e solicitação médica.\n"
            "2. Não é necessário jejum para ecocardiograma transtorácico convencional.\n"
            "3. Utilizar vestimenta confortável de fácil abertura na região do tórax e evitar cremes ou óleos na pele no dia do exame.\n"
            "4. Manter as medicações de uso contínuo, salvo orientação médica expressa em contrário."
        ),
    },
]


def _normalizar_chave(texto: str) -> str:
    """Remove acentos e normaliza para comparação insensível a maiúsculas."""
    sem_acentos = "".join(
        ch for ch in unicodedata.normalize("NFD", texto or "") if unicodedata.category(ch) != "Mn"
    )
    return sem_acentos.lower().strip()


class AcompanhamentoSqliteProvider(AcompanhamentoProviderInterface):
    """Provedor assíncrono sobre SQLite (banco local da aplicação)."""

    def __init__(self, session: AsyncSession, escopo_demo: str | None = None):
        self.session = session
        self.escopo_demo = escopo_demo
        self.prefixo = f"demo:{escopo_demo}:" if escopo_demo else ""

    def chave_armazenada(self, item_key: str) -> str:
        """Aplica o escopo privado da sessão sintética à chave operacional."""
        return self.prefixo + item_key

    def _filtro_escopo(self):
        """Limita consultas ao espaço sintético ou aos registros institucionais."""
        if self.prefixo:
            return AcompanhamentoExame.item_key.startswith(self.prefixo, autoescape=True)
        return ~AcompanhamentoExame.item_key.startswith("demo:")

    async def listar_acompanhamentos(self) -> List[AcompanhamentoExame]:
        stmt = (
            select(AcompanhamentoExame)
            .where(self._filtro_escopo())
            .order_by(desc(AcompanhamentoExame.updated_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def buscar_por_id(self, acompanhamento_id: int) -> Optional[AcompanhamentoExame]:
        stmt = (
            select(AcompanhamentoExame)
            .where(AcompanhamentoExame.id == acompanhamento_id, self._filtro_escopo())
            .options(
                selectinload(AcompanhamentoExame.agendamentos),
                selectinload(AcompanhamentoExame.contatos),
                selectinload(AcompanhamentoExame.eventos),
            )
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def buscar_por_item_key(self, item_key: str) -> Optional[AcompanhamentoExame]:
        stmt = (
            select(AcompanhamentoExame)
            .where(AcompanhamentoExame.item_key == self.chave_armazenada(item_key), self._filtro_escopo())
            .options(
                selectinload(AcompanhamentoExame.agendamentos),
                selectinload(AcompanhamentoExame.contatos),
                selectinload(AcompanhamentoExame.eventos),
            )
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def buscar_por_item_solicitacao_id(self, item_solicitacao_id: int) -> Optional[AcompanhamentoExame]:
        stmt = (
            select(AcompanhamentoExame)
            .where(AcompanhamentoExame.item_solicitacao_id == item_solicitacao_id, self._filtro_escopo())
            .options(
                selectinload(AcompanhamentoExame.agendamentos),
                selectinload(AcompanhamentoExame.contatos),
                selectinload(AcompanhamentoExame.eventos),
            )
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def criar_acompanhamento(self, registro: AcompanhamentoExame) -> AcompanhamentoExame:
        self.session.add(registro)
        await self.session.flush()
        return registro

    async def adicionar_contato(self, contato: ContatoPaciente) -> ContatoPaciente:
        self.session.add(contato)
        await self.session.flush()
        return contato

    async def adicionar_agendamento(self, agendamento: AgendamentoExame) -> AgendamentoExame:
        self.session.add(agendamento)
        await self.session.flush()
        return agendamento

    async def adicionar_evento(self, evento: EventoAcompanhamento) -> EventoAcompanhamento:
        self.session.add(evento)
        await self.session.flush()
        return evento

    async def garantir_preparos_seed(self) -> None:
        """Insere preparos demonstrativos apenas se a chave ainda não existir."""
        stmt = select(PreparoExame.exame_chave)
        result = await self.session.execute(stmt)
        existentes = set(result.scalars().all())

        inseridos = False
        for item in PREPAROS_DEMONSTRATIVOS:
            if item["exame_chave"] not in existentes:
                self.session.add(
                    PreparoExame(
                        exame_chave=item["exame_chave"],
                        exame_nome=item["exame_nome"],
                        versao=item["versao"],
                        titulo=item["titulo"],
                        instrucoes=item["instrucoes"],
                        demonstrativo=True,
                        ativo=True,
                    )
                )
                inseridos = True
        if inseridos:
            await self.session.commit()

    async def listar_preparos(self) -> List[PreparoExame]:
        await self.garantir_preparos_seed()
        stmt = (
            select(PreparoExame)
            .where(PreparoExame.ativo.is_(True))
            .order_by(PreparoExame.exame_nome.asc(), desc(PreparoExame.versao))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def buscar_preparo_por_id(self, preparo_id: int) -> Optional[PreparoExame]:
        stmt = select(PreparoExame).where(PreparoExame.id == preparo_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def buscar_preparo_para_exame(
        self, exame_nome: str, exame_codigo: Optional[str] = None
    ) -> Optional[PreparoExame]:
        preparos = await self.listar_preparos()
        nome_norm = _normalizar_chave(exame_nome)
        codigo_norm = _normalizar_chave(exame_codigo or "")

        for preparo in preparos:
            chave = _normalizar_chave(preparo.exame_chave)
            if codigo_norm and chave == codigo_norm:
                return preparo
            if chave and (chave == nome_norm or chave in nome_norm):
                return preparo
        return None

    async def salvar(self) -> None:
        await self.session.commit()
