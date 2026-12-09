from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

SituacaoSolicitacao = Literal["Pendente", "Em análise", "Agendada", "Cancelada", "Concluída"]

class ExameItem(BaseModel):
    linha: int
    codigo: str = ""
    nome: Optional[str] = None
    contexto_preparo: Optional[str] = None

class LinhaImportacao(BaseModel):
    linha: int
    prontuario: Optional[str] = None
    paciente: Optional[str] = None
    data_original: str = ""
    data_iso: Optional[str] = None
    unidade: Optional[str] = None
    exame: ExameItem
    solicitante_codigo: Optional[str] = None
    solicitante_nome: Optional[str] = None
    motivos: list[str] = Field(default_factory=list)

class GrupoImportacao(BaseModel):
    codigo: str = ""
    linhas: list[LinhaImportacao]
    motivos: list[str] = Field(default_factory=list)

class ConfirmarImportacaoRequest(BaseModel):
    arquivo: str = Field(min_length=1, max_length=255)
    hash_conteudo: str = Field(min_length=16, max_length=128)
    total_linhas: int = 0
    grupos: list[GrupoImportacao]

class PendenciaResponse(BaseModel):
    id: int
    tipo: str
    descricao: str
    resolvida: bool
    decisao: Optional[str] = None
    resolvido_por: Optional[str] = None
    resolvido_em: Optional[datetime] = None
    model_config = {"from_attributes": True}

class ItemResponse(BaseModel):
    id: int
    linha: int
    codigo: str
    nome: Optional[str] = None
    contexto_preparo: Optional[str] = None
    model_config = {"from_attributes": True}

class MovimentacaoResponse(BaseModel):
    id: int
    tipo: str
    situacao_anterior: Optional[str] = None
    situacao_nova: Optional[str] = None
    motivo: Optional[str] = None
    ator_id: Optional[str] = None
    dados: Optional[Any] = None
    horario: datetime
    model_config = {"from_attributes": True}

class SolicitacaoResponse(BaseModel):
    id: int
    setor_id: str
    protocolo: str
    codigo_externo: Optional[str] = None
    origem: Optional[str] = None
    paciente: str
    prontuario: Optional[str] = None
    exame: str
    clinica: str
    unidade_solicitante: Optional[str] = None
    data_solicitacao: date
    data_original: Optional[str] = None
    situacao: str
    atribuicao_vinculo_id: Optional[str] = None
    responsavel_legado: Optional[str] = None
    lote_id: Optional[int] = None
    informacoes_pendentes: Optional[Any] = None
    revisao: int
    criado_em: datetime
    atualizado_em: datetime
    itens: list[ItemResponse] = Field(default_factory=list)
    pendencias: list[PendenciaResponse] = Field(default_factory=list)
    model_config = {"from_attributes": True}

class AtribuirRequest(BaseModel):
    revisao: int = Field(ge=1)
    vinculo_destino_id: Optional[str] = None
    motivo: Optional[str] = Field(default=None, max_length=300)

class SituacaoRequest(BaseModel):
    revisao: int = Field(ge=1)
    situacao: str = Field(min_length=1, max_length=40)
    motivo: Optional[str] = Field(default=None, max_length=300)

class ResolverPendenciaRequest(BaseModel):
    decisao: str = Field(min_length=1, max_length=500)
