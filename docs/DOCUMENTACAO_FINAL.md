# DUO: Gêmeo Digital para a Linha de Beneficiamento de Café

Documentação final do projeto · Challenge Sprint 4 · Front End & Mobile Development · FIAP

Gabriel Palmeira (RM 563522) · Mayara Mota (RM 563887) · Turma 2TIAPY · São Paulo, 2026

Repositório: https://github.com/gabrielpalmeiraa/sprint-4-front-end

> Este arquivo é a versão de leitura no GitHub. A versão formatada segundo a
> ABNT NBR 14724, com capa, folha de rosto, sumário paginado, listas de figuras
> e de quadros e referências, está em `docs/DUO_Sprint4_Documentacao_Final.pdf`
> e é gerada a partir deste mesmo texto por `docs/gerar_pdf_abnt.py`.

## RESUMO

Este documento apresenta a entrega final da disciplina de Front End & Mobile
Development no Challenge Forzy, cujo objeto é o DUO, interface de operação de um
gêmeo digital aplicado ao motor elétrico trifásico WEG W22 da linha de
beneficiamento de café. O problema de origem é a descoberta tardia do desvio de
um ativo: a equipe de manutenção só percebe a anomalia quando a parada já
ocorreu, porque o dado de operação não é coletado de forma contínua ou está
disperso em planilhas e leituras pontuais de campo. As três sprints anteriores
construíram o cadastro técnico, a visualização operacional e o painel de alertas.
A Sprint 4 não acrescentou requisito novo de produto: dedicou-se à consolidação,
à correção de defeitos de consistência e aderência normativa e à proposta de
arquitetura de produção. O trabalho partiu de uma revisão tela a tela da entrega
anterior, que identificou dez lacunas, entre elas a existência de dois geradores
independentes de telemetria para o mesmo ativo, limites operacionais fixos
incompatíveis com a placa do motor e com a ISO 10816-1, e um laço de atualização
que bloqueava a interface. Como resposta, criou-se uma fonte única de leituras
persistida em disco, os limites passaram a derivar da ficha técnica de cada
ativo e da classe da máquina na norma de vibração, a atualização automática foi
isolada em fragmento e a conversão de sinais foi reescrita para o hardware
previsto, um ESP32 com sensor ACS712. Como seção opcional, a separação entre
front end e back end foi implementada como protótipo funcional em FastAPI, com
autenticação por chave, identificador de rastreio por requisição e degradação
graciosa para a origem local. O resultado foi verificado por 44 testes
automatizados e por evidências visuais capturadas na mesma execução, que
comparam o comportamento anterior e o atual.

**Palavras-chave:** gêmeo digital; manutenção preditiva; interface de operação;
Streamlit; ISO 10816-1.

## 1 INTRODUÇÃO

O DUO é a interface de operação de um gêmeo digital aplicado ao motor elétrico
trifásico WEG W22 da linha de beneficiamento de café da Forzy. Entende-se por
gêmeo digital a representação virtual de um sistema físico mantida em
correspondência com ele ao longo do ciclo de vida, de modo que o comportamento
observado no ativo real possa ser interrogado e antecipado no modelo
(GRIEVES; VICKERS, 2017). Na indústria, a aplicação mais difundida do conceito
é justamente o monitoramento de condição e a manutenção preditiva de ativos
rotativos (TAO et al., 2019).

O problema de origem é conhecido no chão de fábrica: a equipe de manutenção
descobre o desvio de um ativo tarde demais, quando a parada já aconteceu, porque
o dado de operação ou não é coletado de forma contínua, ou está espalhado em
planilhas e leituras pontuais feitas em campo. A contribuição da disciplina de
Front End nesse cenário é a camada pela qual esse dado chega ao operador e se
converte em decisão de manutenção.

### 1.1 Objetivos

O objetivo geral desta sprint é consolidar a interface construída nas três
entregas anteriores em um sistema coerente, verificável e pronto para receber as
fontes de dados reais do Challenge. Desdobra-se nos seguintes objetivos
específicos:

a) revisar a entrega da Sprint 3 tela a tela e módulo a módulo, levantando as
lacunas que comprometem a confiança do operador no que a interface exibe;

b) corrigir essas lacunas, com prioridade para a consistência entre telas e para
a aderência aos dados de placa do ativo e às normas aplicáveis;

c) tornar demonstrável, de ponta a ponta, a jornada que o Challenge pede, do
monitoramento até a recomendação de manutenção;

d) propor e prototipar a separação entre front end e back end, verificando na
prática o desacoplamento afirmado desde a primeira sprint;

e) registrar, com evidência, o que foi feito, o que não foi e por quê.

### 1.2 Trajetória das sprints

**Quadro: Entregas da disciplina de Front End por sprint**

| Sprint | Entrega | Resultado para a operação |
|---|---|---|
| 1 | Cadastro técnico e visualização de dados brutos | O sistema passou a conhecer o ativo |
| 2 | Navegação por planta, dashboard e séries temporais | O operador passou a ver o estado do ativo |
| 3 | Painel de alertas, resumos textuais e apoio à decisão | O sistema passou a avisar o operador |
| 4 | Consolidação, correções e arquitetura de produção | Documentada nesta entrega |

*Fonte: elaborado pelos autores (2026).*

### 1.3 Organização do documento

A seção 2 compara a entrega atual com a da Sprint 3, apresentando o diagnóstico
que orientou o trabalho e cada correção com a evidência correspondente. A seção 3
reúne os diferenciais e os resultados da solução. A seção 4 lista as pendências,
com a justificativa de cada uma, e as melhorias futuras em ordem de prioridade.
A seção 5 descreve o protótipo de separação entre front end e back end, que
atende à proposta opcional do enunciado. A seção 6 traz as considerações finais.
Os apêndices reúnem as instruções de execução e a estrutura do projeto.

Toda afirmação feita aqui tem como evidência um trecho de código, uma imagem da
aplicação em execução ou um teste automatizado que a verifica.

## 2 EVOLUÇÃO DESDE A SPRINT 3

