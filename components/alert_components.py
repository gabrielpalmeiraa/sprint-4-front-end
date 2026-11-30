"""
Componentes de UI reutilizáveis
===============================
Blocos visuais compartilhados pelo Painel de Alertas, pela navegação por planta
e pelo dashboard de telemetria.

Mudanças da Sprint 4
--------------------
A Sprint 3 criou esta pasta, mas só o Painel de Alertas usava os componentes:
dashboard e navegação por planta continuavam com HTML escrito inline, o que
gerava três estilos de card ligeiramente diferentes para o mesmo conceito de
status. Agora os três consomem os mesmos componentes, e a paleta semântica mora
em um lugar só (`telemetry_service.CORES_STATUS`).
"""

from __future__ import annotations

import streamlit as st

from services.telemetry_service import ROTULOS, SENSORES, UNIDADES, get_cor_status

# ───────────────────────── Navegação entre telas ─────────────────────────
# A troca de página é feita em dois passos: o componente marca o destino em
# `session_state` e pede um rerun no escopo do app; a página de origem executa o
# `st.switch_page` no início do seu fluxo. Esse desenho é o que permite usar os
# mesmos cards dentro de um `st.fragment` (o painel com atualização automática),
# onde a navegação direta a partir do fragmento não é suportada.

NAV_KEY = "_nav_dashboard"


def solicitar_dashboard(tag: str) -> None:
    st.session_state["tag_dashboard"] = tag
    st.session_state[NAV_KEY] = True
    st.rerun(scope="app")


def tratar_navegacao_pendente(dashboard_page: str = "views/05_dashboard.py") -> None:
    """Chamar no topo de toda página que renderiza cards com atalho ao dashboard."""
    if st.session_state.pop(NAV_KEY, False):
        st.switch_page(dashboard_page)


ICONE_PRIORIDADE = {"alta": "🚨", "media": "⚠️", "baixa": "✅"}
ICONE_SENSOR = {"temperatura": "🌡️", "vibracao": "〰️", "corrente": "⚡"}


