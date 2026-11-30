"""
Autenticação por API Key
========================
A API do DUO roda na rede industrial e serve a interface de operação, então a
proteção precisa ser simples de operar e não depender de um provedor de
identidade: chave estática no header `X-API-Key`, lida de variável de ambiente.

A comparação usa `secrets.compare_digest` para não vazar informação pelo tempo
de resposta. O endpoint `/health` fica fora da proteção, para que a sonda de
disponibilidade do ambiente não precise de credencial.
"""

from __future__ import annotations

import secrets

from fastapi import Header, HTTPException, status

from services.settings import api_key

HEADER_API_KEY = "X-API-Key"


async def validar_api_key(x_api_key: str | None = Header(default=None, alias=HEADER_API_KEY)) -> str:
    esperado = api_key()
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Credencial ausente. Envie o header {HEADER_API_KEY}.",
        )
    if not secrets.compare_digest(x_api_key, esperado):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credencial inválida para este ambiente.",
        )
    return x_api_key
