"""
Serviço de Plantas e Áreas
==========================
Catálogo de plantas/áreas da Forzy e agrupamento dos ativos por localização.

Por que este módulo existe (Sprint 4)
-------------------------------------
Na Sprint 3 a navegação por planta era decorativa: o seletor existia, mas o
cadastro não tinha campo de localização, então a tela exibia TODOS os
equipamentos em QUALQUER área selecionada (o próprio código trazia o comentário
"usa todos pois localização é simulada"). Agora planta e área são campos da
ficha técnica e a filtragem é real.
"""

from __future__ import annotations

PLANTAS = {
    "Planta Sul · MG": ["Área de Beneficiamento", "Área de Secagem"],
    "Planta Norte · MG": ["Área de Triagem", "Área de Embalagem"],
}

PLANTA_PADRAO = "Planta Sul · MG"
AREA_PADRAO = "Área de Beneficiamento"


def listar_plantas() -> list:
    return list(PLANTAS.keys())


def listar_areas(planta: str) -> list:
    return PLANTAS.get(planta, [])


def localizacao(eq: dict) -> tuple[str, str]:
    """Planta e área do equipamento, com fallback para ativos cadastrados antes da Sprint 4."""
    return eq.get("planta") or PLANTA_PADRAO, eq.get("area") or AREA_PADRAO


def filtrar(equipamentos: list, planta: str | None = None, area: str | None = None) -> list:
    """Filtra ativos por planta e área. Sem filtro, devolve a lista inteira."""
    resultado = []
    for eq in equipamentos:
        eq_planta, eq_area = localizacao(eq)
        if planta and eq_planta != planta:
            continue
        if area and eq_area != area:
            continue
        resultado.append(eq)
    return resultado


def contar_por_area(equipamentos: list) -> dict:
    """Quantidade de ativos por (planta, área), usado nos seletores de navegação."""
    contagem: dict = {}
    for eq in equipamentos:
        chave = localizacao(eq)
        contagem[chave] = contagem.get(chave, 0) + 1
    return contagem