### 2.1 Ponto de partida

A entrega da Sprint 3, preservada no repositório como primeiro commit desta
sprint e demonstrada no vídeo disponível em https://youtu.be/Pg_XGtbdGbc,
continha:

a) seis telas em Streamlit, declaradas em `st.navigation()`: painel de alertas,
consulta, cadastro, dados brutos, navegação por planta e dashboard;

b) `services/alert_service.py`, com status operacional, resumo textual e
recomendação de manutenção, consumido pelas telas por uma única função;

c) `components/alert_components.py`, com os cards do painel;

d) `services/data_generator.py`, gerando telemetria simulada em memória;

e) persistência do cadastro em `data/equipamentos.json`, com um único ativo.

A arquitetura estava correta na intenção: a regra de negócio vivia em `services/`,
separada das telas. O que faltava era consistência entre o que cada tela mostrava
e aderência ao hardware e à operação reais.

### 2.2 Diagnóstico

Antes de escrever qualquer linha de código, a entrega anterior foi revisada tela
a tela e módulo a módulo. O levantamento do Quadro a seguir é o que orientou todo
o trabalho desta sprint.

**Quadro: Lacunas identificadas na revisão da Sprint 3**

| # | Lacuna | Impacto para o operador |
|---|---|---|
| 1 | Painel e dashboard geravam leituras independentes para o mesmo ativo | O mesmo motor aparecia em ALERTA em uma tela e NORMAL na outra |
| 2 | Navegação por planta não filtrava, pois o cadastro não tinha localização | Todos os ativos apareciam em qualquer área selecionada |
| 3 | Status do card de planta usava apenas a temperatura | Vibração crítica aparecia como ativo saudável |
| 4 | Limites de corrente fixos em 20 A e 25 A | O WEG W22, de 28,5 A nominais, entraria em alerta operando na carga de placa |
| 5 | Limite de vibração fixo em 4,5 mm/s, atribuído à classe II da ISO 10816-1 | O valor é o da classe III; motores de até 15 kW só alarmariam muito além do que a norma admite |
| 6 | Timer de atualização com `time.sleep(1)` seguido de `st.rerun()` | Página inteira recarregando em laço, interface travada |
| 7 | Histórico de telemetria recriado a cada execução | Gráficos mudavam a cada reinício, sem rastreabilidade |
| 8 | Simulação de anomalia implementada e nunca acionada por tela | Não havia como demonstrar a transição de estado na banca |
| 9 | Placa do motor vinda de URL externa, rotulada como visão computacional | Dependência de internet e afirmação que o projeto não sustentava |
| 10 | Componentes criados mas usados só no painel | Três estilos de card para o mesmo conceito de status |

*Fonte: elaborado pelos autores (2026).*

### 2.3 Correções implementadas

As imagens identificadas como "Sprint 3" foram capturadas executando o código
original daquela entrega, sem nenhuma alteração, na mesma máquina e na mesma data
das imagens da entrega atual, para permitir a comparação lado a lado.

#### 2.3.1 Fonte única de telemetria

Era o defeito mais grave, porque comprometia a confiança em tudo o que a
interface exibia. As duas imagens a seguir foram capturadas na mesma execução da
Sprint 3, com poucos segundos de diferença, para o mesmo ativo EQ-001. A primeira
mostra o painel de alertas indicando temperatura de 66,4 °C e estado ALERTA.

![Painel de alertas da Sprint 3, com temperatura de 66,4 °C](img/antes_01_painel.png)

*Fonte: captura de tela da execução da entrega da Sprint 3, feita pelos autores (2026).*

A segunda mostra o dashboard do mesmo ativo, na mesma execução, indicando 62,6 °C.
A imagem expõe ainda um segundo desacordo: a corrente de 23,6 A marcada como
ALERTA pelo limite fixo de 20 A, bem abaixo dos 28,5 A nominais de placa.

![Dashboard da Sprint 3, com 62,6 °C para o mesmo ativo](img/antes_03_dashboard.png)

*Fonte: captura de tela da execução da entrega da Sprint 3, feita pelos autores (2026).*

Duas telas do mesmo sistema, o mesmo motor, dois valores diferentes. A causa
estava no código: `alert_service` mantinha o próprio gerador de leitura, separado
do que alimentava os gráficos.

Cada chamada sorteava valores novos, sem relação com a série que o dashboard
desenhava. A Sprint 4 criou `services/telemetry_service.py` como repositório
único, persistido em `data/telemetria.json`, e todas as telas passaram a ler dele.

**Quadro: Origem da leitura em `alert_service.py`, antes e depois**

```python
# ANTES · services/alert_service.py (Sprint 3)
def _leitura_base_normal() -> dict:
    return {
        "temperatura": round(_rng.uniform(35.0, 50.0), 1),
        "vibracao": round(_rng.uniform(1.5, 4.5), 2),
        "corrente": round(_rng.uniform(14.0, 18.0), 1),
    }

# DEPOIS · services/alert_service.py (Sprint 4)
def avaliar_equipamento(eq: dict) -> dict:
    limites = limites_para(eq)
    leitura = tel.leitura_atual(eq)          # mesma fonte do dashboard
    status, sensor = status_geral(leitura, limites)
    ...
```

*Fonte: elaborado pelos autores (2026).*

A leitura nova deixou de ser um sorteio independente e passou a ser um passeio
aleatório com reversão à média a partir da leitura anterior, o que produz série
contínua em vez dos saltos que o painel exibia entre uma atualização e outra.

A verificação está nas Figuras da seção 3.1: a navegação por planta e o dashboard,
capturados na mesma execução, mostram para o EQ-001 exatamente os mesmos valores,
44,0 °C, 6,86 mm/s e 17,3 A, com o mesmo horário de leitura. O teste
`test_painel_e_dashboard_leem_a_mesma_leitura` trava essa correção, de modo que
uma regressão futura falha na suíte.

#### 2.3.2 Limites de corrente derivados da placa do motor

