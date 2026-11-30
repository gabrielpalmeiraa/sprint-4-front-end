# DUO · Gêmeo Digital para Beneficiamento do Café
## Documentação Final do Projeto · Challenge Sprint 4 · Front End

| | |
|---|---|
| **Disciplina** | Front End & Mobile Development |
| **Challenge** | Forzy · Gêmeo Digital de motores industriais |
| **Instituição** | FIAP |
| **Integrantes** | Gabriel Palmeira (RM 563522) · Mayara Mota (RM 563887) |
| **Repositório** | https://github.com/gabrielpalmeiraa/duo-digital-twin |
| **Entrega** | Sprint 4 · documentação final (sem novos requisitos de produto) |

---

## 1. Introdução

O DUO é a interface de operação de um gêmeo digital aplicado ao motor elétrico
trifásico WEG W22 da linha de beneficiamento de café da Forzy. O problema de
origem é conhecido na indústria: a equipe de manutenção descobre o desvio de um
ativo tarde demais, quando a parada já aconteceu, porque o dado de operação ou
não é coletado, ou está espalhado em planilhas e leituras pontuais feitas em
campo.

Ao longo das sprints a disciplina de Front End construiu a camada pela qual esse
dado chega ao operador:

| Sprint | Entrega | Resultado |
|---|---|---|
| 1 | Cadastro técnico e visualização de dados brutos | O sistema passou a conhecer o ativo |
| 2 | Navegação por planta, dashboard e séries temporais | O operador passou a ver o estado do ativo |
| 3 | Painel de alertas, resumos textuais e apoio à decisão | O sistema passou a avisar o operador |
| 4 | Consolidação, correções e proposta de arquitetura | Documentada nesta entrega |

Esta Sprint 4 não trouxe requisito novo de produto. O trabalho foi de
consolidação: fechar as lacunas que as três entregas anteriores deixaram em
aberto, tornar demonstrável a jornada que o Challenge pede e propor o caminho
para a arquitetura de produção. Todo avanço descrito aqui é rastreável por
arquivo, comparando com a entrega da Sprint 3, e cada afirmação desta documentação tem como evidência um
trecho de código, um print da aplicação ou um teste automatizado que a verifica.

---

## 2. Evolução desde a Sprint 3

### 2.1 Ponto de partida: o que a Sprint 3 entregou

