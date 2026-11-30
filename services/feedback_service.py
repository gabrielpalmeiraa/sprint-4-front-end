"""
Feedback do operador sobre os resumos gerados
=============================================
Registra se o resumo textual exibido para um evento foi útil.

Por que existe
--------------
O resumo do painel é hoje gerado por regras e amanhã será gerado por um modelo
de NLP. Sem um canal de retorno, não há como saber se o texto ajudou o operador
a decidir. O feedback fica gravado junto com a TAG, o status e o texto avaliado,
formando o conjunto de exemplos que servirá para ajustar o modelo e para medir
qualidade entre versões.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

FEEDBACK_PATH = Path(__file__).parent.parent / "data" / "feedback.json"
MAX_REGISTROS = 500


def listar_feedback(limite: int = 50) -> list:
    if not FEEDBACK_PATH.exists() or FEEDBACK_PATH.stat().st_size == 0:
        return []
    with open(FEEDBACK_PATH, "r", encoding="utf-8") as fp:
        return json.load(fp)[:limite]


def registrar_feedback(
    tag: str,
    status: str,
    resumo: str,
    util: bool,
    provedor: str,
    comentario: str = "",
    trace_id: str | None = None,
) -> dict:
    registro = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "tag": tag,
        "status": status,
        "resumo": resumo,
        "util": bool(util),
        "provedor": provedor,
        "comentario": comentario.strip(),
        "trace_id": trace_id,
    }
    todos = [registro] + listar_feedback(limite=MAX_REGISTROS)
    FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(FEEDBACK_PATH, "w", encoding="utf-8") as fp:
        json.dump(todos[:MAX_REGISTROS], fp, ensure_ascii=False, indent=2)
    return registro


def estatisticas() -> dict:
    registros = listar_feedback(limite=MAX_REGISTROS)
    total = len(registros)
    uteis = sum(1 for r in registros if r["util"])
    return {
        "total": total,
        "uteis": uteis,
        "nao_uteis": total - uteis,
        "aproveitamento": round(uteis / total * 100, 1) if total else None,
    }