def _rgba(cor_hex: str, alpha: float) -> str:
    cor_hex = cor_hex.lstrip("#")
    r, g, b = (int(cor_hex[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


# ───────────────────────────── Elementos base ────────────────────────────

def badge_status(status: str, cor: str) -> str:
    return (
        f'<span style="background:{cor}; color:white; padding:2px 12px; border-radius:20px;'
        f' font-size:12px; font-weight:bold; white-space:nowrap;">⬤ {status}</span>'
    )


def badge_conexao(online: bool, idade_s: int) -> str:
    """
    Selo de conexão calculado pela idade da última leitura.

    Na Sprint 3 o selo "ONLINE" era texto fixo no HTML do dashboard e aparecia
    mesmo quando o dado tinha horas de atraso.
    """
    if online:
        return (
            '<span style="background:#2ecc71; color:white; padding:2px 10px; border-radius:20px;'
            ' font-size:12px;">● ONLINE</span>'
        )
    minutos = max(1, idade_s // 60)
    return (
        '<span style="background:#7f8c8d; color:white; padding:2px 10px; border-radius:20px;'
        f' font-size:12px;">○ SEM DADO há {minutos} min</span>'
    )


def card_metrica(container, rotulo: str, valor, unidade: str, status: str) -> None:
    """Card de leitura com barra lateral na cor do status. Usado pelo dashboard."""
    cor = get_cor_status(status)
    container.markdown(
        f"""
        <div style="border-left:5px solid {cor}; background:#12121f; border-radius:8px;
                    padding:14px; margin-bottom:4px;">
            <p style="color:#999; font-size:12px; margin:0;">{rotulo}</p>
            <h2 style="color:white; margin:4px 0;">{valor} {unidade}</h2>
            {badge_status(status, cor)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def linha_sensores(alerta: dict) -> str:
    """Resumo compacto dos três sensores, cada valor na cor do seu próprio status."""
    partes = []
    for sensor in SENSORES:
        dado = alerta["por_sensor"][sensor]
        cor = get_cor_status(dado["status"])
        partes.append(
            f'<span style="color:#ddd; font-size:13px; margin-right:14px;">'
            f'{ICONE_SENSOR[sensor]} <b style="color:{cor};">{dado["valor"]} {dado["unidade"]}</b>'
            f'</span>'
        )
    return "".join(partes)


# ─────────────────────────────── Cards ricos ─────────────────────────────

def render_recommendation_card(rec: dict, cor: str) -> None:
    """Card de apoio inicial à decisão, com prioridade e prazo sugerido."""
    icone = ICONE_PRIORIDADE.get(rec["prioridade"], "ℹ️")
    prazo = rec.get("prazo")
    rodape = (
        f'<p style="margin:8px 0 0 0; color:{cor}; font-size:12px; font-weight:700;">'
        f'Prazo sugerido: {prazo}</p>'
        if prazo
        else ""
    )
    st.markdown(
        f"""
        <div style="background:{_rgba(cor, 0.13)}; border:2px solid {cor}; border-radius:10px;
                    padding:14px 18px; margin:10px 0 4px 0;">
            <p style="margin:0; color:{cor}; font-weight:800; font-size:16px;">
                {icone} APOIO À DECISÃO: {rec['titulo']}
            </p>
            <p style="margin:6px 0 0 0; color:#f0f0f0; font-size:14px;">{rec['texto']}</p>
            {rodape}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_alert_card(alerta: dict, key_prefix: str = "") -> None:
    """Card completo de alerta: estado, leituras, resumo textual e recomendação."""
    eq = alerta["equipamento"]
    cor = alerta["cor"]
    planta = eq.get("planta", "")
    area = eq.get("area", "")

    st.markdown(
        f"""
        <div style="border-left:6px solid {cor}; background:#141425; border-radius:10px;
                    padding:16px 18px; margin-bottom:6px;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:10px;">
                <h4 style="margin:0; color:white;">{eq['tag']} · {eq['modelo']}</h4>
                {badge_status(alerta['status'], cor)}
            </div>
            <p style="color:#888; font-size:12px; margin:6px 0 10px 0;">
                🏭 {planta} › {area} &nbsp;|&nbsp; 🕐 {alerta['timestamp']} &nbsp;
                {badge_conexao(alerta['online'], alerta['leitura']['idade_s'])}
            </p>
            <p style="margin:0 0 10px 0;">{linha_sensores(alerta)}</p>
            <p style="color:#ddd; font-size:14px; margin:0;">
                <b>📝 Resumo do evento:</b> {alerta['resumo_nlp']}
            </p>
            <p style="color:#666; font-size:11px; margin:6px 0 0 0;">
                Texto gerado por: {alerta.get('provedor_resumo', 'regras')}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_recommendation_card(alerta["recomendacao"], cor)

    _, col_acao = st.columns([3, 1])
    with col_acao:
        if st.button(
            "📊 Ver Dashboard",
            key=f"{key_prefix}_dash_{eq['tag']}",
            use_container_width=True,
        ):
            solicitar_dashboard(eq["tag"])
    st.markdown("<div style='margin-bottom:18px;'></div>", unsafe_allow_html=True)


def render_equipment_card(alerta: dict, key_prefix: str = "planta") -> None:
    """
    Card compacto de ativo, usado na grade da navegação por planta.

    O status aqui é o status geral do ativo (pior dos três sensores). Na Sprint 3
    esta tela classificava o motor apenas pela temperatura.
    """
    eq = alerta["equipamento"]
    cor = alerta["cor"]

    st.markdown(
        f"""
        <div style="border:2px solid {cor}; border-radius:12px; padding:18px; text-align:center;
                    background:#1a1a2e; margin-bottom:12px;">
            <p style="color:#aaa; font-size:12px; margin:0;">TAG</p>
            <h3 style="color:white; margin:4px 0;">{eq['tag']}</h3>
            <p style="color:#ccc; font-size:13px; margin:0;">{eq['modelo']} · {eq['fabricante']}</p>
            <hr style="border-color:#333; margin:10px 0;">
            <h4 style="color:{cor}; margin:6px 0;">⬤ {alerta['status']}</h4>
            <p style="margin:6px 0;">{linha_sensores(alerta)}</p>
            <p style="color:#888; font-size:11px; margin-top:8px;">
                {alerta['timestamp']}<br>{badge_conexao(alerta['online'], alerta['leitura']['idade_s'])}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button(
        "📊 Ver Dashboard",
        key=f"{key_prefix}_dash_{eq['tag']}",
        use_container_width=True,
    ):
        solicitar_dashboard(eq["tag"])


def render_evento_historico(evento: dict) -> None:
    """Item do histórico de eventos, com a transição de estado explícita."""
    cor = evento["cor"]
    anterior = evento.get("status_anterior")
    transicao = (
        f'{anterior} → <b>{evento["status"]}</b>' if anterior else f'<b>{evento["status"]}</b>'
    )
    sensor = evento.get("sensor")
    origem = f' · {ROTULOS[sensor]} ({UNIDADES[sensor]})' if sensor in ROTULOS else ""
    st.markdown(
        f"""
        <div style="border-left:4px solid {cor}; padding:8px 14px; margin-bottom:6px;
                    background:#101020; border-radius:6px;">
            <span style="color:#888; font-size:12px;">{evento['timestamp']}</span> ·
            <b style="color:white;">{evento['tag']}</b>
            <span style="color:{cor}; font-weight:bold;"> {transicao}</span>
            <span style="color:#777; font-size:12px;">{origem}</span>
            <p style="color:#aaa; font-size:12px; margin:4px 0 0 0;">{evento['resumo']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
