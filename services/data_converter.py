"""
Conversão de sinais brutos
==========================
Converte a contagem do ADC em unidades de engenharia (V, A, RPM, °C).

Mudanças da Sprint 4
--------------------
A conversão da Sprint 1 trazia três premissas que não fecham com o hardware
previsto para o projeto (ESP32 lendo um ACS712 alimentado em 5 V):

1. Sensibilidade fixa em 0,185 V/A, que é a do ACS712-05B. Esse componente
   satura em 5 A, enquanto o motor cadastrado tem 28,5 A nominais: a leitura
   nunca alcançaria a faixa real do ativo. Agora o modelo do sensor é parâmetro,
   com as três variantes do componente.
2. Referência de 5 V no ADC. O ESP32 lê de 0 a 3,3 V, então a mesma contagem
   produzia uma tensão cerca de 50% maior do que a real.
3. Offset de corrente zero fixo em 2,5 V aplicado sobre uma leitura de 3,3 V. O
   ACS712 entrega Vcc/2 em repouso, ou seja 2,5 V quando alimentado em 5 V, e
   esse valor está acima do fim de escala do ADC do ESP32.

O ponto 3 expõe uma restrição de hardware que a interface precisa respeitar: sem
condicionamento, o ESP32 não consegue ler o sinal do ACS712 na faixa do motor.
Por isso a função recebe o ganho do divisor resistivo, e `faixa_mensuravel()`
informa até quantos ampères aquela combinação de sensor, referência e divisor
alcança. A tela de dados brutos usa esse cálculo para avisar quando a montagem
escolhida não cobre a corrente nominal do ativo.
"""

from __future__ import annotations

# Sensibilidade (V/A) das variantes do sensor de efeito Hall ACS712.
SENSORES_CORRENTE = {
    "ACS712-05B (±5 A)": 0.185,
    "ACS712-20A (±20 A)": 0.100,
    "ACS712-30A (±30 A)": 0.066,
}

VREF_PADRAO = 3.3    # ESP32: fim de escala do ADC
BITS_PADRAO = 12     # ESP32: ADC de 12 bits (0 a 4095)
VCC_SENSOR_PADRAO = 5.0   # Alimentação do ACS712
DIVISOR_PADRAO = 0.66     # Ganho do divisor resistivo entre sensor e ADC


def raw_to_volts(raw: float, vref: float = VREF_PADRAO, bits: int = BITS_PADRAO) -> float:
    """Tensão presente no pino do ADC."""
    return round(raw * vref / (2**bits - 1), 3)


def raw_to_amperes(
    raw: float,
    sensibilidade: float = SENSORES_CORRENTE["ACS712-30A (±30 A)"],
    vref: float = VREF_PADRAO,
    bits: int = BITS_PADRAO,
    vcc_sensor: float = VCC_SENSOR_PADRAO,
    divisor: float = DIVISOR_PADRAO,
) -> float:
    """
    Converte a contagem do ADC em corrente.

    O sinal é desfeito na ordem inversa da montagem: tensão no pino, desfaz o
    divisor para obter a saída real do sensor, subtrai o offset de corrente zero
    (Vcc/2) e divide pela sensibilidade do componente.
    """
    if sensibilidade <= 0 or divisor <= 0:
        return 0.0
    volts_pino = raw_to_volts(raw, vref, bits)
    volts_sensor = volts_pino / divisor
    return round((volts_sensor - vcc_sensor / 2) / sensibilidade, 3)


def faixa_mensuravel(
    sensibilidade: float = SENSORES_CORRENTE["ACS712-30A (±30 A)"],
    vref: float = VREF_PADRAO,
    bits: int = BITS_PADRAO,
    vcc_sensor: float = VCC_SENSOR_PADRAO,
    divisor: float = DIVISOR_PADRAO,
) -> float:
    """Maior corrente que a montagem consegue representar antes de saturar o ADC."""
    return round(
        raw_to_amperes(float(2**bits - 1), sensibilidade, vref, bits, vcc_sensor, divisor), 1
    )


def divisor_recomendado(
    corrente_nominal: float,
    sensibilidade: float = SENSORES_CORRENTE["ACS712-30A (±30 A)"],
    vref: float = VREF_PADRAO,
    vcc_sensor: float = VCC_SENSOR_PADRAO,
    margem: float = 1.25,
) -> float:
    """
    Ganho de divisor necessário para que a corrente nominal do ativo, com margem
    de partida, caiba dentro do fim de escala do ADC.
    """
    volts_necessarios = vcc_sensor / 2 + corrente_nominal * margem * sensibilidade
    if volts_necessarios <= 0:
        return 1.0
    return round(min(1.0, vref / volts_necessarios), 2)


def raw_to_rpm(pulsos: int, ppr: int = 1, intervalo_s: float = 1.0) -> float:
    """Converte a contagem de pulsos do encoder em rotação por minuto."""
    if ppr <= 0 or intervalo_s <= 0:
        return 0.0
    return round((pulsos / ppr) * (60.0 / intervalo_s), 1)


def raw_to_temperature(
    raw: float,
    vref: float = VREF_PADRAO,
    bits: int = BITS_PADRAO,
    mv_por_grau: float = 10.0,
) -> float:
    """Converte a contagem do ADC em temperatura para sensor linear de 10 mV/°C (LM35)."""
    volts = raw_to_volts(raw, vref, bits)
    return round(volts * 1000 / mv_por_grau, 1)


CONVERSORES = {
    "Tensão (V)": lambda r: f"{raw_to_volts(r)} V",
    "Corrente (A)": lambda r: f"{raw_to_amperes(r)} A",
    "Rotação (RPM)": lambda r: f"{raw_to_rpm(int(r))} RPM",
    "Temperatura (°C)": lambda r: f"{raw_to_temperature(r)} °C",
}
