"""
Dashboard de Telemetria
=======================
Mudanças da Sprint 4
--------------------
* Os cards e os gráficos leem a mesma série persistida que o Painel de Alertas,
  então as duas telas nunca mais discordam sobre o estado do mesmo ativo. Na
  Sprint 3 cada tela gerava a sua própria leitura em memória.
* Os limites desenhados nos gráficos são os do próprio equipamento, derivados da
  corrente nominal de placa, e não constantes globais.
* O selo de conexão reflete a idade real da última leitura.
* A placa do motor é renderizada localmente a partir da ficha técnica, com a
  origem de cada campo rotulada, em vez de uma foto de catálogo externa.
* Exportação da janela de telemetria em CSV, para rastreabilidade: o operador
  pode levar o dado que viu na tela para uma análise posterior.
"""

import streamlit as st

from components.alert_components import badge_conexao, card_metrica
from components.charts import grafico_sensor
from components.nameplate import campos_extraidos, placa_svg
from services import telemetry_service as tel
from services.alert_service import avaliar_equipamento
from services.feedback_service import estatisticas
from services.gateway import listar_equipamentos, registrar_feedback
from services.telemetry_service import ROTULOS, SENSORES, UNIDADES

st.header("📈 Dashboard de Telemetria")

equipamentos = listar_equipamentos()
if not equipamentos:
    st.info("Nenhum equipamento cadastrado.")
    st.stop()

tel.garantir_historico(equipamentos)

tags = [eq["tag"] for eq in equipamentos]
tag_vinda_do_painel = st.session_state.get("tag_dashboard", tags[0])
indice = tags.index(tag_vinda_do_painel) if tag_vinda_do_painel in tags else 0

col_sel, col_per = st.columns([2, 1])
tag = col_sel.selectbox("Motor (TAG)", tags, index=indice)
periodo = col_per.slider("Período (dias)", min_value=1, max_value=7, value=3)

eq = next(e for e in equipamentos if e["tag"] == tag)
alerta = avaliar_equipamento(eq)
leitura = alerta["leitura"]
limites = alerta["limites"]
df = tel.historico(eq, dias=periodo)

st.caption(
    f"🏭 {eq.get('planta')} › {eq.get('area')} · {eq['modelo']} · {eq['fabricante']} · "
    f"{eq['potencia_kw']} kW / {eq['tensao_v']} V"
)

# ── Estado operacional atual ─────────────────────────────────────────────
st.divider()
st.subheader("Estado operacional atual")

colunas = st.columns(4)
for col, sensor in zip(colunas, SENSORES):
    dado = alerta["por_sensor"][sensor]
    card_metrica(col, dado["rotulo"], dado["valor"], dado["unidade"], dado["status"])

colunas[3].markdown(
    f"""
    <div style="border-left:5px solid #3498db; background:#12121f; border-radius:8px; padding:14px;">
        <p style="color:#999; font-size:12px; margin:0;">🕐 Última leitura</p>
        <p style="color:white; font-size:15px; margin:6px 0;">{leitura['timestamp']}</p>
        {badge_conexao(alerta['online'], leitura['idade_s'])}
    </div>
    """,
    unsafe_allow_html=True,
)

st.info(f"📝 **Resumo do evento:** {alerta['resumo_nlp']}")
st.caption(f"Texto gerado por: {alerta['provedor_resumo']}")

# ── Feedback do operador sobre o resumo ──────────────────────────────────
# Canal de retorno sobre a qualidade do texto exibido. Hoje o resumo vem de
# regras; quando o modelo de NLP assumir, estes registros são o conjunto de
# avaliação que permite comparar as duas versões com dado real de operação.
col_ok, col_nok, col_obs = st.columns([1, 1, 3])
comentario = col_obs.text_input(
    "Comentário (opcional)",
    key=f"fb_obs_{tag}",
    placeholder="O que faltou ou sobrou nesse resumo?",
    label_visibility="collapsed",
)


def _enviar_feedback(util: bool):
    registrar_feedback(
        {
            "tag": tag,
            "status": alerta["status"],
            "resumo": alerta["resumo_nlp"],
            "util": util,
            "provedor": alerta["provedor_resumo"],
            "comentario": comentario,
        }
    )
    st.toast("Feedback registrado. Obrigado.", icon="✅")


if col_ok.button("👍 Resumo útil", use_container_width=True, key=f"fb_ok_{tag}"):
    _enviar_feedback(True)
if col_nok.button("👎 Pouco útil", use_container_width=True, key=f"fb_nok_{tag}"):
    _enviar_feedback(False)

estat = estatisticas()
if estat["total"]:
    st.caption(
        f"Avaliações registradas: {estat['total']} · "
        f"resumos considerados úteis: {estat['aproveitamento']}%"
    )

# ── Séries temporais ─────────────────────────────────────────────────────
st.divider()
st.subheader("Histórico de telemetria")
st.caption(
    f"{len(df)} leituras persistidas na janela de {periodo} dia(s), "
    "com as faixas de alerta e crítico deste ativo."
)

col_g1, col_g2 = st.columns(2)
with col_g1:
    st.plotly_chart(grafico_sensor(df, "temperatura", limites), use_container_width=True)
with col_g2:
    st.plotly_chart(grafico_sensor(df, "vibracao", limites), use_container_width=True)
st.plotly_chart(grafico_sensor(df, "corrente", limites), use_container_width=True)

with st.expander("📋 Limites operacionais aplicados a este ativo"):
    st.markdown(
        "\n".join(
            [
                "| Sensor | Alerta | Crítico | Origem |",
                "|---|---|---|---|",
                *[
                    f"| {ROTULOS[s]} ({UNIDADES[s]}) | {limites[s]['alerta']} | "
                    f"{limites[s]['critico']} | "
                    + (
                        "90% e 105% da corrente nominal de placa"
                        if s == "corrente"
                        else (
                            f"ISO 10816-1, classe {tel.classe_iso(float(eq.get('potencia_kw') or 0))}"
                            " (fronteiras B/C e C/D)"
                            if s == "vibracao"
                            else "padrão do projeto"
                        )
                    )
                    + " |"
                    for s in SENSORES
                ],
            ]
        )
    )

st.download_button(
    "⬇️ Exportar janela em CSV",
    data=df.to_csv(index=False).encode("utf-8"),
    file_name=f"telemetria_{tag}_{periodo}d.csv",
    mime="text/csv",
)

# ── Placa do motor ───────────────────────────────────────────────────────
st.divider()
st.subheader("Placa do motor")

col_img, col_ficha = st.columns([1, 1])
with col_img:
    st.image(placa_svg(eq), use_container_width=True)
    st.caption("Placa simulada, desenhada a partir do cadastro técnico do ativo.")

with col_ficha:
    st.markdown(
        "\n".join(
            [
                "| Campo | Valor | Confiança da leitura |",
                "|---|---|---|",
                *[
                    f"| **{c['campo']}** | {c['valor']} | "
                    f"{'-' if c['confianca'] is None else str(c['confianca']) + '%'} |"
                    for c in campos_extraidos(eq)
                ],
            ]
        )
    )
    st.caption(
        "A coluna de confiança está reservada para a leitura por visão computacional. "
        "Hoje os campos vêm do cadastro manual, e a interface rotula isso de forma explícita."
    )
