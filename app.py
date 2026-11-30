"""
DUO · Gêmeo Digital para Beneficiamento do Café
===============================================
Ponto de entrada da aplicação Streamlit.

Mudanças da Sprint 4
--------------------
* `st.set_page_config()` passou a ser a primeira chamada do script. Na Sprint 3
  ela vinha depois de `st.navigation()`, o que é ordem inválida para o Streamlit
  e, em versões mais novas, gera aviso de configuração ignorada.
* O ícone da barra lateral deixou de ser carregado de uma URL externa, então a
  aplicação abre normalmente em máquina sem internet, como a da apresentação.
* A barra lateral indica a origem dos dados em uso (repositório local ou API
  REST), o que torna visível a arquitetura desacoplada descrita na documentação.
* As telas saíram de `pages/` para `views/`. O Streamlit monta uma navegação
  automática para qualquer pasta chamada `pages`, que convivia com a navegação
  declarada em `st.navigation()`: a barra lateral mostrava a lista automática,
  com os nomes dos arquivos em minúsculas e sem ícones, e as telas podiam ser
  abertas por URL direta, fora da estrutura do app. Com a pasta renomeada, a
  única navegação é a declarada aqui.
"""

import streamlit as st

from services.settings import descricao_origem

st.set_page_config(
    page_title="DUO · Gêmeo Digital do Café",
    page_icon="☕",
    layout="wide",
    initial_sidebar_state="expanded",
)

paginas = [
    st.Page("views/00_painel_alertas.py", title="Painel de Alertas", icon="🚨", default=True),
    st.Page("views/01_consulta.py", title="Consulta de Equipamentos", icon="📋"),
    st.Page("views/02_cadastro.py", title="Cadastro Técnico", icon="➕"),
    st.Page("views/03_dados_brutos.py", title="Dados Brutos", icon="📊"),
    st.Page("views/04_plantas.py", title="Navegação por Planta", icon="🏭"),
    st.Page("views/05_dashboard.py", title="Dashboard de Telemetria", icon="📈"),
]

pg = st.navigation(paginas)

with st.sidebar:
    st.markdown("<div style='font-size:42px; line-height:1;'>☕</div>", unsafe_allow_html=True)
    st.title("DUO")
    st.caption("Gêmeo Digital para Beneficiamento do Café")
    st.divider()
    st.caption(f"Origem dos dados: {descricao_origem()}")
    st.caption("Sprint 4 · FIAP · Forzy Challenge")

pg.run()