Até a Sprint 3 os limites eram constantes globais, iguais para qualquer motor.
Com 28,5 A de corrente nominal, o ativo cadastrado seria classificado como
crítico operando dentro da especificação de placa (WEG, [2023]). A regra passou
a derivar da ficha técnica de cada ativo.

**Quadro: Resolução dos limites de corrente, antes e depois**

```python
# ANTES · services/data_generator.py (Sprints 2 e 3)
LIMITES = {
    "temperatura": {"alerta": 55.0, "critico": 70.0},
    "vibracao":    {"alerta": 6.0,  "critico": 8.0},
    "corrente":    {"alerta": 20.0, "critico": 25.0},
}

# DEPOIS · services/telemetry_service.py (Sprint 4)
FATOR_CORRENTE = {"alerta": 0.90, "critico": 1.05}

def limites_para(eq: dict) -> dict:
    nominal = float(eq.get("corrente_a") or 0) or 20.0
    limites["corrente"] = {
        "alerta": round(nominal * FATOR_CORRENTE["alerta"], 1),
        "critico": round(nominal * FATOR_CORRENTE["critico"], 1),
    }
    for sensor, valores in (eq.get("limites") or {}).items():
        limites[sensor].update(valores)   # limite próprio do ativo prevalece
    return limites
```

*Fonte: elaborado pelos autores (2026).*

#### 2.3.3 Limites de vibração pela classe da máquina na ISO 10816-1

A Sprint 3 usava um limite de alerta de 4,5 mm/s, documentado no código como
sendo a fronteira entre as zonas B e C da classe II da ISO 10816-1. A revisão
desta sprint mostrou que o valor está trocado: para a classe II, de máquinas de
15 a 75 kW, as fronteiras em velocidade eficaz são 1,12 mm/s entre A e B,
2,8 mm/s entre B e C e 7,1 mm/s entre C e D; 4,5 mm/s é a fronteira B/C da
classe III, de máquinas acima de 75 kW (ISO, 1995).

A correção não foi apenas trocar o número. Como a norma separa as máquinas pela
potência, e a frota cadastrada tem motores de 7,5 kW a 22 kW, o limite passou a
ser resolvido a partir da potência de placa de cada ativo, na mesma lógica já
aplicada à corrente:

**Quadro: Fronteiras de zona da ISO 10816-1 aplicadas por classe de máquina**

```python
# DEPOIS · services/telemetry_service.py (Sprint 4)
ISO_10816_1 = {
    "I":   {"ate_kw": 15.0,         "alerta": 1.8, "critico": 4.5},
    "II":  {"ate_kw": 75.0,         "alerta": 2.8, "critico": 7.1},
    "III": {"ate_kw": float("inf"), "alerta": 4.5, "critico": 11.2},
}
```

*Fonte: elaborado pelos autores (2026), a partir da ISO 10816-1 (ISO, 1995).*

O alerta fica na fronteira B/C, acima da qual a norma classifica a máquina como
de operação restrita, e o crítico na fronteira C/D, a partir da qual há risco de
dano. O efeito prático é que uma vibração de 3,0 mm/s passa a ser operação
contínua para o motor de 22 kW e operação restrita para o de 7,5 kW, distinção
que a constante global anterior não fazia: ela chamava as duas de normal. O
dashboard exibe a classe aplicada junto do limite, para que o operador saiba de
onde veio o número que disparou o alerta. O teste
`test_limite_de_vibracao_segue_a_classe_da_maquina_na_iso_10816_1` cobre as três
classes.

#### 2.3.4 Localização real e status pelo pior sensor

A navegação por planta da Sprint 3 trazia este comentário no próprio código:

Planta e área viraram campos do cadastro, `services/plant_service.py` passou a
responder pela filtragem, e o status do card passou a considerar o pior entre os
três sensores.

**Quadro: Montagem dos cards da navegação por planta, antes e depois**

```python
# ANTES · pages/04_plantas.py (Sprint 3)
# Exibe cards para cada equipamento (usa todos pois localização é simulada)
for idx, eq in enumerate(equipamentos):
    leitura = get_leitura_atual(eq["tag"])
    status  = get_status(leitura["temperatura"], "temperatura")   # só temperatura

# DEPOIS · views/04_plantas.py (Sprint 4)
filtrados = plant_service.filtrar(equipamentos, planta=planta, area=area)
alertas = obter_alertas(filtrados)         # status geral dos três sensores
for idx, alerta in enumerate(alertas):
    render_equipment_card(alerta, key_prefix=f"planta_{planta}_{area}")
```

*Fonte: elaborado pelos autores (2026).*

Na Sprint 3, o único ativo cadastrado aparecia em qualquer combinação de planta e
área, e o estado exibido vinha somente da temperatura. A imagem a seguir mostra
ainda o problema de contraste descrito adiante: o texto claro do card de apoio à
decisão sobre o fundo claro do tema padrão do Streamlit.

![Navegação por planta na Sprint 3, sem filtragem real](img/antes_02_plantas.png)

*Fonte: captura de tela da execução da entrega da Sprint 3, feita pelos autores (2026).*

#### 2.3.5 Atualização automática sem travar a interface

Na Sprint 3, o script inteiro era reexecutado a cada segundo, e qualquer clique
disputava com o próximo ciclo. A Sprint 4 isolou o painel em um fragmento, que
se atualiza sozinho sem recarregar o restante da página.

**Quadro: Mecanismo de atualização automática do painel, antes e depois**

```python
# ANTES · pages/00_painel_alertas.py (Sprint 3)
if auto:
    time.sleep(1)
    st.rerun()

# DEPOIS · views/00_painel_alertas.py (Sprint 4)
@st.fragment(run_every=INTERVALO_AUTO_S if auto else None)
def painel():
    ...
```

*Fonte: elaborado pelos autores (2026).*

A mudança obrigou a repensar a navegação dentro dos cards, já que a troca de
página direta não é suportada dentro de um fragmento (STREAMLIT, 2026). A solução
foi separar o pedido da execução: o componente marca o destino no estado da
sessão e solicita um novo ciclo no escopo do aplicativo; a página executa a troca
no início do seu fluxo, em `tratar_navegacao_pendente()`. Com isso, o mesmo
componente de card funciona dentro e fora do fragmento.

