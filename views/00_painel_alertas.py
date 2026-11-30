"""
Painel de Alertas e Estados (tela inicial)
==========================================
Entrada do sistema: mostra o estado de todos os ativos antes de qualquer
seleção, com resumo textual do evento e recomendação de ação.

Mudanças da Sprint 4
--------------------
* Atualização automática com `st.fragment(run_every=...)`. Na Sprint 3 o timer
  era um `time.sleep(1)` seguido de `st.rerun()` no fim do script, o que
  recarregava a página inteira em loop e deixava a interface travada: qualquer
  clique disputava com o rerun. Agora só o bloco do painel se atualiza, e o
  resto da tela continua utilizável.
* Botão "Simular anomalia" liga a transição de estado na demonstração, usando o
  parâmetro `forcar_anomalia_em` que já existia no serviço e não era chamado.
* Filtro por planta, área e criticidade, para o painel servir de fila de
  trabalho quando a quantidade de ativos crescer.
* Histórico de eventos persistido em disco, então sobrevive ao recarregamento.
"""

import streamlit as st

from components.alert_components import (
    render_alert_card,
    render_evento_historico,
    tratar_navegacao_pendente,
)
from services import plant_service
from services import telemetry_service as tel
from services.gateway import (
    atualizar_leituras,
    listar_equipamentos,
    listar_eventos,
    obter_alertas,
    ultimo_erro,
)

INTERVALO_AUTO_S = 15

tratar_navegacao_pendente()

st.header("🚨 Painel de Alertas e Estados")
st.caption(
    "Acompanhamento contínuo do estado operacional dos ativos, com resumo do evento "
    "e recomendação de apoio à decisão para a equipe de manutenção."
)

equipamentos = listar_equipamentos()

erro_api = ultimo_erro()
if erro_api:
    st.warning(
        f"⚠️ {erro_api['mensagem']} O painel está exibindo os dados locais enquanto a API não responde."
        + (f" Trace: `{erro_api['trace_id']}`" if erro_api.get("trace_id") else "")
    )

if not equipamentos:
    st.info("Nenhum equipamento cadastrado ainda. Acesse **Cadastro Técnico** para adicionar.")
    st.stop()

# Garante que todo ativo tenha série histórica gravada antes da primeira leitura.
tel.garantir_historico(equipamentos)

# ── Filtros de trabalho ──────────────────────────────────────────────────
col_pl, col_ar, col_st = st.columns([1.4, 1.4, 1.2])
planta = col_pl.selectbox("Planta", ["Todas"] + plant_service.listar_plantas())
areas = plant_service.listar_areas(planta) if planta != "Todas" else []
area = col_ar.selectbox("Área", ["Todas"] + areas, disabled=planta == "Todas")
severidade = col_st.selectbox("Exibir", ["Todos os estados", "Somente CRÍTICO", "CRÍTICO e ALERTA"])

filtrados = plant_service.filtrar(
    equipamentos,
    planta=None if planta == "Todas" else planta,
    area=None if area in ("Todas", None) else area,
)

if not filtrados:
    st.warning("Nenhum ativo cadastrado nesta localização.")
    st.stop()

# ── Controles de atualização ─────────────────────────────────────────────
col_btn, col_auto, col_sim = st.columns([1.3, 1.6, 1.6])
atualizar = col_btn.button("🔄 Atualizar painel", type="primary", use_container_width=True)
auto = col_auto.checkbox(
    f"⏱️ Atualização automática ({INTERVALO_AUTO_S}s)",
    value=False,
    help="Atualiza apenas este painel, sem recarregar a página inteira.",
)
tags = [eq["tag"] for eq in filtrados]
tag_simulada = col_sim.selectbox("Simular anomalia em", ["Nenhum"] + tags)
simular = col_sim.button("⚡ Injetar desvio agora", use_container_width=True)

if "painel_carregado" not in st.session_state:
    st.session_state["painel_carregado"] = False


def _aplicar_atualizacao(forcar_tag=None):
    alertas, novos = atualizar_leituras(filtrados, forcar_anomalia_em=forcar_tag)
    st.session_state["novos_eventos"] = novos
    return alertas


@st.fragment(run_every=INTERVALO_AUTO_S if auto else None)
def painel():
    """
    Bloco que se auto-atualiza. Isolar o painel em um fragmento é o que mantém o
    resto da página responsiva durante a atualização automática.
    """
    gatilho_manual = atualizar or simular or not st.session_state["painel_carregado"]

    if gatilho_manual or auto:
        forcar = tag_simulada if (simular and tag_simulada != "Nenhum") else None
        alertas = _aplicar_atualizacao(forcar)
        st.session_state["painel_carregado"] = True
    else:
        alertas = obter_alertas(filtrados)

    # ── Notificação das transições de estado ─────────────────────────────
    for ev in st.session_state.get("novos_eventos", []):
        if ev["status"] == "CRÍTICO":
            st.error(
                f"🚨 **Novo alerta CRÍTICO** · {ev['tag']} passou de {ev['status_anterior']} "
                f"para CRÍTICO às {ev['timestamp'].split()[-1]}."
            )
        elif ev["status"] == "ALERTA":
            st.warning(
                f"⚠️ **Novo alerta** · {ev['tag']} passou de {ev['status_anterior']} "
                f"para ALERTA às {ev['timestamp'].split()[-1]}."
            )
        else:
            st.success(
                f"✅ **{ev['tag']} normalizou** · voltou ao estado saudável "
                f"às {ev['timestamp'].split()[-1]}."
            )

    ultima = alertas[0]["timestamp"] if alertas else "-"
    st.caption(f"🕐 Última leitura processada: **{ultima}**")

    # ── Resumo geral da frota ────────────────────────────────────────────
    criticos = sum(1 for a in alertas if a["status"] == "CRÍTICO")
    em_alerta = sum(1 for a in alertas if a["status"] == "ALERTA")
    saudaveis = sum(1 for a in alertas if a["status"] == "NORMAL")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("🔴 Críticos", criticos)
    m2.metric("🟡 Em atenção", em_alerta)
    m3.metric("🟢 Saudáveis", saudaveis)
    m4.metric("📍 Ativos no filtro", len(alertas))

    if severidade == "Somente CRÍTICO":
        visiveis = [a for a in alertas if a["status"] == "CRÍTICO"]
    elif severidade == "CRÍTICO e ALERTA":
        visiveis = [a for a in alertas if a["status"] in ("CRÍTICO", "ALERTA")]
    else:
        visiveis = alertas

    st.divider()
    st.subheader("Alertas por equipamento")

    if not visiveis:
        st.success("Nenhum ativo no estado selecionado. Operação dentro da faixa esperada.")
    for alerta in visiveis:
        render_alert_card(alerta, key_prefix="painel")

    st.divider()
    st.subheader("🕓 Histórico de eventos")

    eventos = listar_eventos(limite=20)
    if not eventos:
        st.caption("Nenhuma mudança de estado registrada até agora.")
    else:
        for evento in eventos:
            render_evento_historico(evento)


painel()
