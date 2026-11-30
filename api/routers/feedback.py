"""Endpoints de feedback do operador sobre os resumos exibidos."""

from __future__ import annotations

from fastapi import APIRouter, status

from api.observabilidade import trace_id_atual
from api.schemas import FeedbackPedido
from services.feedback_service import estatisticas, listar_feedback, registrar_feedback

router = APIRouter(prefix="/v1", tags=["feedback"])


@router.post(
    "/feedback",
    status_code=status.HTTP_201_CREATED,
    summary="Registra se o resumo exibido foi útil para a decisão",
)
async def post_feedback(corpo: FeedbackPedido):
    registro = registrar_feedback(
        tag=corpo.tag,
        status=corpo.status,
        resumo=corpo.resumo,
        util=corpo.util,
        provedor=corpo.provedor,
        comentario=corpo.comentario,
        trace_id=trace_id_atual(),
    )
    return {"registrado": True, "trace_id": registro["trace_id"]}


@router.get("/feedback", summary="Feedback registrado e aproveitamento dos resumos")
async def get_feedback(limite: int = 50):
    return {"estatisticas": estatisticas(), "registros": listar_feedback(limite=limite)}