A entrega da Sprint 3 (repositório https://github.com/gabrielpalmeiraa/duo-digital-twin,
com o vídeo de demonstração em https://youtu.be/Pg_XGtbdGbc) continha:

* seis telas em Streamlit, navegadas por `st.navigation()`: painel de alertas,
  consulta, cadastro, dados brutos, navegação por planta e dashboard;
* `services/alert_service.py` com status operacional, stub de resumo textual e
  recomendação de manutenção, consumido pelo front-end por uma única função
  (`obter_alertas()`);
* `components/alert_components.py` com os cards do painel;
* `services/data_generator.py` gerando telemetria simulada em memória;
* persistência do cadastro em `data/equipamentos.json`, com um único ativo.

A arquitetura estava correta na intenção: a regra de negócio vivia em
`services/`, separada das telas. O que faltava era consistência entre o que cada
tela mostrava e aderência ao hardware e à operação reais.

### 2.2 Diagnóstico: as nove lacunas encontradas

Antes de escrever qualquer linha, a entrega da Sprint 3 foi revisada tela a tela
e módulo a módulo. O levantamento abaixo é o que guiou o trabalho desta sprint.

| # | Lacuna identificada na Sprint 3 | Impacto para o operador |
|---|---|---|
| 1 | Painel e dashboard geravam leituras independentes para o mesmo ativo | O mesmo motor aparecia CRÍTICO em uma tela e NORMAL na outra |
| 2 | Navegação por planta não filtrava (o cadastro não tinha localização) | Todos os ativos apareciam em qualquer área selecionada |
| 3 | Status do card de planta usava apenas a temperatura | Vibração crítica aparecia como ativo saudável |
| 4 | Limites de corrente fixos em 20 A e 25 A | O WEG W22 de 28,5 A nominais entraria em alerta operando em carga de placa |
| 5 | Timer de atualização com `time.sleep(1)` + `st.rerun()` | Página inteira recarregando em laço, interface travada |
| 6 | Histórico de telemetria recriado a cada execução | Gráficos mudavam a cada restart, sem rastreabilidade |
| 7 | `forcar_anomalia_em` implementado e nunca acionado por tela | Não havia como demonstrar a transição de estado na banca |
| 8 | Placa do motor vinda de URL externa, rotulada como visão computacional | Dependência de internet e afirmação que o projeto não sustentava |
| 9 | Componentes criados mas usados só no painel | Três estilos de card para o mesmo conceito de status |

### 2.3 O que foi feito: antes e depois

> Os prints identificados como "antes" foram capturados executando o código
> original da entrega da Sprint 3, sem nenhuma alteração, na mesma máquina e na
> mesma data dos prints do "depois", para permitir a comparação lado a lado.

#### Correção 1 · Fonte única de telemetria

Era o defeito mais grave, porque comprometia a confiança em tudo o que a
interface mostrava. As duas imagens abaixo foram capturadas na mesma execução da
Sprint 3, com poucos segundos de diferença, para o mesmo ativo EQ-001:

**Antes · Painel de Alertas da Sprint 3:** temperatura de 66,4 °C, estado ALERTA.

![Painel da Sprint 3](img/antes_01_painel.png)

**Antes · Dashboard da Sprint 3, mesmo ativo:** temperatura de 62,6 °C, e ainda
um segundo desacordo, a corrente de 23,6 A marcada como ALERTA pelo limite fixo
de 20 A, abaixo dos 28,5 A nominais de placa.

![Dashboard da Sprint 3](img/antes_03_dashboard.png)

Duas telas do mesmo sistema, o mesmo motor, dois valores diferentes. A causa
estava no código: `alert_service` tinha o seu próprio gerador de leitura,
separado do que alimentava os gráficos.

O trecho responsável:

```python
# ANTES · services/alert_service.py (Sprint 3)
def _leitura_base_normal() -> dict:
    return {
        "temperatura": round(_rng.uniform(35.0, 50.0), 1),
        "vibracao": round(_rng.uniform(1.5, 4.5), 2),
        "corrente": round(_rng.uniform(14.0, 18.0), 1),
    }
```

Cada chamada sorteava valores novos, sem relação com a série que o dashboard
desenhava. A Sprint 4 criou `services/telemetry_service.py` como repositório
único, persistido em `data/telemetria.json`, e todas as telas passaram a ler
dele:

```python
# DEPOIS · services/alert_service.py (Sprint 4)
def avaliar_equipamento(eq: dict) -> dict:
    limites = limites_para(eq)
    leitura = tel.leitura_atual(eq)          # mesma fonte do dashboard
    status, sensor = status_geral(leitura, limites)
    ...
```

A leitura nova deixou de ser um sorteio independente e passou a ser um passeio
aleatório com reversão à média a partir da leitura anterior, o que produz série
contínua em vez dos saltos que o painel exibia entre uma atualização e outra.

**Depois:** painel e dashboard leem o mesmo registro persistido, e os prints da
seção 3.1 mostram os valores coincidindo para o mesmo ativo. O teste
`test_painel_e_dashboard_leem_a_mesma_leitura` trava essa correção, de modo que
uma regressão futura falha na suíte.

#### Correção 2 · Limites operacionais derivados da placa do motor

```python
# ANTES · services/data_generator.py (Sprint 2 e 3)
LIMITES = {
    "temperatura": {"alerta": 55.0, "critico": 70.0},
    "vibracao":    {"alerta": 6.0,  "critico": 8.0},
    "corrente":    {"alerta": 20.0, "critico": 25.0},
}
```

Constantes globais, iguais para qualquer motor. Com 28,5 A de corrente nominal,
o ativo cadastrado seria classificado como CRÍTICO operando dentro da
especificação de placa. Agora:

```python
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

Os limites de vibração passaram a seguir a ISO 10816-1 para máquinas classe II,
de 15 a 75 kW: 4,5 mm/s na fronteira B/C e 7,1 mm/s na C/D, em velocidade RMS.
Cada ativo pode ainda sobrescrever qualquer faixa pelo cadastro, recurso usado
no EQ-003, que fica em ambiente fechado e por isso tem limite térmico menor.

#### Correção 3 · Localização real e status geral

A navegação por planta da Sprint 3 trazia este comentário no próprio código:

```python
# ANTES · pages/04_plantas.py (Sprint 3)
# Exibe cards para cada equipamento (usa todos pois localização é simulada)
for idx, eq in enumerate(equipamentos):
    leitura = get_leitura_atual(eq["tag"])
    status  = get_status(leitura["temperatura"], "temperatura")   # só temperatura
```

Planta e área viraram campos do cadastro, `services/plant_service.py` passou a
responder pela filtragem, e o status do card passou a considerar o pior entre os
três sensores:

```python
# DEPOIS · views/04_plantas.py (Sprint 4)
filtrados = plant_service.filtrar(equipamentos, planta=planta, area=area)
alertas = obter_alertas(filtrados)         # status geral dos três sensores
for idx, alerta in enumerate(alertas):
    render_equipment_card(alerta, key_prefix=f"planta_{planta}_{area}")
```

**Antes · navegação por planta da Sprint 3:** o único ativo cadastrado aparecia
em qualquer combinação de planta e área, e o estado ALERTA vinha somente da
temperatura. O print também expõe o problema de contraste descrito adiante: o
texto do card de apoio à decisão, claro, caindo sobre o fundo claro do tema
padrão do Streamlit, fica ilegível na imagem do painel acima.

![Navegação por planta na Sprint 3](img/antes_02_plantas.png)

**Depois · navegação por planta da Sprint 4:** quatro ativos distribuídos em duas
plantas e quatro áreas, contagem de ativos por área no seletor, filtragem real e
status geral pelos três sensores.

![Navegação por planta na Sprint 4](img/05_plantas.png)

#### Correção 4 · Atualização automática sem travar a interface

```python
# ANTES · pages/00_painel_alertas.py (Sprint 3)
if auto:
    time.sleep(1)
    st.rerun()
```

O script inteiro era reexecutado a cada segundo, e qualquer clique disputava com
o próximo rerun. A Sprint 4 isolou o painel em um fragmento, que se atualiza
sozinho sem recarregar o restante da página:

```python
# DEPOIS · views/00_painel_alertas.py (Sprint 4)
@st.fragment(run_every=INTERVALO_AUTO_S if auto else None)
def painel():
    ...
```

Essa mudança obrigou a repensar a navegação dentro dos cards, já que a troca de
página direta não é suportada dentro de um fragmento. A solução foi separar o
pedido da execução: o componente marca o destino no estado da sessão e pede um
rerun no escopo do aplicativo; a página executa a troca no início do seu fluxo
(`tratar_navegacao_pendente()`). Com isso, o mesmo componente de card funciona
dentro e fora do fragmento.

#### Correção 5 · Conversão de sinais compatível com o hardware

A revisão da conversão da Sprint 1 revelou três premissas incompatíveis com o
hardware previsto, um ESP32 lendo um ACS712 alimentado em 5 V:

1. sensibilidade fixa de 0,185 V/A, que é a do ACS712-05B, um sensor que satura
   em 5 A, contra os 28,5 A nominais do motor;
2. referência de 5 V no ADC, quando o ESP32 lê de 0 a 3,3 V;
3. offset de corrente zero fixo em 2,5 V, valor que está acima do fim de escala
   do ADC do ESP32 e que, portanto, nunca poderia ser lido diretamente.

O terceiro item não é só um erro de código: é uma restrição de montagem. A
conversão agora recebe o ganho do divisor resistivo, e a tela avisa quando a
combinação escolhida de sensor e divisor não alcança a corrente do ativo,
sugerindo o ganho necessário.

![Aviso de sensor incompatível com o ativo](img/09_dados_brutos_sensor.png)

#### Correção 6 · Placa do motor desenhada a partir do cadastro

A Sprint 3 exibia uma foto hospedada em um site de catálogo de terceiros, com a
legenda "extraída via visão computacional". Agora a placa é desenhada em SVG com
os dados reais do ativo (`components/nameplate.py`), a aplicação não depende mais
de internet para abrir, e a tabela ao lado traz uma coluna de confiança por
campo, vazia enquanto a origem é o cadastro manual. O contrato já está no formato
que o módulo de visão computacional deverá devolver, então ligar o OCR real é
trocar a origem do dado, não redesenhar a tela.

#### Demais correções e melhorias

| Área | Mudança |
|---|---|
| Componentização | Dashboard, plantas e consulta passaram a usar os cards compartilhados; gráfico extraído para `components/charts.py` |
| Cadastro | Edição de ficha (ligando o `atualizar_equipamento()` que existia desde a Sprint 1 e nunca foi chamado), validação de TAG duplicada, campos de planta, área e limites por ativo |
| Painel | Filtros por planta, área e criticidade; botão de simulação de anomalia; histórico de eventos persistido em disco |
| Dashboard | Selo ONLINE calculado pela idade da leitura; exportação da janela em CSV; tabela de limites aplicados com a origem de cada faixa |
| Dados brutos | Registro de leitura de campo no mesmo histórico das demais telas (human-in-the-loop) |
| Consulta | Estado operacional na tabela, busca por TAG, modelo ou fabricante, atalhos para editar e para o dashboard |
| Tema | `.streamlit/config.toml` fixa o tema escuro, que os cards assumiam desde a Sprint 2 sem nunca ter sido declarado |
| Estrutura | Telas movidas de `pages/` para `views/`, eliminando a navegação automática que o Streamlit criava em paralelo à declarada em `st.navigation()` |
| Massa de dados | Frota de teste passou de um para quatro ativos, distribuídos em duas plantas e quatro áreas |
| Qualidade | 42 testes automatizados, incluindo testes de interface |

### 2.4 Rastreabilidade: o que mudou em cada arquivo

A comparação com a Sprint 3 pode ser feita arquivo a arquivo. Cada docstring de
módulo alterado nesta sprint tem uma seção "Mudanças da Sprint 4" que explica o
que era antes e por que mudou, de modo que o próprio código documenta o diff.

| Área | Arquivos | Situação em relação à Sprint 3 |
|---|---|---|
| Telemetria | `services/telemetry_service.py` | Novo. Fonte única de leituras, limites e status |
| Telemetria | `services/data_generator.py` | Removido, substituído pelo serviço acima |
| Localização | `services/plant_service.py` | Novo. Planta e área reais |
| Alertas | `services/alert_service.py` | Reescrito para consumir a fonte única; eventos persistidos |
| Cadastro | `services/equipment_service.py` | Alterado: localização, limites por ativo, TAG única, edição |
| Conversão | `services/data_converter.py` | Alterado: sensor, referência do ESP32 e divisor parametrizados |
| Telas | `pages/` para `views/` (6 telas) | Reescritas e movidas |
| Componentes | `components/alert_components.py` | Alterado: cards compartilhados por todas as telas |
| Componentes | `components/charts.py`, `components/nameplate.py` | Novos |
| API | `api/` (main, security, observabilidade, schemas, routers) | Novo. Protótipo REST |
| Integração | `services/gateway.py`, `api_client.py`, `settings.py` | Novos. Alternância entre origem local e API |
| Feedback | `services/feedback_service.py` | Novo |
| Qualidade | `tests/` (42 testes) | Novo |
| Configuração | `.streamlit/config.toml`, `requirements.txt`, `.env.example` | Novos |

Diferença acumulada entre a Sprint 3 e a entrega final: 47 arquivos alterados,
3.660 linhas adicionadas e 696 removidas.

---

## 3. Diferenciais e Resultados da Solução

### 3.1 A jornada do operador, de ponta a ponta

O Challenge pede que a solução leve o operador de monitorar a receber o alerta e
a agir. No DUO essa jornada é contínua e demonstrável em quatro passos.

**Passo 1 · Monitorar.** A aplicação abre no Painel de Alertas, antes de
qualquer seleção de equipamento. O operador vê a contagem da frota por estado e
os ativos ordenados do mais crítico ao saudável.

![Painel de Alertas](img/01_painel_alertas.png)

**Passo 2 · Receber o alerta.** Quando um ativo muda de estado, o painel exibe
uma notificação persistente nomeando a transição, e o evento entra no histórico.
O print abaixo mostra o EQ-001 passando de NORMAL para CRÍTICO:

![Transição de estado no painel](img/07_painel_anomalia.png)

**Passo 3 · Entender.** O card traz o resumo textual do evento, que nomeia o
parâmetro responsável, compara com o limite daquele ativo e informa a tendência
calculada sobre o histórico real. No exemplo acima: vibração em 7,55 mm/s contra
o limite de 7,1 mm/s, com alta de 25,7% nas últimas duas horas.

**Passo 4 · Agir.** Abaixo do resumo, o card de apoio à decisão indica a ação, o
tipo de inspeção pertinente ao sensor que disparou e o prazo sugerido. O atalho
leva ao dashboard do ativo, onde a série temporal mostra se o desvio é um pico
isolado ou uma tendência.

![Dashboard de telemetria](img/06_dashboard.png)

### 3.2 Diferenciais técnicos

**Arquitetura desacoplada, comprovada na prática.** Desde a Sprint 1 o projeto
separa telas de regra de negócio. A prova de que o desacoplamento é real veio
nesta sprint: a API REST construída na seção 5 consome exatamente os mesmos
módulos de `services/`, e nenhuma linha deles precisou mudar para isso. A mesma
interface roda consumindo o repositório local ou a API, decidido por variável de
ambiente, sem alteração em nenhuma tela.

**Fonte única de verdade.** Painel, dashboard, navegação por planta, consulta e
tela de dados brutos leem o mesmo repositório de telemetria. É o que garante que
duas telas nunca discordem sobre o estado de um ativo.

**Limites que respeitam o ativo e a norma.** Faixa de corrente derivada da
corrente nominal de placa, faixa de vibração pela ISO 10816-1 classe II, e
possibilidade de sobrescrita por ativo. A interface mostra a origem de cada
faixa, para que o operador saiba de onde veio o número que disparou o alerta.

**Cores semânticas aplicadas de forma consistente.** Verde, amarelo e vermelho
são definidos em um ponto só (`telemetry_service.CORES_STATUS`) e consumidos
pelos componentes, pelos gráficos e pelos cards. A cor nunca é a única portadora
da informação: todo estado aparece também por texto (NORMAL, ALERTA, CRÍTICO) e
por ícone, o que mantém a leitura possível para quem tem baixa visão de cores.

**Rastreabilidade.** Histórico de eventos persistido com a transição explícita
(de qual estado para qual, em que sensor, com qual resumo), exportação da janela
de telemetria em CSV, e registro de leituras de campo com a mesma estrutura das
automáticas.

**Design para latência e human-in-the-loop.** A atualização automática roda em
fragmento, sem bloquear a tela; o operador pode registrar leitura manual quando
a telemetria automática está fora do ar; e o canal de feedback sobre o resumo
("útil" ou "pouco útil") alimenta o conjunto de avaliação que servirá para medir
o modelo de NLP quando ele substituir as regras atuais.

**Preparação honesta para a IA.** O resumo textual é gerado por regras, e a
interface diz isso de forma explícita em cada card ("Texto gerado por: regras
(stub de NLP)"). O contrato de `gerar_resumo_nlp()` já é o definitivo: recebe
equipamento, status, sensor, leitura e limites, devolve texto em português.
Trocar a implementação por uma chamada ao pipeline de NLP não exige mudança em
nenhuma tela nem em nenhum componente.

### 3.3 Evidências de funcionamento

Além dos prints, a entrega traz 42 testes automatizados que podem ser executados
pelo avaliador com um comando:

```
$ python3 -m pytest -q
..........................................                               [100%]
42 passed
```

A suíte cobre três níveis:

* **API** (`tests/test_api.py`): autenticação por chave, propagação de trace_id,
  formato dos erros, contratos dos endpoints e regra de limites;
* **Regras operacionais** (`tests/test_regras_operacionais.py`): limites por
  ativo, status geral pelos três sensores, persistência, anomalia forçada e
  compatibilidade do sensor de corrente;
* **Interface** (`tests/test_interface.py`): abertura das seis telas com
  `streamlit.testing.v1.AppTest`, jornada completa de simulação de anomalia,
  filtro real por área e recusa de TAG duplicada.

Vários testes existem especificamente para travar os defeitos corrigidos nesta
sprint, de forma que uma regressão futura falhe na suíte. Por exemplo:

```python
def test_status_geral_considera_o_pior_sensor():
    leitura = {"temperatura": 40.0, "vibracao": 8.0, "corrente": 15.0}
    status, sensor = tel.status_geral(leitura, tel.limites_para(MOTOR))
    # Na Sprint 3 a tela de plantas olhava só a temperatura e mostraria NORMAL aqui.
    assert (status, sensor) == ("CRÍTICO", "vibracao")
```

### 3.4 Como a solução atende ao Challenge Forzy

O desafio pede que o gêmeo digital do motor saia do dado bruto e chegue à
decisão de manutenção. A contribuição do Front End nesse percurso:

| Necessidade do Challenge | Resposta da solução |
|---|---|
| Conhecer o ativo | Cadastro técnico completo, com localização e limites próprios, editável |
| Ler o sinal do sensor | Conversão de ADC parametrizada pelo hardware real, com verificação de compatibilidade entre sensor e ativo |
| Ver o estado | Dashboard com telemetria atual, séries temporais e faixas do ativo desenhadas sobre o gráfico |
| Ser avisado | Painel de alertas como tela inicial, com atualização manual e automática e notificação de transição |
| Entender o que houve | Resumo textual com parâmetro responsável, comparação com o limite e tendência |
| Decidir o que fazer | Card de apoio à decisão com ação, tipo de inspeção e prazo |
| Confiar no que vê | Fonte única, histórico persistido, origem dos limites exposta e exportação em CSV |

---

## 4. Pendências, Justificativas e Melhorias Futuras

Esta seção lista o que não foi feito, com o motivo real.

### 4.1 Pendências

**1. Telemetria ainda é simulada.** Não há ESP32 publicando leitura real. O
motivo é dependência externa: o hardware e o acesso ao ativo físico não fazem
parte do escopo da disciplina de Front End, e a integração depende da entrega de
coleta. O impacto foi contido com a decisão de arquitetura: a simulação está
isolada em `telemetry_service.avancar_leitura()`, uma função só, e o front-end
consome a série persistida sem saber quem a escreveu. Ligar o dado real é
substituir o produtor dessa série.

**2. Resumos vêm de regras, não de modelo de NLP.** O pipeline de NLP pertence a
outra disciplina do Challenge e, no planejamento do grupo, a entrega de RAG e
assistente conversacional ficou fora do escopo deste ciclo. A interface está
pronta: contrato fixado, etiqueta de origem visível ao operador e canal de
feedback já coletando avaliações.

**3. Detecção de anomalia é por limiar, não por modelo.** O status sai da
comparação com faixas fixas, que não captura padrões como aquecimento lento
correlacionado com aumento de vibração. A tendência de duas horas exibida no
resumo é um primeiro passo nessa direção, mas não substitui um modelo. Depende da
entrega de Machine Learning.

**4. Visão computacional da placa não foi implementada.** A placa é desenhada a
partir do cadastro. A decisão foi de escopo: implementar OCR confiável de
plaqueta metálica, com variação de iluminação e ângulo, é um projeto por si só.
O que cabia ao Front End foi feito: contrato de campos com grau de confiança e
tela preparada para exibi-lo.

**5. Não há autenticação nem perfis de usuário na interface.** Qualquer pessoa
com acesso à aplicação cadastra, edita e simula anomalia. A API já nasceu com
API Key, mas a interface não tem login nem distinção entre operador e
supervisor. Ficou de fora por prazo, e porque o protótipo roda em rede interna
controlada.

**6. Persistência em arquivo JSON.** Atende à demonstração e a uma frota
pequena, mas não suporta escrita concorrente nem volume de produção. A troca por
PostgreSQL ou por um banco de séries temporais estava condicionada à existência
da camada de API, que só agora foi prototipada.

**7. Responsividade para celular não foi tratada.** O layout foi desenhado para
a tela de desktop do centro de controle. Em telefone, os cards de três colunas
ficam comprimidos. O caso de uso em campo existe e justifica o trabalho, mas não
foi priorizado.

**8. Acessibilidade verificada apenas parcialmente.** Estado nunca depende só de
cor, mas não houve teste com leitor de tela, e os cards construídos com HTML
próprio não têm marcação ARIA.

### 4.2 Melhorias futuras priorizadas

A ordem considera o valor para a operação e o custo de implementação.

| Prioridade | Melhoria | Por que agora | Esforço |
|---|---|---|---|
| 1 | Concluir a migração para a API e trocar JSON por PostgreSQL | A API já existe e a fachada já alterna origem; falta mover a escrita e o banco | Médio |
| 2 | Ligar o pipeline de NLP no lugar do stub | Contrato fixado e feedback já sendo coletado para avaliar o resultado | Baixo no Front End |
| 3 | Ingestão real do ESP32 por MQTT ou HTTP, escrevendo na série persistida | Produtor isolado em uma função; nada no front-end muda | Médio |
| 4 | Autenticação e perfis (operador lê, supervisor edita e simula) | Pré-requisito para sair do ambiente controlado | Médio |
| 5 | Modelo de detecção de anomalia no lugar do limiar | Depende da disciplina de ML; a interface já exibe o sensor responsável e a tendência | Alto |
| 6 | Notificação fora da tela (e-mail, WhatsApp ou Teams) para estado crítico | Hoje o alerta só existe com a aplicação aberta | Baixo |
| 7 | Layout responsivo para uso em campo | Habilita a consulta durante a inspeção | Médio |
| 8 | Revisão de acessibilidade com leitor de tela e marcação ARIA nos cards | Dívida conhecida da componentização em HTML próprio | Baixo |

---

## 5. Ir Além: Separação Front End e Back End por API REST

A seção opcional foi implementada como protótipo funcional, não apenas como
proposta. O código está em `api/`, roda, tem documentação interativa e está
coberto por testes.

### 5.1 Arquitetura proposta e estado atual

```
                 ANTES (Sprints 1 a 3)              DEPOIS (protótipo da Sprint 4)

            ┌──────────────────────┐            ┌──────────────────────┐
            │  Streamlit (views/)  │            │  Streamlit (views/)  │
            └──────────┬───────────┘            └──────────┬───────────┘
                       │ import direto                     │ services/gateway.py
                       ▼                                   │ (escolhe a origem)
            ┌──────────────────────┐                ┌──────┴───────┐
            │     services/        │                ▼              ▼
            └──────────┬───────────┘        ┌───────────┐   ┌──────────────┐
                       ▼                    │  local    │   │ services/    │
            ┌──────────────────────┐        │ data/*.json│  │ api_client   │
            │     data/*.json      │        └───────────┘   └──────┬───────┘
            └──────────────────────┘                               │ HTTP + X-API-Key
                                                                   ▼
                                                        ┌─────────────────────┐
                                                        │  FastAPI (api/)     │
                                                        │  trace_id · erros   │
                                                        └──────────┬──────────┘
                                                                   ▼
                                                        ┌─────────────────────┐
                                                        │     services/       │
                                                        │  (sem alteração)    │
                                                        └──────────┬──────────┘
                                                                   ▼
                                                        ┌─────────────────────┐
                                                        │ data/*.json → SGBD  │
                                                        └─────────────────────┘
```

O ponto central: `services/` é consumido tanto pelas telas quanto pela API. A
separação não exigiu reescrever regra de negócio porque a regra nunca esteve
dentro da tela.

### 5.2 Endpoints implementados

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

![Documentação interativa da API](img/10_api_swagger.png)

### 5.3 Autenticação por API Key

Chave estática no header `X-API-Key`, lida de variável de ambiente, com
comparação por `secrets.compare_digest` para não vazar informação pelo tempo de
resposta. A escolha é deliberada: a API serve a rede industrial e precisa de
proteção simples de operar, sem depender de provedor de identidade. O `/health`
fica fora da proteção, para que a sonda do ambiente não precise de credencial.

```
$ curl -s http://localhost:8000/v1/alertas
{"erro":{"codigo":401,
         "mensagem":"Credencial ausente. Envie o header X-API-Key.",
         "trace_id":"7ec9a64d-46a4-4f34-ae15-628edb013d45"}}
```

### 5.4 Observabilidade e tratamento de erros

Cada requisição recebe um `trace_id`: se o cliente enviar `X-Trace-Id`, o valor
é reaproveitado, permitindo correlacionar a ação na interface com a chamada no
servidor; caso contrário a API gera um. O identificador volta no header, aparece
no corpo de qualquer erro e é registrado no log junto com rota, status e duração.

```
$ curl -s -D - http://localhost:8000/health | head -7
HTTP/1.1 200 OK
x-trace-id: f95b6b79-54c3-4680-b07e-526216fbba91
x-response-time-ms: 0.9
```

Todo erro sai no mesmo formato, em português, sem stack trace:

```
$ curl -s -H "X-API-Key: ..." http://localhost:8000/v1/equipamentos/EQ-XYZ
{"erro":{"codigo":404,
         "mensagem":"Nenhum ativo cadastrado com a TAG EQ-XYZ.",
         "trace_id":"e76012c4-7135-44f4-93be-55965a0c301b"}}
```

Erros de validação nomeiam o campo problemático, em vez de devolver a estrutura
crua do Pydantic:

```
{"erro":{"codigo":422,
         "mensagem":"Dados inválidos no pedido. potencia_kw: Input should be greater than 0",
         "trace_id":"..."}}
```

### 5.5 Degradação graciosa

Se a API cair ou recusar a credencial, `services/gateway.py` registra o problema
e volta a servir os dados locais, mantendo a interface de pé e avisando o
operador com a mensagem e o trace_id. Comportamento verificado em execução:

```
origem efetiva: api | equipamentos via API: ['EQ-001', 'EQ-002', 'EQ-003', 'EQ-004']
fallback -> local | erro: Não foi possível falar com a API em http://127.0.0.1:9999
ainda devolveu 4 equipamentos (degradação graciosa)
```

### 5.6 Feedback do usuário sobre a resposta da IA

Cada resumo exibido no dashboard pode ser avaliado como útil ou pouco útil, com
comentário opcional. O registro guarda a TAG, o status, o texto avaliado, o
provedor que o gerou e o trace_id da requisição. Quando o modelo de NLP
substituir as regras, esse conjunto permite comparar as duas versões com dado
real de operação, em vez de impressão subjetiva.

### 5.7 Plano de migração

| Etapa | Ação | Situação |
|---|---|---|
| 1 | Isolar a regra de negócio em `services/`, sem dependência de Streamlit | Concluída desde a Sprint 1 |
| 2 | Expor a regra por HTTP, sem duplicar código | Concluída nesta sprint |
| 3 | Fachada no front-end para alternar entre local e API | Concluída nesta sprint |
| 4 | Autenticação, trace_id e erros padronizados | Concluída nesta sprint |
| 5 | Mover a escrita (cadastro e leitura manual) para a API em produção | Endpoints prontos, falta tornar o modo API o padrão |
| 6 | Trocar JSON por PostgreSQL, mantendo a assinatura dos serviços | Próximo passo |
| 7 | Ingestão do ESP32 publicando na série persistida | Depende da disciplina de coleta |
| 8 | Autenticação de usuário na interface, com perfis | Planejada |

---

## 6. Conclusão

A Sprint 4 fechou a distância entre o que a interface mostrava e o que o sistema
realmente sabia. A correção mais importante foi arquitetural e invisível na tela:
unificar a origem das leituras, de modo que painel e dashboard nunca mais possam
discordar sobre o mesmo motor. A partir dela vieram as demais, incluindo as que
o projeto carregava desde a Sprint 1 sem perceber, como limites de corrente que
colocariam o motor em alerta operando dentro da especificação de placa e uma
conversão de sinal incompatível com o hardware previsto.

O resultado é uma interface em que a jornada pedida pelo Challenge acontece de
ponta a ponta e pode ser demonstrada ao vivo, com a transição de estado provocada
por um botão, e em que cada número exibido tem origem declarada: o limite diz de
onde veio, o resumo diz quem o escreveu, e a leitura diz quando chegou.

O protótipo de API confirmou a aposta feita na primeira sprint. O desacoplamento
entre telas e regra de negócio, que até aqui era uma afirmação de documentação,
foi submetido ao teste real de sustentar um segundo consumidor: a API nasceu sem
que uma linha de `services/` precisasse mudar, e a mesma interface passou a rodar
sobre as duas origens de dados.

O que resta é conhecido, está documentado com o motivo de não ter sido feito, e
depende em boa parte de entregas das outras disciplinas do Challenge. Nenhuma
das pendências exige voltar atrás em decisão de arquitetura, o que é o melhor
indicador de que a estrutura escolhida no início do semestre se sustentou.

---

## Anexo A · Como executar

Requisitos: Python 3.9 ou superior.

```bash
git clone https://github.com/gabrielpalmeiraa/duo-digital-twin.git
cd duo-digital-twin
pip3 install -r requirements.txt
```

**Interface (modo padrão, dados locais):**

```bash
python3 -m streamlit run app.py
```

A aplicação abre em http://localhost:8501, já no Painel de Alertas. Na primeira
execução o histórico dos ativos é semeado automaticamente.

**API REST:**

```bash
export DUO_API_KEY=duo-dev-key
python3 -m uvicorn api.main:app --reload --port 8000
```

Documentação interativa em http://localhost:8000/docs.

**Interface consumindo a API:**

```bash
export DUO_DATA_SOURCE=api
export DUO_API_URL=http://localhost:8000
export DUO_API_KEY=duo-dev-key
python3 -m streamlit run app.py
```

A barra lateral indica qual origem está em uso.

**Testes:**

```bash
python3 -m pytest -q
```

## Anexo B · Estrutura do projeto

```
duo-digital-twin/
├── app.py                        Entrada da aplicação e navegação
├── views/                        Telas
│   ├── 00_painel_alertas.py      Painel de alertas e estados (tela inicial)
│   ├── 01_consulta.py            Consulta e ficha técnica
│   ├── 02_cadastro.py            Cadastro e edição de ativos
│   ├── 03_dados_brutos.py        Conversão de sinais e leitura de campo
│   ├── 04_plantas.py             Navegação por planta e área
│   └── 05_dashboard.py           Dashboard de telemetria
├── components/                   Componentes de UI reutilizáveis
│   ├── alert_components.py       Cards de alerta, ativo, evento e métrica
│   ├── charts.py                 Séries temporais com faixas do ativo
│   └── nameplate.py              Placa do motor em SVG
├── services/                     Regra de negócio, sem dependência de Streamlit
│   ├── telemetry_service.py      Fonte única de leituras, limites e status
│   ├── alert_service.py          Alertas, resumos e recomendações
│   ├── equipment_service.py      Cadastro dos ativos
│   ├── plant_service.py          Plantas e áreas
│   ├── data_converter.py         Conversão de sinais do ADC
│   ├── feedback_service.py       Avaliação dos resumos
│   ├── gateway.py                Fachada local ou API
│   ├── api_client.py             Cliente HTTP da API
│   └── settings.py               Configuração por ambiente
├── api/                          Protótipo de back-end (seção "Ir além")
│   ├── main.py                   Aplicação FastAPI e tratamento de erros
│   ├── security.py               Autenticação por API Key
│   ├── observabilidade.py        trace_id e log de requisições
│   ├── schemas.py                Contratos Pydantic
│   ├── mapeadores.py             Tradução entre modelo interno e contrato
│   └── routers/                  Equipamentos, alertas, telemetria, feedback
├── tests/                        42 testes (API, regras e interface)
├── data/                         Cadastro e estado de execução
└── docs/                         Esta documentação e as evidências visuais
```
