"""Endpoints do painel de alertas: estado dos ativos, atualização e eventos."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from api.mapeadores import alerta_para_api
from api.schemas import Alerta, AtualizacaoPedido, AtualizacaoResposta, Evento
from services import plant_service
from services import telemetry_service as tel
from services.alert_service import atualizar_leituras, listar_eventos, obter_alertas
from services.equipment_service import buscar_por_tag, listar_equipamentos

router = APIRouter(prefix="/v1", tags=["alertas"])


@router.get("/alertas", response_model=list[Alerta], summary="Estado operacional de todos os ativos")
async def get_alertas(planta: str | None = None, area: str | None = None, somente_criticos: bool = False):
    equipamentos = plant_service.filtrar(listar_equipamentos(), planta=planta, area=area)
    tel.garantir_historico(equipamentos)
    alertas = obter_alertas(equipamentos)
    if somente_criticos:
        alertas = [a for a in alertas if a["status"] == "CRÍTICO"]
    return [alerta_para_api(a) for a in alertas]


@router.post(
    "/alertas/atualizar",
    response_model=AtualizacaoResposta,
    summary="Avança a telemetria, reavalia os estados e devolve as transições",
)
async def post_atualizar(corpo: AtualizacaoPedido | None = None):
    pedido = corpo or AtualizacaoPedido()
    equipamentos = listar_equipamentos()
    if not equipamentos:
        return {"alertas": [], "novos_eventos": []}

    if pedido.forcar_anomalia_em and not buscar_por_tag(pedido.forcar_anomalia_em.upper()):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"TAG {pedido.forcar_anomalia_em.upper()} não encontrada para simulação.",
        )

    tel.garantir_historico(equipamentos)
    alertas, novos = atualizar_leituras(
        equipamentos,
        forcar_anomalia_em=pedido.forcar_anomalia_em.upper() if pedido.forcar_anomalia_em else None,
        sensor_anomalia=pedido.sensor_anomalia,
    )
    return {"alertas": [alerta_para_api(a) for a in alertas], "novos_eventos": novos}


@router.get("/eventos", response_model=list[Evento], summary="Histórico de mudanças de estado")
async def get_eventos(limite: int = 20):
    return listar_eventos(limite=max(1, min(limite, 200)))