#### 2.3.6 Conversão de sinais compatível com o hardware

A revisão da conversão entregue na Sprint 1 revelou três premissas incompatíveis
com o hardware previsto, um ESP32 lendo um ACS712 alimentado em 5 V:

a) sensibilidade fixa de 0,185 V/A, que é a do ACS712-05B, sensor que satura em
5 A, contra os 28,5 A nominais do motor (ALLEGRO MICROSYSTEMS, 2017);

b) referência de 5 V no conversor analógico-digital, quando o ESP32 lê de 0 a
3,3 V (ESPRESSIF SYSTEMS, [2023]);

c) offset de corrente zero fixo em 2,5 V, valor acima do fim de escala do
conversor do ESP32 e que, portanto, nunca poderia ser lido diretamente.

O terceiro item não é só um erro de código, é uma restrição de montagem: entre o
sensor e o microcontrolador é preciso um divisor resistivo. A conversão passou a
receber o ganho desse divisor, e a tela avisa quando a combinação escolhida de
sensor e divisor não alcança a corrente do ativo, sugerindo o ganho necessário.

![Aviso de incompatibilidade entre o sensor instalado e o ativo](img/09_dados_brutos_sensor.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

A mesma tela tinha um segundo problema, de natureza conceitual: convertia a mesma
contagem do conversor em corrente, temperatura e rotação ao mesmo tempo, exibindo
combinações fisicamente impossíveis, já que cada canal está ligado a um sensor.
Agora a tela pergunta qual canal produziu a contagem e converte apenas para ele.

#### 2.3.7 Placa do motor desenhada a partir do cadastro

A Sprint 3 exibia uma fotografia hospedada em um site de catálogo de terceiros,
com a legenda "extraída via visão computacional". A placa passou a ser desenhada
em SVG com os dados reais do ativo, em `components/nameplate.py`, a aplicação
deixou de depender de internet para abrir, e a tabela ao lado ganhou uma coluna
de confiança por campo, vazia enquanto a origem é o cadastro manual. O contrato
já está no formato que o módulo de visão computacional deverá devolver, de modo
que ligar o reconhecimento óptico real é trocar a origem do dado, não redesenhar
a tela.

#### 2.3.8 Demais correções

**Quadro: Demais correções e melhorias da Sprint 4**

| Área | Mudança |
|---|---|
| Componentização | Dashboard, plantas e consulta passaram a usar os cards compartilhados; gráfico extraído para `components/charts.py` |
| Cadastro | Edição de ficha, ligando o `atualizar_equipamento()` que existia desde a Sprint 1 e nunca foi chamado; validação de TAG duplicada; campos de planta, área e limites por ativo |
| Painel | Filtros por planta, área e criticidade; botão de simulação de anomalia; histórico de eventos persistido em disco |
| Dashboard | Selo de conexão calculado pela idade da leitura; exportação da janela em CSV; tabela de limites aplicados com a origem de cada faixa |
| Dados brutos | Registro de leitura de campo no mesmo histórico das demais telas |
| Consulta | Estado operacional na tabela, busca por TAG, modelo ou fabricante, atalhos para editar e para o dashboard |
| Tema | `.streamlit/config.toml` fixa o tema escuro, que os cards assumiam desde a Sprint 2 sem nunca ter sido declarado |
| Estrutura | Telas movidas de `pages/` para `views/`, eliminando a navegação automática que o Streamlit criava em paralelo à declarada em `st.navigation()` |
| Massa de dados | Frota de teste passou de um para quatro ativos, distribuídos em duas plantas e quatro áreas |
| Qualidade | 44 testes automatizados, incluindo testes de interface |

*Fonte: elaborado pelos autores (2026).*

### 2.4 Rastreabilidade por arquivo

A comparação com a Sprint 3 pode ser feita arquivo a arquivo. Cada módulo
alterado tem, na própria docstring, uma seção "Mudanças da Sprint 4" que explica
o que era antes e por que mudou, de modo que o código documenta o próprio
histórico.

**Quadro: Situação de cada arquivo em relação à Sprint 3**

| Área | Arquivos | Situação |
|---|---|---|
| Telemetria | `services/telemetry_service.py` | Novo. Fonte única de leituras, limites e status |
| Telemetria | `services/data_generator.py` | Removido, substituído pelo serviço acima |
| Localização | `services/plant_service.py` | Novo. Planta e área reais |
| Alertas | `services/alert_service.py` | Reescrito para consumir a fonte única; eventos persistidos |
| Cadastro | `services/equipment_service.py` | Alterado: localização, limites por ativo, TAG única, edição |
| Conversão | `services/data_converter.py` | Alterado: sensor, referência do ESP32 e divisor parametrizados |
| Telas | `pages/` para `views/`, seis telas | Reescritas e movidas |
| Componentes | `components/alert_components.py` | Alterado: cards compartilhados por todas as telas |
| Componentes | `components/charts.py`, `components/nameplate.py` | Novos |
| API | `api/`, com main, security, observabilidade, schemas e routers | Novo. Protótipo REST |
| Integração | `services/gateway.py`, `api_client.py`, `settings.py` | Novos. Alternância entre origem local e API |
| Feedback | `services/feedback_service.py` | Novo |
| Qualidade | `tests/`, com 44 testes | Novo |
| Configuração | `.streamlit/config.toml`, `requirements.txt`, `.env.example` | Novos |

*Fonte: elaborado pelos autores (2026).*

Diferença acumulada entre o commit de baseline da Sprint 3 e a entrega final,
desconsiderando imagens e arquivos de dados de execução: 48 arquivos alterados,
4.596 linhas adicionadas e 750 removidas.

## 3 DIFERENCIAIS E RESULTADOS DA SOLUÇÃO

### 3.1 A jornada do operador

O Challenge pede que a solução leve o operador de monitorar a receber o alerta e
a agir. No DUO essa jornada é contínua e demonstrável em quatro passos, todos
capturados na mesma execução da aplicação.

No primeiro passo, monitorar, a aplicação abre no painel de alertas, antes de
qualquer seleção de equipamento. O operador vê a contagem da frota por estado e
os ativos ordenados do mais crítico ao saudável.

![Painel de alertas como tela inicial, com a frota em estado saudável](img/01_painel_alertas.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

No segundo passo, receber o alerta, o painel exibe uma notificação persistente
nomeando a transição quando um ativo muda de estado, e o evento entra no
histórico. A imagem a seguir mostra o EQ-001 passando de normal a crítico após o
acionamento do botão de simulação, recurso incluído justamente para que a
transição possa ser demonstrada ao vivo.

![Transição de estado do EQ-001 no painel de alertas](img/07_painel_anomalia.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

No terceiro passo, entender, o card traz o resumo textual do evento, que nomeia o
parâmetro responsável, compara com o limite daquele ativo e informa a tendência
calculada sobre o histórico real. No exemplo, vibração de 7,77 mm/s contra o
limite crítico de 7,1 mm/s, com alta de 36,2% nas duas horas anteriores. O
histórico de eventos guarda cada transição com o resumo que a acompanhou.

![Histórico de eventos com as transições de estado registradas](img/08_historico_eventos.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

No quarto passo, agir, o card de apoio à decisão indica a ação, o tipo de inspeção
pertinente ao sensor que disparou e o prazo sugerido, e o atalho leva ao dashboard
do ativo. As duas imagens a seguir, capturadas em sequência, mostram a navegação
por planta e o dashboard do EQ-001 depois que a vibração voltou à faixa de alerta.
Elas também são a evidência da fonte única: os mesmos 44,0 °C, 6,86 mm/s e 17,3 A,
com o mesmo horário de leitura, em telas diferentes.

![Navegação por planta com o card de estado do ativo filtrado por área](img/05_plantas.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

O card da navegação por planta mostra também o efeito da correção do status geral:
o ativo aparece em alerta por causa da vibração, enquanto a temperatura permanece
na faixa normal. Na Sprint 3, que olhava apenas a temperatura, o mesmo ativo seria
exibido como saudável.

![Dashboard de telemetria do ativo, com séries temporais e faixas aplicadas](img/06_dashboard.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

### 3.2 Diferenciais técnicos

**Arquitetura desacoplada, comprovada na prática.** Desde a Sprint 1 o projeto
separa telas de regra de negócio. A prova de que o desacoplamento é real veio
nesta sprint: a API REST descrita na seção 5 consome exatamente os mesmos módulos
de `services/`, e nenhuma linha deles precisou mudar para isso. A mesma interface
roda consumindo o repositório local ou a API, decidido por variável de ambiente,
sem alteração em nenhuma tela.

**Fonte única de verdade.** Painel, dashboard, navegação por planta, consulta e
tela de dados brutos leem o mesmo repositório de telemetria, o que garante que
duas telas nunca discordem sobre o estado de um ativo.

**Limites que respeitam o ativo e a norma.** A faixa de corrente deriva da
corrente nominal de placa, a de vibração sai da classe da máquina na ISO 10816-1,
e qualquer uma pode ser sobrescrita por ativo no cadastro. A interface mostra a
origem de cada faixa.

**Cores semânticas aplicadas de forma consistente.** Verde, amarelo e vermelho são
definidos em um ponto só, em `telemetry_service.CORES_STATUS`, e consumidos pelos
componentes, pelos gráficos e pelos cards. A cor nunca é a única portadora da
informação: todo estado aparece também por texto e por ícone, o que mantém a
leitura possível para quem tem baixa visão de cores.

**Rastreabilidade.** Histórico de eventos persistido com a transição explícita, de
qual estado para qual, em que sensor e com qual resumo; exportação da janela de
telemetria em CSV; e registro de leituras de campo com a mesma estrutura das
automáticas.

**Projeto para latência e participação humana.** A atualização automática roda em
fragmento, sem bloquear a tela; o operador pode registrar leitura manual quando a
telemetria automática está fora do ar; e o canal de avaliação do resumo alimenta
o conjunto que servirá para medir o modelo de linguagem quando ele substituir as
regras atuais.

**Preparação honesta para a inteligência artificial.** O resumo textual é gerado
por regras, e a interface declara isso em cada card. O contrato de
`gerar_resumo_nlp()` já é o definitivo: recebe equipamento, status, sensor,
leitura e limites, e devolve texto em português. Trocar a implementação por uma
chamada ao pipeline de processamento de linguagem natural não exige mudança em
nenhuma tela nem em nenhum componente.

### 3.3 Evidências de funcionamento

Além das imagens, a entrega traz 44 testes automatizados que o avaliador pode
executar com um comando:

```
$ python3 -m pytest -q
............................................                             [100%]
44 passed
```

A suíte cobre três níveis:

a) **API**, em `tests/test_api.py`: autenticação por chave, propagação do
identificador de rastreio, formato dos erros, contratos dos endpoints e regra de
limites;

b) **Regras operacionais**, em `tests/test_regras_operacionais.py`: limites por
ativo, classe da máquina na norma de vibração, status geral pelos três sensores,
persistência, anomalia forçada e compatibilidade do sensor de corrente;

c) **Interface**, em `tests/test_interface.py`: abertura das seis telas com
`streamlit.testing.v1.AppTest`, jornada completa de simulação de anomalia, filtro
real por área e recusa de TAG duplicada.

Vários testes existem especificamente para travar os defeitos corrigidos nesta
sprint, de forma que uma regressão futura falhe na suíte.

**Quadro: Teste que trava a correção do status geral**

```python
def test_status_geral_considera_o_pior_sensor():
    limites = tel.limites_para(MOTOR)
    leitura = {"temperatura": 40.0, "vibracao": 8.0, "corrente": 15.0}
    status, sensor = tel.status_geral(leitura, limites)
    # Na Sprint 3 a tela de plantas olhava só a temperatura e mostraria NORMAL.
    assert (status, sensor) == ("CRÍTICO", "vibracao")
```

*Fonte: elaborado pelos autores (2026).*

### 3.4 Aderência ao Challenge Forzy

**Quadro: Resposta da solução a cada necessidade do Challenge**

| Necessidade | Resposta da solução |
|---|---|
| Conhecer o ativo | Cadastro técnico completo, com localização e limites próprios, editável |
| Ler o sinal do sensor | Conversão parametrizada pelo hardware real, com verificação de compatibilidade entre sensor e ativo |
| Ver o estado | Dashboard com telemetria atual, séries temporais e faixas do ativo desenhadas sobre o gráfico |
| Ser avisado | Painel de alertas como tela inicial, com atualização manual e automática e notificação de transição |
| Entender o que houve | Resumo textual com parâmetro responsável, comparação com o limite e tendência |
| Decidir o que fazer | Card de apoio à decisão com ação, tipo de inspeção e prazo |
| Confiar no que vê | Fonte única, histórico persistido, origem dos limites exposta e exportação em CSV |

*Fonte: elaborado pelos autores (2026).*

## 4 PENDÊNCIAS, JUSTIFICATIVAS E MELHORIAS FUTURAS

Esta seção lista o que não foi feito, com o motivo real de cada caso.

### 4.1 Pendências

**Telemetria ainda simulada.** Não há ESP32 publicando leitura real. O motivo é
dependência externa: o hardware e o acesso ao ativo físico não fazem parte do
escopo da disciplina de Front End, e a integração depende da entrega de coleta. O
impacto foi contido por decisão de arquitetura: a simulação está isolada em
`telemetry_service.avancar_leitura()`, uma função só, e as telas consomem a série
persistida sem saber quem a escreveu. Ligar o dado real é substituir o produtor
dessa série.

**Resumos vindos de regras, não de modelo de linguagem.** O pipeline de
processamento de linguagem natural pertence a outra disciplina do Challenge e, no
planejamento do grupo, ficou fora deste ciclo. A interface está pronta: contrato
fixado, etiqueta de origem visível ao operador e canal de avaliação já coletando
respostas.

**Detecção de anomalia por limiar, não por modelo.** O status sai da comparação
com faixas fixas, que não captura padrões como aquecimento lento correlacionado
com aumento de vibração. A tendência de duas horas exibida no resumo é um passo
nessa direção, mas não substitui um modelo, que depende da entrega de aprendizado
de máquina.

**Visão computacional da placa não implementada.** A placa é desenhada a partir do
cadastro. A decisão foi de escopo: reconhecimento óptico confiável de plaqueta
metálica, com variação de iluminação e ângulo, é um projeto por si só. O que
cabia ao Front End foi feito: contrato de campos com grau de confiança e tela
preparada para exibi-lo.

**Ausência de autenticação e de perfis na interface.** Qualquer pessoa com acesso
à aplicação cadastra, edita e simula anomalia. A API já nasceu com chave de
acesso, mas a interface não distingue operador de supervisor. Ficou de fora por
prazo, e porque o protótipo roda em rede interna controlada.

**Persistência em arquivo JSON.** Atende à demonstração e a uma frota pequena, mas
não suporta escrita concorrente nem volume de produção. A troca por um banco
relacional ou de séries temporais estava condicionada à existência da camada de
API, que só agora foi prototipada.

**Responsividade para celular não tratada.** O layout foi desenhado para a tela de
desktop do centro de controle. Em telefone, os cards de três colunas ficam
comprimidos. O caso de uso em campo existe e justifica o trabalho, mas não foi
priorizado.

**Acessibilidade verificada apenas em parte.** O estado nunca depende só de cor,
mas não houve teste com leitor de tela, e os cards construídos com marcação
própria não têm atributos ARIA.

### 4.2 Melhorias futuras priorizadas

A ordem considera o valor para a operação e o custo de implementação.

**Quadro: Melhorias futuras em ordem de prioridade**

| Prioridade | Melhoria | Por que agora | Esforço |
|---|---|---|---|
| 1 | Concluir a migração para a API e trocar JSON por banco relacional | A API já existe e a fachada já alterna a origem; falta mover a escrita e o banco | Médio |
| 2 | Ligar o pipeline de linguagem natural no lugar do stub | Contrato fixado e avaliações já sendo coletadas | Baixo no Front End |
| 3 | Ingestão real do ESP32 por MQTT ou HTTP, escrevendo na série persistida | Produtor isolado em uma função; nada nas telas muda | Médio |
| 4 | Autenticação e perfis, com operador que lê e supervisor que edita | Pré-requisito para sair do ambiente controlado | Médio |
| 5 | Modelo de detecção de anomalia no lugar do limiar | Depende da disciplina de aprendizado de máquina | Alto |
| 6 | Notificação fora da tela para estado crítico | Hoje o alerta só existe com a aplicação aberta | Baixo |
| 7 | Layout responsivo para uso em campo | Habilita a consulta durante a inspeção | Médio |
| 8 | Revisão de acessibilidade com leitor de tela e atributos ARIA | Dívida conhecida da componentização em marcação própria | Baixo |

*Fonte: elaborado pelos autores (2026).*

## 5 SEPARAÇÃO ENTRE FRONT END E BACK END POR API REST

A proposta opcional do enunciado foi implementada como protótipo funcional, e não
apenas como desenho. O código está em `api/`, executa, tem documentação
interativa e está coberto por testes.

### 5.1 Arquitetura

![Arquitetura antes e depois da introdução da camada de API](img/11_arquitetura.svg)

*Fonte: elaborado pelos autores (2026).*

O ponto central é que `services/` é consumido tanto pelas telas quanto pela API.
A separação não exigiu reescrever regra de negócio porque a regra nunca esteve
dentro da tela.

### 5.2 Endpoints implementados

**Quadro: Endpoints do protótipo de API**

| Método | Rota | Função |
|---|---|---|
| GET | `/health` | Sonda de disponibilidade, sem autenticação |
| GET | `/v1/equipamentos` | Lista os ativos, com filtro por planta e área |
| GET | `/v1/equipamentos/{tag}` | Detalha um ativo |
| POST | `/v1/equipamentos` | Cadastra um ativo e semeia o histórico |
| PUT | `/v1/equipamentos/{tag}` | Atualiza a ficha técnica |
| GET | `/v1/plantas` | Catálogo de plantas e áreas |
| GET | `/v1/alertas` | Estado de todos os ativos, com resumo e recomendação |
| POST | `/v1/alertas/atualizar` | Avança a telemetria e devolve as transições de estado |
| GET | `/v1/eventos` | Histórico de mudanças de estado |
| GET | `/v1/telemetria/{tag}` | Série temporal do ativo, com os limites aplicados |
| GET | `/v1/telemetria/{tag}/atual` | Última leitura |
| POST | `/v1/telemetria/{tag}` | Registra leitura de campo |
| POST | `/v1/feedback` | Registra se o resumo exibido foi útil |
| GET | `/v1/feedback` | Avaliações e aproveitamento dos resumos |

*Fonte: elaborado pelos autores (2026).*

![Documentação interativa da API gerada pelo FastAPI](img/10_api_swagger.png)

*Fonte: captura de tela da aplicação, feita pelos autores (2026).*

### 5.3 Autenticação

A API usa chave estática no cabeçalho `X-API-Key`, lida de variável de ambiente,
com comparação por `secrets.compare_digest` para não vazar informação pelo tempo
de resposta. A escolha é deliberada: a API serve a rede industrial e precisa de
proteção simples de operar, sem depender de provedor de identidade. O `/health`
fica fora da proteção, para que a sonda do ambiente não precise de credencial.

```
$ curl -s http://localhost:8000/v1/alertas
{"erro":{"codigo":401,
         "mensagem":"Credencial ausente. Envie o header X-API-Key.",
         "trace_id":"7ec9a64d-46a4-4f34-ae15-628edb013d45"}}
```

### 5.4 Observabilidade e tratamento de erros

Cada requisição recebe um identificador de rastreio. Se o cliente enviar
`X-Trace-Id`, o valor é reaproveitado, o que permite correlacionar a ação na
interface com a chamada no servidor; caso contrário a API gera um. O
identificador volta no cabeçalho, aparece no corpo de qualquer erro e é
registrado no log junto com rota, status e duração.

```
$ curl -s -D - http://localhost:8000/health | head -7
HTTP/1.1 200 OK
x-trace-id: f95b6b79-54c3-4680-b07e-526216fbba91
x-response-time-ms: 0.9
```

Todo erro sai no mesmo formato, em português, sem rastro de pilha:

```
$ curl -s -H "X-API-Key: ..." http://localhost:8000/v1/equipamentos/EQ-XYZ
{"erro":{"codigo":404,
         "mensagem":"Nenhum ativo cadastrado com a TAG EQ-XYZ.",
         "trace_id":"e76012c4-7135-44f4-93be-55965a0c301b"}}
```

Erros de validação nomeiam o campo problemático, em vez de devolver a estrutura
crua do validador:

```
{"erro":{"codigo":422,
         "mensagem":"Dados inválidos no pedido. potencia_kw: Input should be greater than 0",
         "trace_id":"..."}}
```

### 5.5 Degradação graciosa

Se a API cair ou recusar a credencial, `services/gateway.py` registra o problema e
volta a servir os dados locais, mantendo a interface de pé e avisando o operador
com a mensagem e o identificador de rastreio. Comportamento verificado em
execução:

```
origem efetiva: api | equipamentos via API: ['EQ-001', 'EQ-002', 'EQ-003', 'EQ-004']
fallback -> local | erro: Não foi possível falar com a API em http://127.0.0.1:9999
ainda devolveu 4 equipamentos (degradação graciosa)
```

### 5.6 Avaliação da resposta gerada

Cada resumo exibido no dashboard pode ser avaliado como útil ou pouco útil, com
comentário opcional. O registro guarda a TAG, o status, o texto avaliado, o
provedor que o gerou e o identificador de rastreio da requisição. Quando o modelo
de linguagem substituir as regras, esse conjunto permitirá comparar as duas
versões com dado real de operação, em vez de impressão subjetiva.

### 5.7 Plano de migração

**Quadro: Etapas da separação entre front end e back end**

| Etapa | Ação | Situação |
|---|---|---|
| 1 | Isolar a regra de negócio em `services/`, sem dependência de Streamlit | Concluída desde a Sprint 1 |
| 2 | Expor a regra por HTTP, sem duplicar código | Concluída nesta sprint |
| 3 | Fachada no front end para alternar entre local e API | Concluída nesta sprint |
| 4 | Autenticação, rastreio e erros padronizados | Concluída nesta sprint |
| 5 | Mover a escrita para a API em produção | Endpoints prontos, falta tornar o modo API o padrão |
| 6 | Trocar JSON por banco relacional, mantendo a assinatura dos serviços | Próximo passo |
| 7 | Ingestão do ESP32 publicando na série persistida | Depende da disciplina de coleta |
| 8 | Autenticação de usuário na interface, com perfis | Planejada |

*Fonte: elaborado pelos autores (2026).*

## 6 CONSIDERAÇÕES FINAIS

A Sprint 4 fechou a distância entre o que a interface mostrava e o que o sistema
realmente sabia. A correção mais importante foi arquitetural e invisível na tela:
unificar a origem das leituras, de modo que painel e dashboard nunca mais possam
discordar sobre o mesmo motor. A partir dela vieram as demais, incluindo as que o
projeto carregava desde a Sprint 1 sem perceber, como limites de corrente que
colocariam o motor em alerta operando dentro da especificação de placa, um limite
de vibração atribuído à classe errada de máquina na ISO 10816-1 e uma conversão
de sinal incompatível com o hardware previsto.

O resultado é uma interface em que a jornada pedida pelo Challenge acontece de
ponta a ponta e pode ser demonstrada ao vivo, com a transição de estado provocada
por um botão, e em que cada número exibido tem origem declarada: o limite diz de
onde veio, o resumo diz quem o escreveu e a leitura diz quando chegou.

O protótipo de API confirmou a aposta feita na primeira sprint. O desacoplamento
entre telas e regra de negócio, que até aqui era uma afirmação de documentação,
foi submetido ao teste real de sustentar um segundo consumidor: a API nasceu sem
que uma linha de `services/` precisasse mudar, e a mesma interface passou a rodar
sobre as duas origens de dados.

O que resta está documentado com o motivo de não ter sido feito e depende, em boa
parte, de entregas das outras disciplinas do Challenge. Nenhuma das pendências
exige voltar atrás em decisão de arquitetura, o que é o melhor indicador de que a
estrutura escolhida no início do semestre se sustentou.

## REFERÊNCIAS

ALLEGRO MICROSYSTEMS. **ACS712**: fully integrated, hall effect-based linear
current sensor IC with 2.1 kVRMS isolation and a low-resistance current
conductor. Rev. 16. Worcester: Allegro MicroSystems, 2017. Disponível em:
https://www.allegromicro.com/en/products/sense/current-sensor-ics/integrated-current-sensors/acs712.
Acesso em: 30 nov. 2026.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 14724**: informação e
documentação: trabalhos acadêmicos: apresentação. 3. ed. Rio de Janeiro: ABNT,
2011.

ESPRESSIF SYSTEMS. **ESP32 series datasheet**. Xangai: Espressif Systems, [2023].
Disponível em:
https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf.
Acesso em: 30 nov. 2026.

GRIEVES, Michael; VICKERS, John. Digital twin: mitigating unpredictable,
undesirable emergent behavior in complex systems. *In*: KAHLEN, Franz-Josef;
FLUMERFELT, Shannon; ALVES, Anabela (ed.). **Transdisciplinary perspectives on
complex systems**: new findings and approaches. Cham: Springer, 2017. p. 85-113.

INTERNATIONAL ORGANIZATION FOR STANDARDIZATION. **ISO 10816-1**: mechanical
vibration: evaluation of machine vibration by measurements on non-rotating parts:
part 1: general guidelines. Genebra: ISO, 1995.

STREAMLIT. **Streamlit documentation**. [S. l.]: Snowflake, 2026. Disponível em:
https://docs.streamlit.io. Acesso em: 30 nov. 2026.

TAO, Fei; ZHANG, He; LIU, Ang; NEE, Andrew Y. C. Digital twin in industry:
state-of-the-art. **IEEE Transactions on Industrial Informatics**, v. 15, n. 4,
p. 2405-2415, 2019.

TIANGOLO. **FastAPI documentation**. [S. l.: s. n.], 2026. Disponível em:
https://fastapi.tiangolo.com. Acesso em: 30 nov. 2026.

WEG. **W22**: motor elétrico trifásico: catálogo técnico mercado Brasil. Jaraguá
do Sul: WEG, [2023]. Disponível em:
https://static.weg.net/medias/downloadcenter/h9e/h49/WEG-w22-motor-eletrico-trifasico-50023622-brochure-portuguese-.pdf.
Acesso em: 30 nov. 2026.

## APÊNDICE A – INSTRUÇÕES DE EXECUÇÃO

Requisito: Python 3.9 ou superior.

```bash
git clone https://github.com/gabrielpalmeiraa/sprint-4-front-end.git
cd sprint-4-front-end
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Interface, no modo padrão, com dados locais:

```bash
python3 -m streamlit run app.py
```

A aplicação abre em http://localhost:8501, já no painel de alertas. Na primeira
execução o histórico dos ativos é semeado automaticamente.

API REST:

```bash
export DUO_API_KEY=duo-dev-key
python3 -m uvicorn api.main:app --reload --port 8000
```

Documentação interativa em http://localhost:8000/docs.

Interface consumindo a API:

```bash
export DUO_DATA_SOURCE=api
export DUO_API_URL=http://localhost:8000
export DUO_API_KEY=duo-dev-key
python3 -m streamlit run app.py
```

A barra lateral indica qual origem está em uso.

Testes:

```bash
python3 -m pytest -q
```

## APÊNDICE B – ESTRUTURA DO PROJETO

```
sprint-4-front-end/
├── app.py                        Entrada da aplicação e navegação
├── views/                        Telas
│   ├── 00_painel_alertas.py      Painel de alertas (tela inicial)
│   ├── 01_consulta.py            Consulta e ficha técnica
│   ├── 02_cadastro.py            Cadastro e edição de ativos
│   ├── 03_dados_brutos.py        Conversão de sinais e leitura de campo
│   ├── 04_plantas.py             Navegação por planta e área
│   └── 05_dashboard.py           Dashboard de telemetria
├── components/                   Componentes de interface reutilizáveis
│   ├── alert_components.py       Cards de alerta, ativo, evento e métrica
│   ├── charts.py                 Séries temporais com faixas do ativo
│   └── nameplate.py              Placa do motor em SVG
├── services/                     Regra de negócio, sem Streamlit
│   ├── telemetry_service.py      Fonte única de leituras e limites
│   ├── alert_service.py          Alertas, resumos e recomendações
│   ├── equipment_service.py      Cadastro dos ativos
│   ├── plant_service.py          Plantas e áreas
│   ├── data_converter.py         Conversão do sinal do ADC
│   ├── feedback_service.py       Avaliação dos resumos
│   ├── gateway.py                Fachada local ou API
│   ├── api_client.py             Cliente HTTP da API
│   └── settings.py               Configuração por ambiente
├── api/                          Protótipo de back end
│   ├── main.py                   Aplicação FastAPI e tratamento de erros
│   ├── security.py               Autenticação por chave
│   ├── observabilidade.py        Identificador de rastreio e log
│   ├── schemas.py                Contratos de entrada e saída
│   ├── mapeadores.py             Modelo interno para contrato
│   └── routers/                  Equipamentos, alertas e telemetria
├── tests/                        44 testes de API, regras e interface
├── data/                         Cadastro e estado de execução
└── docs/                         Documentação e evidências visuais
```
