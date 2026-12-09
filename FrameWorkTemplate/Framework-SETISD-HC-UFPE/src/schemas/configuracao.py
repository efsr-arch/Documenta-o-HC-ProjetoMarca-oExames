from pydantic import BaseModel, Field
from typing import Optional, List, Literal, Any

TipoPreparo = Literal['instrucoes','sem_preparo_explicito']
AcaoPreparo = Literal['solicitar_validacao','autorizar_sinteticamente','publicar','desativar']

class CadastrarExameRequest(BaseModel):
    sistema: Literal['AGHU','local'] = 'AGHU'
    codigo: str = Field(min_length=1, max_length=120)
    nome_exame: str = Field(min_length=1, max_length=255)
    contexto: Optional[str] = Field(default=None, max_length=255)

class SalvarRascunhoRequest(BaseModel):
    setor_id: str
    chave: str
    revisao: int = Field(ge=1)
    tipo: TipoPreparo = 'instrucoes'
    texto: str = Field(min_length=1, max_length=12000)
    recomendacoes: Optional[str] = Field(default=None, max_length=6000)
    fonte: str = Field(min_length=1, max_length=240)
    motivo: str = Field(min_length=1, max_length=300)

class ComandoPreparoRequest(BaseModel):
    setor_id: str
    chave: str
    revisao: int = Field(ge=1)
    versao_id: int
    acao: AcaoPreparo
    motivo: str = Field(min_length=1, max_length=300)

class PublicarPrioridadeRequest(BaseModel):
    setor_id: str
    revisao: int = Field(ge=1)
    peso_sid: int = Field(ge=0, le=100)
    peso_localizacao: int = Field(ge=0, le=100)
    peso_especialidade: int = Field(ge=0, le=100)
    confirmada: bool = False
    motivo: str = Field(min_length=1, max_length=300)
