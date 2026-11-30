"""Endpoints de telemetria: série histórica e registro de leitura de campo."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from api.schemas import Leitura, LeituraManual
from services import telemetry_service as tel
from services.equipment_service import buscar_por_tag

router = APIRouter(prefix="/v1", tags=["telemetria"])


def _equipamento_ou_404(tag: str) -> dict:
    eq = buscar_por_tag(tag.upper())
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum ativo cadastrado com a TAG {tag.upper()}.",
        )
    return eq


@router.get("/telemetria/{tag}", summary="Série temporal persistida do ativo")
async def get_telemetria(tag: str, dias: int = 3):
    eq = _equipamento_ou_404(tag)
    dias = max(1, min(dias, 7))
    df = tel.historico(eq, dias=dias)
    return {
        "tag": eq["tag"],
        "dias": dias,
        "limites": tel.limites_para(eq),
        "total_leituras": int(len(df)),
        "leituras": [
            {
                "timestamp": ts.isoformat(timespec="seconds"),
                "temperatura": float(t),
                "vibracao": float(v),
                "corrente": float(c),
            }
            for ts, t, v, c in zip(df["timestamp"], df["temperatura"], df["vibracao"], df["corrente"])
        ],
    }


@router.get("/telemetria/{tag}/atual", response_model=Leitura, summary="Última leitura do ativo")
async def get_leitura_atual(tag: str):
    return tel.leitura_atual(_equipamento_ou_404(tag))


@router.post(
    "/telemetria/{tag}",
    response_model=Leitura,
    status_code=status.HTTP_201_CREATED,
    summary="Registra uma leitura de campo (human-in-the-loop)",
)
async def post_leitura(tag: str, corpo: LeituraManual):
    eq = _equipamento_ou_404(tag)
    return tel.registrar_leitura_manual(eq, corpo.model_dump())
