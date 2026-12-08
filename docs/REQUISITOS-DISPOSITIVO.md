# Requisitos do dispositivo (REQ-01)

> **Escrito em 05/11/2026**, sobre `develop` `aeec783`. Responde ao objetivo específico do TCC que
> promete "definir os requisitos iniciais (dimensões, conforto, autonomia, aquecimento, custo e
> segurança)". Até aqui o texto do TCC não tinha seção de requisitos, embora o cronograma marcasse a
> atividade como concluída.
>
> **Os números calculados saem de `scripts/requisitos_dispositivo.py --conferir`**, que roda no CI
> (job `documentos`). O script deriva cada número do modelo de energia já conferido
> (`estudo_cadencia.py`) e do próprio firmware (`firmware/partitions.csv`, `fila_flash.h`,
> `sketch.ino`). Nenhum número desta página foi escrito de cabeça.

## Como ler

Cada requisito tem um **critério verificável**, de onde ele vem e em que **estado** está:

| Estado | Significado |
|---|---|
| **Atendido em teste** | Verificado por teste automatizado no computador. Ainda não na placa. |
| **Calculado** | Atendido pelo modelo, com as premissas declaradas. Falta medir. |
| **A medir** | Precisa da placa montada (depende da solda do sensor). |
| **Aberto** | Falta uma decisão ou uma compra. O item do backlog que a carrega está indicado. |
| **Proposto** | O valor do critério é proposta deste documento e **precisa ser confirmado pelos autores e pelo orientador**. |

Nada aqui foi medido na placa: o firmware de produto ainda não rodou nela.

---

## 1. Medição e dados

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-01 | Medir o movimento continuamente durante a captação | Acelerômetro a 50 Hz, filtro passa-baixas de 21 Hz e faixa de ±8 g, sem lacuna entre esvaziamentos da fila do sensor | `ARQ-01`; `firmware/nucleo/fifo_mpu.h`; `CALCULOS-TCC.md` Z.1 | Atendido em teste · a medir na placa (`FW-05`) |
| RD-02 | Resumir cada época de 30 s no próprio dispositivo | Uma linha por época: rótulo de repouso ou movimento, 6 características e a direção da gravidade | Contrato de dados v2.7.0, §2.6; `payload.cpp` | Atendido em teste |
| RD-03 | Características independentes da orientação do travesseiro | Nenhuma característica muda quando o sinal é rotacionado | `test_features_invariantes_a_rotacao` (`ml/testes/test_vetor_dourado.py`) | Atendido em teste |
| RD-04 | O dispositivo calcula o mesmo que o pipeline de análise | O núcleo em C++ reproduz o vetor de referência do pipeline em Python | Alvo `dourado` do firmware; `test_dourado_cadeia_c2.py` | Atendido em teste |
| RD-05 | Não perder dados sem rede por pelo menos uma noite | Fila na *flash* com capacidade ≥ 8 h. **Calculado a partir do firmware: 32 704 registros, 272,5 h (11,4 dias)** | `partitions.csv`; `fila_flash.h`; `make capacidade` | Atendido em teste |
| RD-06 | Não perder épocas por queda de energia ou falha de envio | Uma época sai da fila só depois de o servidor confirmar o recebimento; a fila sobrevive à reinicialização | `firmware/nucleo/fila_flash.h`, `lote.cpp`; alvo `fila` (mutação 13/13) | Atendido em teste |
| RD-07 | Os dados chegam ao painel dentro de um intervalo previsível | Envio a cada 10 min, em lotes de **20 épocas**; atraso máximo de 10 min mais a duração do envio, com rede | `sketch.ino` (`INTERVALO_DE_ENVIO_US`) | Atendido em teste · a medir na placa |
| RD-08 | Volume de dados previsível | **960 registros por noite de 8 h**, independentemente da quantidade de movimento | Época de 30 s | Calculado |

## 2. Autonomia

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-09 | Funcionar uma semana sem recarga, sempre ligado | **7 dias = 168 h** de operação contínua (o projeto não tem botão de liga e desliga) | Proposta deste documento | **Proposto** |
| RD-10 | Bateria dimensionada pela corrente medida, e não pela estimada | A capacidade é escolhida depois de medir o consumo fixo da placa (ver a tabela abaixo) | `CALCULOS-TCC.md` Z.4.5; `HW-02` | Aberto (`HW-02`) |

✏️ *17/11 (`HW-02`, `docs/ESTUDO-ENERGIA.md` §4): proposta de um **mínimo de 72 h** (três noites sem recarga) abaixo do alvo de 168 h do RD-09; a confirmar pelos autores e pelo orientador, como o RD-09. A célula recomendada (LiFePO4 18650, ~1 500 mAh) dá 89 a 164 h com a placa intacta e ~179 h sem os dois LEDs de energia — estimativa, a medir pelo RD-10; revisada no mesmo dia, com o processador a 240 MHz (`ESTUDO-ENERGIA.md` §3.1).*

**Capacidade necessária para 168 h**, pela Equação 2 (A = C/I), conforme o consumo fixo da placa, que
**não foi medido**:

| Consumo fixo da placa | Corrente de referência (2,28 mA) | Pior caso da varredura (5,19 mA) |
|---|---|---|
| 0 mA (só os circuitos integrados) | **383 mAh** | 872 mAh |
| 1 mA | 551 mAh | 1 040 mAh |
| 5 mA | 1 223 mAh | 1 712 mAh |
| 10 mA | 2 063 mAh | **2 552 mAh** |

