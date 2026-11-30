"""
Serviço de Equipamentos
=======================
Camada de acesso aos dados da ficha técnica dos ativos (CRUD sobre JSON local).

Mudanças da Sprint 4
--------------------
* `atualizar_equipamento()` passou a ser realmente usado: a Sprint 3 já tinha a
  função, mas nenhuma tela chamava, então não havia como corrigir um cadastro.
* Novos campos de localização (`planta`, `area`) e de limites operacionais por
  ativo (`limites`), que alimentam a navegação por planta e o cálculo de status.
* `normalizar()` aplica valores padrão aos registros gravados antes da Sprint 4,
  evitando quebra de tela por campo ausente.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from services.plant_service import AREA_PADRAO, PLANTA_PADRAO

DATA_PATH = Path(__file__).parent.parent / "data" / "equipamentos.json"

CAMPOS_PADRAO = {
    "planta": PLANTA_PADRAO,
    "area": AREA_PADRAO,
    "num_serie": "",
    "ano_fabricacao": None,
    "corrente_a": 0.0,
    "rotacao_rpm": 0,
    "fator_potencia": None,
    "observacoes": "",
    "limites": {},
}


def _load() -> list:
    if not DATA_PATH.exists() or DATA_PATH.stat().st_size == 0:
        return []
    with open(DATA_PATH, "r", encoding="utf-8") as fp:
        return json.load(fp)


def _save(dados: list) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as fp:
        json.dump(dados, fp, ensure_ascii=False, indent=2)


def normalizar(eq: dict) -> dict:
    """Garante que todo registro tenha os campos esperados pelas telas."""
    completo = {**CAMPOS_PADRAO, **eq}
    completo["limites"] = completo.get("limites") or {}
    return completo


def listar_equipamentos() -> list:
    return [normalizar(eq) for eq in _load()]


def buscar_equipamento(eq_id: str) -> Optional[dict]:
    return next((eq for eq in listar_equipamentos() if eq["id"] == eq_id), None)


def buscar_por_tag(tag: str) -> Optional[dict]:
    return next((eq for eq in listar_equipamentos() if eq["tag"] == tag), None)


def tag_existe(tag: str, ignorar_id: str | None = None) -> bool:
    """Impede TAG duplicada, que na Sprint 3 era aceita sem nenhuma validação."""
    return any(
        eq["tag"].strip().upper() == tag.strip().upper() and eq["id"] != ignorar_id
        for eq in listar_equipamentos()
    )


def cadastrar_equipamento(dados: dict) -> dict:
    equipamentos = _load()
    novo = normalizar(
        {
            "id": str(uuid.uuid4()),
            "criado_em": datetime.now().isoformat(timespec="seconds"),
            **dados,
        }
    )
    equipamentos.append(novo)
    _save(equipamentos)
    return novo


def atualizar_equipamento(eq_id: str, dados: dict) -> Optional[dict]:
    equipamentos = _load()
    for i, eq in enumerate(equipamentos):
        if eq["id"] == eq_id:
            atualizado = normalizar({**eq, **dados, "atualizado_em": datetime.now().isoformat(timespec="seconds")})
            equipamentos[i] = atualizado
            _save(equipamentos)
            return atualizado
    return None
