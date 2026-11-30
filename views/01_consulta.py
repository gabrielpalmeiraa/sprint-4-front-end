"""
Consulta de Equipamentos
========================
Mudanças da Sprint 4
--------------------
* A tabela mostra localização e estado operacional atual de cada ativo, então a
  consulta deixou de ser só uma lista de fichas e passou a ser um ponto de
  entrada para o diagnóstico.
* Botões de atalho para editar a ficha e para abrir o dashboard do ativo.
* Busca por TAG, modelo ou fabricante.
"""

import pandas as pd
import streamlit as st

from components.alert_components import tratar_navegacao_pendente
from services import telemetry_service as tel
from services.gateway import listar_equipamentos, obter_alertas

tratar_navegacao_pendente()

st.header("📋 Consulta de Equipamentos")

equipamentos = listar_equipamentos()
if not equipamentos:
    st.info("Nenhum equipamento cadastrado ainda. Acesse **Cadastro Técnico** para adicionar.")
    st.stop()

tel.garantir_historico(equipamentos)

busca = st.text_input("🔎 Buscar por TAG, modelo ou fabricante", placeholder="EQ-001, WEG, W22")
if busca:
    termo = busca.strip().lower()
    equipamentos = [
        eq
        for eq in equipamentos
        if termo in eq["tag"].lower()
        or termo in eq["modelo"].lower()
        or termo in eq["fabricante"].lower()
    ]

if not equipamentos:
    st.warning("Nenhum ativo encontrado para esse termo.")
    st.stop()

alertas = {a["equipamento"]["tag"]: a for a in obter_alertas(equipamentos)}

df = pd.DataFrame(
    [
        {
            "Estado": {"CRÍTICO": "🔴 Crítico", "ALERTA": "🟡 Atenção", "NORMAL": "🟢 Normal"}[
                alertas[eq["tag"]]["status"]
            ],
            "TAG": eq["tag"],
            "Modelo": eq["modelo"],
            "Fabricante": eq["fabricante"],
            "Planta": eq.get("planta", "-"),
            "Área": eq.get("area", "-"),
            "Potência (kW)": eq["potencia_kw"],
            "Tensão (V)": eq["tensao_v"],
            "Corrente nom. (A)": eq.get("corrente_a", "-"),
            "Cadastrado em": pd.to_datetime(eq["criado_em"]).strftime("%d/%m/%Y %H:%M"),
        }
        for eq in equipamentos
    ]
)

st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("🔍 Abrir ficha técnica")

opcoes = {f"{eq['tag']} · {eq['modelo']}": eq for eq in equipamentos}
selecionado = st.selectbox("Selecione o equipamento:", list(opcoes.keys()))
eq = opcoes[selecionado]
alerta = alertas[eq["tag"]]

col1, col2, col3, col4 = st.columns(4)
col1.metric("TAG", eq["tag"])
col2.metric("Potência", f"{eq['potencia_kw']} kW")
col3.metric("Tensão", f"{eq['tensao_v']} V")
col4.metric("Estado atual", alerta["status"])

with st.expander("📄 Ficha técnica completa", expanded=True):
    c1, c2 = st.columns(2)
    with c1:
        st.write(f"**Modelo:** {eq['modelo']}")
        st.write(f"**Fabricante:** {eq['fabricante']}")
        st.write(f"**Nº de série:** {eq.get('num_serie') or '-'}")
        st.write(f"**Ano de fabricação:** {eq.get('ano_fabricacao') or '-'}")
        st.write(f"**Planta:** {eq.get('planta', '-')}")
        st.write(f"**Área:** {eq.get('area', '-')}")
    with c2:
        st.write(f"**Potência:** {eq['potencia_kw']} kW")
        st.write(f"**Tensão:** {eq['tensao_v']} V")
        st.write(f"**Corrente nominal:** {eq.get('corrente_a') or '-'} A")
        st.write(f"**Rotação nominal:** {eq.get('rotacao_rpm') or '-'} RPM")
        st.write(f"**Fator de potência:** {eq.get('fator_potencia') or '-'}")
        st.write(f"**Última leitura:** {alerta['timestamp']}")

    if eq.get("observacoes"):
        st.write(f"**Observações:** {eq['observacoes']}")

col_edit, col_dash = st.columns(2)
if col_edit.button("✏️ Editar ficha", use_container_width=True):
    st.session_state["editar_id"] = eq["id"]
    st.switch_page("views/02_cadastro.py")
if col_dash.button("📊 Ver dashboard", type="primary", use_container_width=True):
    st.session_state["tag_dashboard"] = eq["tag"]
    st.switch_page("views/05_dashboard.py")