A leitura importante é a da coluna da esquerda. Com os circuitos integrados apenas, a semana cabe
numa bateria pequena. O consumo fixo da placa ESP32 DevKit V1 (regulador e conversor USB-serial),
na faixa de 1 a 10 mA, multiplica a capacidade necessária por até cinco. É por isso que o RD-10 manda
medir antes de comprar.

## 3. Aquecimento

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-11 | Potência média baixa o bastante para não aquecer o travesseiro | **7,5 mW** com a corrente de referência; **50,1 mW** no pior caso da varredura com placa de 10 mA | P = V·I, 3,3 V | Calculado |
| RD-12 | Limitar o aquecimento da face do travesseiro atribuível ao dispositivo | Depois de 8 h de operação, a elevação atribuível ao dispositivo deve ser **≤ 1 °C** no ponto de maior contribuição térmica na face sobre ele. Calcular (face − controle) com o dispositivo ligado menos (face − controle) na linha de base, com o dispositivo desligado, a mesma carga térmica e os mesmos dois pontos. | **08/12/2026.** O critério anterior usava a diferença bruta. Foi substituído porque o gradiente térmico da cabeça e a posição do controle podem dominar essa diferença. [Estimativa por simulação e roteiro do CALC-05](SIMULACAO-TERMICA.md) | **Proposto** · a medir (CALC-05) |
| RD-13 | Picos de potência curtos e espaçados | Rádio de 0,33 a 0,79 W (100 a 240 mA), por 2 a 8 s, a cada 10 min | `CALCULOS-TCC.md` Z.4.5 | Calculado |

O RD-12 é comparativo e usa dois termopares. A comparação antes e depois da energização desconta a linha de base do campo térmico de contato. Um limite absoluto de temperatura de contato exigiria fundamentação normativa própria (DOC-06b).

## 4. Dimensões e conforto

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-14 | O módulo não é percebido pela cabeça | Espessura e área máximas do módulo encapsulado | — | **Aberto**: depende do encapsulamento e do travesseiro escolhido |
| RD-15 | Nenhuma emissão perceptível à noite | Sem som; nenhuma luz visível através do travesseiro | — | A medir: a placa DevKit V1 tem um LED de energia sempre aceso |
| RD-16 | Nada preso ao corpo | O dispositivo fica inteiro dentro do travesseiro | Escopo do projeto (Seção 5.2 do TCC) | Atendido por concepção |

## 5. Custo

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-17 | Custo de componentes de um protótipo | Soma dos preços pagos (ESP32 DevKit V1, módulo GY-521, bateria, carregador, encapsulamento) | `docs/ESTUDO-CUSTOS-E-VIABILIDADE.md` §1 (`VIA-03`) | ✏️ *25/11:* **R$ 219,36** com o carregador (R$ 190,46 dentro do travesseiro), pelos preços pagos e com o menor preço quando a peça foi comprada em duas lojas. **Falta o encapsulamento** (`HW-04`), e o C2 está com o preço do cerâmico errado até a troca |

## 6. Segurança

| ID | Requisito | Critério verificável | Origem | Estado |
|---|---|---|---|---|
| RD-18 | Nenhuma tensão acima de 3,3 V nos pinos do ESP32 | Tensão de repouso de SDA e SCL medida ≤ 3,3 V; os *pull-ups* do módulo ligados ao trilho de 3,3 V | `CALCULOS-TCC.md` Z.3; `DIAG-02` | **Aberto** (`HW-02`, `HW-08`) |
| RD-19 | Bateria protegida contra sobrecarga, descarga profunda e curto-circuito | Módulo de carga com circuito de proteção | `HW-02` | **Aberto** (`HW-02`): ✏️ *25/11:* placa de proteção LiFePO4 1S, carregador TP5000, fusível e chave comprados; falta montar e medir |
| RD-20 | Dados cifrados em trânsito, com o servidor autenticado | HTTPS com conferência do certificado contra as raízes do firmware | `SEC-15`; `conferir_tls_firmware.py` | Atendido em teste e no monitor da produção |
| RD-21 | Credencial do dispositivo revogável, sem expor segredo se o banco vazar | Token guardado como resumo criptográfico; marcação de revogação | Tabela `devices` | Atendido |
| RD-22 | Cada pessoa vê só os próprios dados | Isolamento no próprio banco (RLS), não por filtro na aplicação | Suíte RLS (174 testes) e mutação 32/32 | Atendido em teste |
| RD-23 | Dados não guardados indefinidamente | Prazo de retenção ou declaração formal de que não haverá | `LGPD-02` | **Aberto** (`LGPD-02`) |

---

## O que fica para os autores

1. **Confirmar ou trocar os dois valores propostos:** 7 dias sem recarga (RD-09) e 1 °C de
   elevação (RD-12).
2. ~~**Informar os preços pagos** (RD-17)~~ ✏️ *25/11: informados (`VIA-03`).* Quando houver, as dimensões do travesseiro e do
   encapsulamento (RD-14).
3. **A medir na placa:** RD-01, RD-07, RD-12, RD-15 e RD-18. A primeira medição útil é a do consumo
   fixo da placa, porque é ela que decide a bateria (RD-10).
