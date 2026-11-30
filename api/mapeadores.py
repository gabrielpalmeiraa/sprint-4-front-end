"""
Tradução entre o modelo interno e os contratos da API.

Mantida separada dos serviços para que a mudança de contrato da API (adicionar
um campo na resposta, por exemplo) não exija mexer na regra de negócio.
"""

from __future__ import annotations


def alerta_para_api(alerta: dict) -> dict:
    eq = alerta["equipamento"]
    return {
        "tag": eq["tag"],
        "modelo": eq["modelo"],
        "planta": eq.get("planta"),
        "area": eq.get("area"),
        "status": alerta["status"],
        "sensor_critico": alerta["sensor_critico"],
        "cor": alerta["cor"],
        "timestamp": alerta["timestamp"],
        "online": alerta["online"],
        "leitura": alerta["leitura"],
        "limites": alerta["limites"],
        "resumo": alerta["resumo_nlp"],
        "provedor_resumo": alerta["provedor_resumo"],
        "recomendacao": alerta["recomendacao"],
    }
