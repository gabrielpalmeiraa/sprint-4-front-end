"""
Contratos da API (Pydantic)
===========================
Os schemas são a fronteira entre o front-end e o restante do sistema: enquanto
eles não mudarem, a interface não precisa saber se o dado vem de JSON em disco,
de PostgreSQL ou de um barramento de telemetria.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class LimiteSensor(BaseModel):
    alerta: float
    critico: float


class EquipamentoBase(BaseModel):
    tag: str = Field(..., min_length=1, examples=["EQ-001"])
    modelo: str = Field(..., min_length=1, examples=["WEG W22"])
    fabricante: str = Field(..., min_length=1, examples=["WEG"])
    potencia_kw: float = Field(..., gt=0)
    tensao_v: int = Field(..., gt=0)
    corrente_a: float = Field(..., gt=0, description="Corrente nominal de placa, base dos limites")
    rotacao_rpm: Optional[int] = None
    fator_potencia: Optional[float] = Field(default=None, ge=0, le=1)
    num_serie: Optional[str] = None
    ano_fabricacao: Optional[int] = None
    planta: Optional[str] = None
    area: Optional[str] = None
    limites: dict[str, LimiteSensor] = Field(default_factory=dict)
    observacoes: Optional[str] = None


class EquipamentoCriar(EquipamentoBase):
    pass


class EquipamentoAtualizar(BaseModel):
    modelo: Optional[str] = None
    fabricante: Optional[str] = None
    potencia_kw: Optional[float] = Field(default=None, gt=0)
    tensao_v: Optional[int] = Field(default=None, gt=0)
    corrente_a: Optional[float] = Field(default=None, gt=0)
    rotacao_rpm: Optional[int] = None
    fator_potencia: Optional[float] = Field(default=None, ge=0, le=1)
    num_serie: Optional[str] = None
    ano_fabricacao: Optional[int] = None
    planta: Optional[str] = None
    area: Optional[str] = None
    limites: Optional[dict[str, LimiteSensor]] = None
    observacoes: Optional[str] = None


class Equipamento(EquipamentoBase):
    id: str
    criado_em: str


class Leitura(BaseModel):
    timestamp: str
    temperatura: float
    vibracao: float
    corrente: float
    idade_s: Optional[int] = None


class LeituraManual(BaseModel):
    temperatura: float = Field(..., ge=0)
    vibracao: float = Field(..., ge=0)
    corrente: float = Field(..., ge=0)


class Recomendacao(BaseModel):
    titulo: str
    texto: str
    prioridade: str
    prazo: Optional[str] = None


class Alerta(BaseModel):
    tag: str
    modelo: str
    planta: Optional[str] = None
    area: Optional[str] = None
    status: str
    sensor_critico: str
    cor: str
    timestamp: str
    online: bool
    leitura: Leitura
    limites: dict[str, LimiteSensor]
    resumo: str
    provedor_resumo: str
    recomendacao: Recomendacao


class Evento(BaseModel):
    timestamp: str
    tag: str
    status: str
    status_anterior: Optional[str] = None
    sensor: Optional[str] = None
    cor: str
    resumo: str


class AtualizacaoPedido(BaseModel):
    forcar_anomalia_em: Optional[str] = Field(
        default=None, description="TAG onde injetar um desvio, para demonstração"
    )
    sensor_anomalia: str = Field(default="vibracao", pattern="^(temperatura|vibracao|corrente)$")


class AtualizacaoResposta(BaseModel):
    alertas: list[Alerta]
    novos_eventos: list[Evento]


class FeedbackPedido(BaseModel):
    tag: str
    status: str
    resumo: str
    util: bool
    provedor: str = "regras (stub de NLP)"
    comentario: str = ""


class ErroDetalhe(BaseModel):
    codigo: int
    mensagem: str
    trace_id: str


class Erro(BaseModel):
    erro: ErroDetalhe
