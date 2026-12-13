from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from esteira.politica import Acesso


class Pedido(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: Literal["admissao", "desligamento"] | None = None
    pessoa: str | None = None
    time: str | None = None
    cargo: str | None = None
    nivel: str | None = None


def _schema_gemini(schema: dict[str, Any]) -> None:
    # Gemini 2.5 rejeita additionalProperties; a validacao local segue estrita.
    schema.pop("additionalProperties", None)


class PedidoExtraido(Pedido):
    model_config = ConfigDict(extra="forbid", json_schema_extra=_schema_gemini)
    time_citado: str | None = None
    cargo_citado: str | None = None
    nivel_citado: str | None = None


class AbrirPedido(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: str = Field(min_length=1)


class RespostaRH(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: str = Field(min_length=1)


class RespostaGestor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    aprovado: StrictBool


class ResponderPedido(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pendencia_id: str
    resposta: RespostaRH | RespostaGestor


class Pendencia(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    tipo: Literal["dado_faltante", "aprovacao"]
    mensagem: str
    gestor: dict[str, str] | None = Field(default=None, exclude_if=lambda valor: valor is None)
    acessos_sensiveis: list[Acesso] | None = Field(default=None, exclude_if=lambda valor: valor is None)


class Acessos(BaseModel):
    criados: list[Acesso] = Field(default_factory=list)
    revogados: list[Acesso] = Field(default_factory=list)


class PedidoPublico(BaseModel):
    pedido_id: str
    situacao: Literal["aguardando_resposta", "concluido", "falhou"]
    pendencia: Pendencia | None
    pedido: Pedido | None
    acessos: Acessos
