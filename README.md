# DUO · Gêmeo Digital para Beneficiamento do Café

**FIAP · Forzy Challenge · Front End & Mobile Development**

Interface de operação de um gêmeo digital aplicado ao motor elétrico trifásico
WEG W22 da linha de beneficiamento de café da Forzy. O sistema cadastra o ativo,
acompanha sua telemetria, classifica o estado operacional e entrega ao time de
manutenção o alerta, o resumo do evento e a recomendação de ação.

Integrantes: Gabriel Palmeira (RM 563522) e Mayara Mota (RM 563887).

📄 **[Documentação final da Sprint 4](docs/DOCUMENTACAO_FINAL.md)** ·
📘 **[versão em PDF, formatada pela ABNT NBR 14724](docs/DUO_Sprint4_Documentacao_Final.pdf)**

---

## Como rodar

Requisitos: Python 3.9 ou superior.

```bash
pip3 install -r requirements.txt
python3 -m streamlit run app.py
```

A aplicação abre em http://localhost:8501, já no Painel de Alertas. Na primeira
execução o histórico de telemetria dos ativos é semeado automaticamente.

### API REST (protótipo da Sprint 4)

```bash
export DUO_API_KEY=duo-dev-key
python3 -m uvicorn api.main:app --reload --port 8000
```

Documentação interativa em http://localhost:8000/docs.

### Interface consumindo a API em vez do JSON local

```bash
export DUO_DATA_SOURCE=api
export DUO_API_URL=http://localhost:8000
export DUO_API_KEY=duo-dev-key
python3 -m streamlit run app.py
```

A barra lateral indica qual origem está em uso. Se a API ficar indisponível, a
interface avisa e volta a servir os dados locais.

### Testes

```bash
pip install -r requirements.txt   # inclui o pytest
python3 -m pytest -q
```

### Gerar o PDF da documentação

O PDF em `docs/` é produzido a partir do mesmo markdown da documentação, com a
formatação da ABNT NBR 14724 (capa, folha de rosto, sumário paginado, listas de
figuras e de quadros, referências e apêndices).

```bash
pip install markdown weasyprint pypdf
python3 docs/gerar_pdf_abnt.py
```

---

## Funcionalidades por sprint

**Sprint 1 · Fundamentos do ativo**
- Cadastro técnico com ficha completa
- Consulta dos equipamentos cadastrados
- Conversão de sinais brutos do ADC em unidades de engenharia

**Sprint 2 · Visualização operacional**
- Navegação por planta e área
- Dashboard de telemetria (temperatura, vibração e corrente)
- Séries temporais com faixas de alerta e crítico
- Cores semânticas por estado do ativo

**Sprint 3 · Inteligência operacional**
- Painel de Alertas e Estados como tela inicial
- Resumo textual do evento (ponto de integração com NLP)
- Cards de apoio à decisão para a manutenção
- Atualização manual e automática, com histórico de eventos

**Sprint 4 · Consolidação, correções e arquitetura**
- Fonte única de telemetria persistida, consumida por todas as telas
- Limites operacionais derivados da placa do motor e da ISO 10816-1
- Planta e área reais no cadastro, com filtragem efetiva
- Atualização automática sem bloquear a interface (`st.fragment`)
- Simulação de anomalia sob demanda, para demonstrar a transição de estado
- Edição de ficha técnica e validação de TAG duplicada
- Conversão de sinais compatível com o hardware (ESP32 e ACS712)
- Placa do motor desenhada a partir do cadastro, sem dependência externa
- API REST com API Key, trace_id, erros amigáveis e feedback dos resumos
- Limite de vibração resolvido pela classe da máquina na ISO 10816-1
- 44 testes automatizados, incluindo testes de interface

---

## Tecnologias

Python · Streamlit · Plotly · Pandas · FastAPI · Pydantic · httpx · pytest

## Estrutura

```
sprint-4-front-end/
├── app.py           Entrada da aplicação e navegação
├── views/           Telas
├── components/      Componentes de UI reutilizáveis
├── services/        Regra de negócio, sem dependência de Streamlit
├── api/             Protótipo de back-end REST
├── tests/           Testes automatizados
├── data/            Cadastro e estado de execução
└── docs/            Documentação final e evidências
```

A regra de negócio vive em `services/` e não importa Streamlit. É isso que
permite que as telas e a API consumam exatamente os mesmos módulos.
