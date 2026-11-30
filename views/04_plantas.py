"""
Navegação por Planta e Área
===========================
Mudanças da Sprint 4
--------------------
* A filtragem passou a ser real. Na Sprint 3 o seletor de planta e área existia,
  mas a tela listava todos os equipamentos em qualquer seleção, porque a
  localização não era um campo do cadastro.
* O card de ativo usa o status geral (pior dos três sensores). Antes classificava
  o motor apenas pela temperatura, de modo que vibração crítica aparecia verde.
* O card virou componente compartilhado, em vez de HTML escrito nesta página.
"""

import streamlit as st

from components.alert_components import render_equipment_card, tratar_navegacao_pendente
from services import plant_service
from services import telemetry_service as tel
from services.gateway import listar_equipamentos, obter_alertas

tratar_navegacao_pendente()

st.header("🏭 Navegação por Planta e Área")
st.caption("Selecione a planta e a área para ver o estado dos ativos daquela localização.")

equipamentos = listar_equipamentos()
if not equipamentos:
    st.info("Nenhum equipamento cadastrado. Acesse **Cadastro Técnico** para adicionar.")
    st.stop()

tel.garantir_historico(equipamentos)
contagem = plant_service.contar_por_area(equipamentos)

col_p, col_a = st.columns(2)
planta = col_p.selectbox("Planta", plant_service.listar_plantas())
areas = plant_service.listar_areas(planta)
area = col_a.selectbox(
    "Área",
    areas,
    format_func=lambda a: (
        f"{a} ({contagem.get((planta, a), 0)}"
        f" {'ativo' if contagem.get((planta, a), 0) == 1 else 'ativos'})"
    ),
)

st.divider()
st.subheader(f"Ativos · {planta} › {area}")

filtrados = plant_service.filtrar(equipamentos, planta=planta, area=area)

if not filtrados:
    st.warning(
        f"Nenhum ativo cadastrado em **{area}**. "
        "Use o **Cadastro Técnico** para incluir um equipamento nesta área."
    )
    st.stop()

alertas = obter_alertas(filtrados)

criticos = sum(1 for a in alertas if a["status"] == "CRÍTICO")
if criticos:
    st.error(f"🚨 {criticos} ativo(s) em estado crítico nesta área.")

colunas = st.columns(min(len(alertas), 3))
for idx, alerta in enumerate(alertas):
    with colunas[idx % len(colunas)]:
        render_equipment_card(alerta, key_prefix=f"planta_{planta}_{area}")
