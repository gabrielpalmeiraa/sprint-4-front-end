"""Endpoints de cadastro técnico dos ativos."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from api.schemas import Equipamento, EquipamentoAtualizar, EquipamentoCriar
from services import plant_service
from services import telemetry_service as tel
from services.equipment_service import (
    atualizar_equipamento,
    buscar_por_tag,
    cadastrar_equipamento,
    listar_equipamentos,
    tag_existe,
)

router = APIRouter(prefix="/v1", tags=["equipamentos"])


@router.get("/equipamentos", response_model=list[Equipamento], summary="Lista os ativos cadastrados")
async def get_equipamentos(planta: str | None = None, area: str | None = None):
    equipamentos = listar_equipamentos()
    return plant_service.filtrar(equipamentos, planta=planta, area=area)


@router.get("/equipamentos/{tag}", response_model=Equipamento, summary="Detalha um ativo pela TAG")
async def get_equipamento(tag: str):
    eq = buscar_por_tag(tag.upper())
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum ativo cadastrado com a TAG {tag.upper()}.",
        )
    return eq


@router.post(
    "/equipamentos",
    response_model=Equipamento,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um ativo",
)
async def post_equipamento(corpo: EquipamentoCriar):
    dados = corpo.model_dump()
    dados["tag"] = dados["tag"].strip().upper()
    if tag_existe(dados["tag"]):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe um ativo com a TAG {dados['tag']}.",
        )
    dados["planta"] = dados.get("planta") or plant_service.PLANTA_PADRAO
    dados["area"] = dados.get("area") or plant_service.AREA_PADRAO
    eq = cadastrar_equipamento(dados)
    tel.semear_historico(eq)
    return eq


@router.put("/equipamentos/{tag}", response_model=Equipamento, summary="Atualiza a ficha de um ativo")
async def put_equipamento(tag: str, corpo: EquipamentoAtualizar):
    eq = buscar_por_tag(tag.upper())
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Nenhum ativo cadastrado com a TAG {tag.upper()}.",
        )
    dados = {k: v for k, v in corpo.model_dump().items() if v is not None}
    return atualizar_equipamento(eq["id"], dados)


@router.get("/plantas", summary="Catálogo de plantas e áreas")
async def get_plantas():
    return [
        {"planta": planta, "areas": plant_service.listar_areas(planta)}
        for planta in plant_service.listar_plantas()
    ]
