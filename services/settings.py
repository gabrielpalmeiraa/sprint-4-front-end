"""
Configuração da aplicação
=========================
Centraliza a escolha da origem dos dados e as credenciais da API.

Esta é a peça que torna visível o desacoplamento defendido desde a Sprint 1: a
mesma interface Streamlit roda lendo o repositório JSON local ou consumindo a
API REST do projeto, decidido por variável de ambiente, sem alterar nenhuma
página.

    DUO_DATA_SOURCE=local   (padrão) lê e grava em data/*.json
    DUO_DATA_SOURCE=api     consome http://localhost:8000 via HTTP
"""

from __future__ import annotations

import os

ORIGEM_LOCAL = "local"
ORIGEM_API = "api"

API_URL_PADRAO = "http://localhost:8000"
API_KEY_PADRAO = "duo-dev-key"


def origem_dados() -> str:
    valor = os.getenv("DUO_DATA_SOURCE", ORIGEM_LOCAL).strip().lower()
    return ORIGEM_API if valor == ORIGEM_API else ORIGEM_LOCAL


def usar_api() -> bool:
    return origem_dados() == ORIGEM_API


def api_url() -> str:
    return os.getenv("DUO_API_URL", API_URL_PADRAO).rstrip("/")


def api_key() -> str:
    return os.getenv("DUO_API_KEY", API_KEY_PADRAO)


def timeout_s() -> float:
    return float(os.getenv("DUO_API_TIMEOUT", "5"))


def descricao_origem() -> str:
    if usar_api():
        return f"API REST ({api_url()})"
    return "repositório local (data/*.json)"
