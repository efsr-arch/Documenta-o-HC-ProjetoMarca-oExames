"""Interface abstrata do provedor de dados de acompanhamento de exames."""

from abc import ABC, abstractmethod
from typing import List, Optional

from ...models.acompanhamento import (
    AcompanhamentoExame,
    AgendamentoExame,
    ContatoPaciente,
    EventoAcompanhamento,
    PreparoExame,
)


class AcompanhamentoProviderInterface(ABC):
    """Contrato de acesso a dados para acompanhamento, painel AGHU e preparos."""

    @abstractmethod
    async def listar_acompanhamentos(self) -> List[AcompanhamentoExame]:
        """Lista todos os acompanhamentos persistidos ordenados por atualização."""

    @abstractmethod
    async def buscar_por_id(self, acompanhamento_id: int) -> Optional[AcompanhamentoExame]:
        """Obtém um acompanhamento com agendamentos, contatos e eventos."""

    @abstractmethod
    async def buscar_por_item_key(self, item_key: str) -> Optional[AcompanhamentoExame]:
        """Obtém um acompanhamento pela chave única do item."""

    @abstractmethod
    async def criar_acompanhamento(self, registro: AcompanhamentoExame) -> AcompanhamentoExame:
        """Persiste um novo registro de acompanhamento."""

    @abstractmethod
    async def adicionar_contato(self, contato: ContatoPaciente) -> ContatoPaciente:
        """Registra uma tentativa de contato manual com o paciente."""

    @abstractmethod
    async def adicionar_agendamento(self, agendamento: AgendamentoExame) -> AgendamentoExame:
        """Persiste um novo agendamento associado ao acompanhamento."""

    @abstractmethod
    async def adicionar_evento(self, evento: EventoAcompanhamento) -> EventoAcompanhamento:
        """Adiciona um evento imutável na linha do tempo operacional."""

    @abstractmethod
    async def garantir_preparos_seed(self) -> None:
        """Garante de forma idempotente os preparos demonstrativos iniciais."""

    @abstractmethod
    async def listar_preparos(self) -> List[PreparoExame]:
        """Lista os preparos ativos cadastrados."""

    @abstractmethod
    async def buscar_preparo_por_id(self, preparo_id: int) -> Optional[PreparoExame]:
        """Busca um preparo específico pelo ID."""

    @abstractmethod
    async def buscar_preparo_para_exame(
        self, exame_nome: str, exame_codigo: Optional[str] = None
    ) -> Optional[PreparoExame]:
        """Encontra o preparo ativo mais recente associado ao exame."""

    @abstractmethod
    async def salvar(self) -> None:
        """Confirma as alterações na transação atual."""
