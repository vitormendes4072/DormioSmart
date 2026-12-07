# EXP-08 | Respiração com disco piezoelétrico na cama

Pré-registro aprovado em 07/12/2026. Item L3. O teste avalia se um disco piezoelétrico de 27 mm e um ESP32 captam a respiração guiada de um participante acordado acima do sinal da cama vazia em alguma das duas montagens. O EXP-08 é independente da trilha B do EXP-05. O ensaio é de captação no ponto de uso e não mede equivalência à cinta, estagiamento ou diagnóstico.

## Evidência de referência

O EarlySense usou um piezo sob o colchão. Na comparação de 2.162 pontos com contagem de um minuto pela cinta torácica RIP, o artigo relata 94,2% de detecção e 4,7% de erro relativo absoluto. Outro estudo dispôs sensores piezocerâmicos sob um colchão de látex e comparou a frequência respiratória em dez conjuntos de resultados com um oxímetro de dedo simultâneo. São precedentes para testar a modalidade. O desempenho do disco genérico de 27 mm nestas duas montagens é **NÃO CONFERIDO**. [EarlySense, métodos e resultados](https://pmc.ncbi.nlm.nih.gov/articles/PMC5337599/) · [Colchão piezocerâmico, seção 5](https://www.mdpi.com/1424-8220/19/18/3843#sec5-sensors-19-03843)

O EXP-07 obteve κ agregado de 0,4342 com cintas na PSG-Audio. Esse número contextualiza a modalidade de entrada do modelo. A medida do EXP-08 é a frequência guiada em bancada. O filme PVDF fica fora do confirmatório. Para referência, a ficha do TE LDT0-028K traz cerca de 480 pF no ensaio elétrico. No disco, registrar o risco de deriva térmica lenta e a presença ou ausência de deriva no repouso, em caráter descritivo. [EXP-07](EXP-07-QUALIDADE-DO-SINAL.md#execução-da-emenda-1--psg-audio) · [Ficha LDT0-028K, experimento 3](https://media.digikey.com/pdf/Data%20Sheets/Measurement%20Specialties%20PDFs/LDT0-028K.pdf#page=3) · [Manual técnico de filme piezoelétrico](https://www.elotek.com/wp-content/uploads/piezo_tech_manual.pdf)

## Circuito e conta do corte

A capacitância do disco Smart Kits SK4461 é **NÃO CONFERIDA**. Medir o exemplar desconectado, registrar instrumento, faixa, frequência de teste se declarada e leitura em nF. A ficha do Murata 7BB-27-4 dá **20 nF ±30% a 1 kHz** para outro disco de 27 mm. Esse valor ilustra o problema do modo de tensão. Para `f_c = 1/(2πRC) ≤ 0,1 Hz`, seriam necessários pelo menos 79,6 MΩ a 20 nF ou 113,7 MΩ a 14 nF. [Disco SK4461](https://www.smartkits.com.br/disco-piezoeletrico-27mm) · [Catálogo Murata, p. 18 impressa](https://www.mouser.com/datasheet/2/281/p37e-737754.pdf#page=20)

Usar um **MCP6002-I/P** dual CMOS em 3,3 V, com entrada e saída rail-to-rail. A folha informa corrente de polarização típica de ±1 pA nas condições de tabela a 25 °C. É um valor típico. Conferir em bancada a fuga efetiva do conjunto, inclusive diodos, solda e umidade. [Microchip, características elétricas](https://ww1.microchip.com/downloads/en/devicedoc/mcp6001-1r-1u-2-4-1-mhz-low-power-op-amp-ds20001733l.pdf#page=3) · [Microchip, ficha do componente](https://www.microchip.com/en-us/product/MCP6002)

- **Referência.** Divisor de 154 Ω do 3,3 V ao nó `Vmid` e de 100 Ω do nó ao GND, com resistores de ±1% e pelo menos 1/8 W, 10 µF e 100 nF em paralelo ao resistor inferior. O nominal é 1,30 V, com consumo de cerca de 13 mA e impedância de Thévenin de 60,6 Ω, baixa frente ao resistor de ganho de 10 kΩ. No portão, medir a referência em repouso e sua excursão durante o degrau. Usar 100 nF de desacoplamento junto ao CI. `Vmid` é o retorno do disco, a referência de U1A e o ponto inferior do ganho de U1B.
- **Proteção e carga.** Centro do cabo do disco passa por 47 kΩ até o nó inversor de U1A. Usar BAV199LT1G com os dois terminais externos da série unidos a `Vmid` e o nó comum dos diodos na entrada protegida, formando uma limitação antiparalela. A entrada não inversora recebe `Vmid`. Na realimentação de U1A, usar `100 MΩ ∥ 22 nF`, ambos ±5%, com capacitor de filme ou C0G. Verificar o comportamento da proteção e da referência com o disco montado, em bancada e antes das sessões. [Folha onsemi BAV199LT1G](https://www.onsemi.com/download/data-sheet/pdf/bav199lt1-d.pdf) · [Modo carga, manual do fabricante](https://media.digikey.com/pdf/Data%20Sheets/Measurement%20Specialties%20PDFs/Piezo%20Film%20Lab%20Amplifier.pdf#page=2)
- **Ganho em DC e antialiasing.** U1A alimenta um RC de 33 kΩ em série e 1 µF a GND na entrada não inversora de U1B. U1B é não inversor, com `Rg = 10 kΩ` para `Vmid` e `Rf2 = 0 Ω, 30 kΩ, 68 kΩ ou 150 kΩ` da saída à entrada inversora. Os ganhos nominais são 1, 4, 7,8 e 16. A saída de U1B alimenta o segundo RC de 33 kΩ em série e 1 µF a GND, junto ao GPIO34. Cada RC tem polo nominal em 4,82 Hz. Os dois estágios são acoplados em DC, com os RCs separados pelo amplificador. O segundo estágio preserva a referência e não acrescenta um passa-altas.
- **ADC.** Alvo GPIO34 do ADC1, ESP32 clássico, 12 bits e maior atenuação, rotulada 11 dB na API Arduino consultada. A tabela Arduino dá 0,15 a 3,10 V. Para dimensionar o circuito, usar o intervalo efetivo calibrado de **0,15 a 2,45 V** publicado pela Espressif. O centro é 1,30 V. Na PR 2, confirmar que GPIO34 está livre fisicamente na 68c0 e conferir o nome da constante na toolchain. O passo local em mV e o ruído no ADC montado são **NÃO CONFERIDOS**. [API Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/adc.html) · [Espressif, faixa efetiva calibrada e capacitor de entrada](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html)

```text
Disco, malha em Vmid
  sinal → 47 kΩ → nó protegido → U1A (carga, 100 MΩ ∥ 22 nF)
                                       │
                                       ▼
                    RC 33 kΩ / 1 µF → U1B (ganho em DC, ref. Vmid)
                                       │
                                       ▼
                    RC 33 kΩ / 1 µF → GPIO34 / ADC1
```

No modo carga, o polo passa-altas nominal é determinado pela realimentação. `τ = 100 MΩ × 22 nF = 2,20 s` e `f_c = 1/(2πτ) = 0,0723 Hz`. Com ambos os componentes em −5%, `τ = 1,9855 s` e `f_c = 0,0802 Hz`. Esse extremo considera as tolerâncias de R e C. O portão mede o circuito real. Dois passa-altas iguais de 0,0723 Hz em cascata teriam corte conjunto de aproximadamente 0,112 Hz.

**Amplitude respiratória estimada, NÃO CONFERIDA.** Para dimensionar o ganho, considere este cenário. Se o degrau de 1 kg produzir excursão de 1.000 LSB na saída final e a força respiratória efetivamente acoplada tiver pico entre 0,1% e 1% da força do degrau, um polo nominal de 0,0723 Hz daria cerca de **0,94 a 9,4 LSB de pico a 0,2 Hz**, ou **0,6 a 5,6 mV de pico** com a aproximação de 0,6 mV/LSB. O acoplamento, o degrau de 1.000 LSB e a escala local são hipóteses desse cenário. A conta mostra que o sinal pode ficar perto do ruído mesmo com um degrau bem visível. Nenhum número dessa estimativa decide a aprovação.

## Montagem física

Usar a mesma cápsula nas duas posições. Fazer base rígida e tampa arredondada com recortes de policarbonato compacto de 2 mm. Fixar a borda metálica do disco num anel de suporte sobre a base, deixando vão livre sob a região que flexiona. Aplicar uma pré-carga mecânica pequena e estável, ajustada com calços para o ressalto de silicone da tampa manter contato no centro. Um batente periférico limita o curso e desvia sobrecarga para a base. Isolar eletrodos e soldas. Registrar dimensões, folga, pré-carga usada, colchão, enchimento e marcas de posição antes do teste.

```text
         carga pelo lençol ou travesseiro
          tampa de policarbonato, 2 mm
             ressalto de silicone
                      ↓
          borda ─ disco ─ borda
          suporte   vão   suporte
            base de policarbonato
          batente no perímetro da tampa
```

Soldar o circuito em **placa perfurada limpa e seca**, com percurso curto e ilhas isoladas no nó de alta impedância. Limpar o fluxo após soldar. A protoboard serve para conferir ligações. O portão e as sessões usam a placa soldada. Usar cabo blindado de até 20 cm entre disco e primeiro estágio, com alívio de tração nas duas pontas e malha como retorno a `Vmid`. Imobilizar o cabo junto à cápsula. O movimento do cabo pode gerar carga triboelétrica na banda da respiração. A carcaça da eletrônica fica fora do ponto de carga.

## Portão do circuito e seleção cega do ganho

1. Fazer o portão na cápsula montada, sobre apoio rígido e com cama vazia. Usar uma carga adicional total de **1,00 kg ±0,02 kg**, pesada com a interface móvel que a apoia na tampa. Um pacote de arroz de 1 kg pode servir após conferir a massa bruta. Manter a pré-carga da cápsula e a posição do ressalto. Usar a mesma carga em todas as medições.
2. Para cada ganho nominal que for ensaiado, registrar três degraus com pelo menos 5 s de linha de base, colocar a carga rapidamente sem impacto e mantê-la imóvel por pelo menos 25 s. Retirar só depois. Medir no **GPIO34, após U1A, U1B e os dois RCs**, com o mesmo ADC e a mesma média da coleta. O degrau deve produzir excursão de pico de **pelo menos 32 LSB** em relação à linha de base, com a saída entre **0,35 e 2,25 V** durante a tentativa e sem códigos de saturação. Essa faixa deixa 0,20 V de margem em cada extremo do intervalo efetivo da Espressif. 32 LSB são cerca de 19 mV pela aproximação de 0,6 mV/LSB, acima do ruído esperado de alguns códigos. Registrar também o ruído em repouso da bancada e a excursão obtida.
3. Escolher o **maior ganho da lista** que satisfaça a faixa nos três degraus. Fixar os resistores, o ganho e a montagem no diário antes de qualquer captura com o autor deitado. Usar esse ganho em todas as sessões e em ambas as posições. Se nenhum ganho satisfizer a faixa, ajustar o circuito e repetir o portão. Escolher ganho apenas com os degraus, sem usar a captura curta de cadência para esse fim.
4. Com um único polo passa-altas observável, ajustar `y(t) = b + A exp(−t/τ)` nos três registros válidos no ADC, de 0,25 s a 15 s após o início marcado do degrau, já passado o transitório rápido dos RCs. Registrar cada τ e `f_c = 1/(2πτ)`, o resíduo do ajuste e a mediana descritiva. Exigir **`f_c ≤ 0,10 Hz`** nos três degraus válidos. O τ correspondente ao limite é cerca de 1,6 s. Um registro com saturação, carga instável ou ajuste inconclusivo deve ser repetido e documentado antes de liberar sessões.
5. Se houver mais de um polo passa-altas, ou se o decaimento após o assentamento dos passa-baixas não comportar um único exponencial, o portão usa **a resposta medida da cadeia a 0,20 Hz**, sem reduzir a curva a um τ. Injetar senoide de 0,20 Hz por capacitor conhecido e medido no lado do sensor, com fonte de saída flutuante e retorno a `Vmid`, pelo mesmo cabo e entrada protegida, e medir a amplitude no GPIO34 em regime estável. Usar três trechos de 60 s sem saturação, após descartar os primeiros 30 s. Medir a tensão senoidal sobre o capacitor de injeção. A carga de pico é `Q = C_inj × V_pico` e a referência de amplitude em banda passante é `G × Q/C_f`, com os valores conferidos. Exigir em cada trecho razão medida/referência **≥ 2/√5** (cerca de 0,8944 ou −0,97 dB). Esse é o ganho de um único passa-altas de 0,10 Hz a 0,20 Hz. A medição inclui os dois passa-baixas e o ADC. Se a resposta ficar abaixo do limite ou for inconclusiva, ajustar e medir novamente antes das sessões.

Registrar no diário cada tentativa do portão, com carga, capacitância medida, revisão do circuito, ganho, faixa lida, ruído, τ e corte ou resposta medida a 0,20 Hz, além do motivo da decisão. Os dados de portão caracterizam o instrumento e ficam fora do confirmatório.

## Aquisição e protocolo confirmatório

- Usar a **Bancada 68c0**. A placa do travesseiro fica no VIA-02 e na trilha B do EXP-05. A A434 fica na bancada de energia. Se a 68c0 estiver ocupada, com fila pendente que não pode ser esvaziada ou sem condições de preservação, interromper e avisar o autor. Na PR 2, confirmar por inspeção que o GPIO34 está livre.
- Usar sketch isolado em `firmware/bancada-piezo/`. Temporizador de **50 Hz**, com **M = 16** conversões consecutivas por disparo e uma média aritmética por amostra. Fixar o formato da média e identificar os limites de código antes de arredondá-la. A média reduz a componente aleatória do ruído. A redução real será medida. A linha de configuração informa GPIO, atenuação, 12 bits, taxa, M, versão e componentes instalados, inclusive ganho e a capacitância medida do disco. Serial USB a **115.200 baud**, com contador de disparo, `micros()`, média do ADC e indicador de saturação. Sem Wi-Fi, servidor ou token. Manter `sketch.ino` e `firmware/nucleo/` intactos.
- Marcar uma amostra de 50 Hz como saturada quando **qualquer** uma das 16 conversões brutas atingir **0 ou 4095**, inclusive se a média esconder o limite. Por janela, dividir amostras marcadas por amostras recebidas. Invalidar a janela com **mais de 1%**. Informar a fração de saturação de cada sessão. As regras de cobertura e lacuna também se aplicam.
- Coletor local com detecção de lacunas pelo contador, distinção entre volta de `micros()` e reinício e registro dos metadados. Guardar em `Dormio-TCC/dados-locais/exp-08/`, fora do Git. Na PR 2, testar em sintético os eventos de contador, tempo e saturação, o leitor e o portão. Injetar no teste uma senoide de 0,20 Hz por um passa-altas de 0,10 Hz e conferir a razão esperada de 0,8944. Fazer uma captura curta de cerca de 30 s para conferir cabeçalho e cadência. Apagar essa captura antes das sessões.
- O único participante é o autor, de dia, acordado e deitado em decúbito dorsal. Fazer primeiro **sob o lençol na altura do tórax** e depois **sob o travesseiro no ponto do produto**, com cama e posição marcadas. Em cada montagem, deixar o disco na mesma posição para o vazio, com a cama desocupada.

| Ordem | Sessão | Instrução |
| --- | --- | --- |
| 1 | 12a | Inspirar 2 s e expirar 3 s |
| 2 | 15a | Inspirar 2 s e expirar 2 s |
| 3 | 15b | Inspirar 2 s e expirar 2 s |
| 4 | 12b | Inspirar 2 s e expirar 3 s |
| 5 | Repouso | Respirar naturalmente e contar os ciclos de 01:00 a 02:00 |
| 6 | Vazio | Deixar cama e travesseiro desocupados, com o disco no lugar |

Cada sessão dura cinco minutos. Uma guiada ou um vazio interrompidos antes do fim deixam a montagem inconclusiva. Guiar com o cronômetro de outro celular. Cada montagem tem seu próprio vazio. O portão e a captura curta precedem as sessões. Congelar o commit da PR 2 com `CI ok` antes de coletar.

## Análise, decisão e alcance

Reusar o analisador do EXP-04. A adaptação é o leitor do novo formato, que fornece tempo, contagens ADC em escala comum e máscara de janelas inválidas. Conservar banda de **0,1 a 0,5 Hz**, dez janelas de 30 s, espectro, cálculo da margem na faixa do pico e decisão. A referência é a mediana de energia das janelas de vazio na faixa do pico. O falso positivo do vazio é avaliado contra as outras nove janelas. Cobertura **≥ 95%** e maior lacuna **≤ 100 ms** são exigidas por janela. [Analisador do EXP-04](../ml/exp04_acelerometro.py) · [Protocolo de bancada da trilha B](BANCADA-TRAVESSEIRO-EXP-05.md)

- Para passar, cada guiada precisa de **≥ 8/10** janelas válidas com pico a **±1 rpm** do alvo e margem **≥ 6 dB**. O vazio precisa de dez janelas válidas e **≤ 1/10** falso positivo. Uma montagem sem vazio válido fica inconclusiva.
- Relatar τ e corte ou resposta a 0,20 Hz no portão, saturação por sessão e a contagem de repouso ao lado do pico do mesmo minuto. Esses itens são descritivos.
- Se uma montagem passar, o disco naquela posição captou a frequência respiratória guiada acima da cama vazia pelo critério fixado. Duas reprovações válidas encerram o EXP-08. O alcance fica restrito ao disco de 27 mm, ao circuito medido e às duas montagens. O teste não mede estagiamento. Se o script precisar mudar após abrir os dados, parar e relatar. Uma mudança após ver os dados vira análise exploratória.
- Uma eventual demonstração com ResSleepNet só pode virar plano posterior se houver uma montagem aprovada, permissão dos autores do modelo e aprovação do autor do projeto. O título seria **Demonstração não validada**, offline, com o modelo congelado. A trilha C e a tela do app (ML-10) ficam fora do EXP-08.

## Lista de compras

Preços unitários exibidos nas ofertas consultadas em 07/12/2026, nas moedas publicadas. Frete, impostos e total entregue **NÃO CONFERIDOS**.

| Item | Qtde. e especificação | Oferta ou referência |
| --- | --- | --- |
| Disco passivo | 1 SK4461, 27 mm | R$ 0,90. [Smart Kits](https://www.smartkits.com.br/disco-piezoeletrico-27mm) |
| Amplificador | 1 MCP6002-I/P, DIP-8 | R$ 7,09. Alternativa sob encomenda a R$ 8,32. [Fornell](https://www.fornell.com.br/produtos/circuito-integrado-mcp6002i-p-dip8/) · [Auriomtec](https://auriomtec.com.br/produtos/55735) |
| Resistor de realimentação | 1 Vishay CRCW1206100MJPTAHR, 100 MΩ ±5%, 1206 | US$ 0,77 em fita cortada, anunciado pelo catálogo brasileiro da Mouser. [Mouser Brasil, linha do código exato](https://br.mouser.com/en/c/passive-components/resistors/?resistance=100%20MOhms) |
| Capacitor de realimentação | 1 TDK Epcos C4532C0G2E223JT, 22 nF ±5%, C0G | NC para preço unitário. [Gold News, oferta em kit](https://www.goldnewseletronica.com.br/componentes-eletronicos/capacitores/kit-com-20-pecas-capacitor-ceramico-smd-22k-250v-5-c4532c0g2e223jt-epcos-tdk-22nf-0-022uf-250v) |
| Proteção de entrada | 1 onsemi BAV199LT1G | NC para preço na página direta. [DigiKey Brasil](https://www.digikey.com.br/pt/products/detail/onsemi/BAV199LT1G/918322) |
| Resistores de referência e ganho | 1 de 154 Ω, 1 de 100 Ω, 1 de 10 kΩ, 1 de 30 kΩ, 1 de 68 kΩ e 1 de 150 kΩ, ±1%. Um jumper de 0 Ω | NC por valor. [TME Brasil, resistores](https://www.tme.com/br/pt/katalog/resistores-tht_29/) |
| Resistores de entrada e filtro | 1 de 47 kΩ e 2 de 33 kΩ, ±1% | NC por valor. [TME Brasil, resistores](https://www.tme.com/br/pt/katalog/resistores-tht_29/) |
| Capacitores de filtro | 2 de 1 µF de filme, ±5% | NC para a oferta no momento da consulta. [Ryndack, capacitores de filme](https://www.ryndackcomponentes.com.br/componentes-eletronicos/componentes-passivos/capacitores/capacitores-de-filme.html) |
| Capacitores de referência e alimentação | 1 de 10 µF e 2 de 100 nF | NC por valor. [TME Brasil, capacitores](https://www.tme.com/br/pt/katalog/capacitores_26/) |
| Placa para solda | 1 placa perfurada com ilhas isoladas, 5 × 7 cm | NC para preço na página consultada. [Smart Projects Brasil](https://www.smartprojectsbrasil.com.br/placa-fenolite-perfurada-5x7cm) |
| Cabo blindado | 1 trecho de até 20 cm de coaxial flexível RG174 | NC para o trecho avulso. [Referência RG174](https://www.qualwave.com/products/files/cables/RG174.pdf#page=1) · [RS Brasil, exemplo de cabo montado](https://br.rsdelivers.com/product/rs-pro/rs-pro-1-m-rg174-coaxial-coaxial-cable-50-%CF%89-black/2177784) |
| Base e tampa | 2 recortes de policarbonato compacto de 2 mm | NC para recortes. A chapa inteira de 1 × 2 m aparecia a R$ 259,00 como referência do material. [Loja do Poli](https://www.lojadopoli.com/policarbonato-compacto/cristalincolor/chapa-policarbonato-compacto-cristalincolor-2mm-1-0x2-0m) |
| Ressalto e fixação | Silicone isolante, anel de apoio, calços, batente, adesivo e alívio de tração | NC para as peças da cápsula. Usar recortes ou material de bancada e registrar o que foi instalado. [3M Brasil, exemplo de batente periférico](https://www.3m.com.br/3M/pt_BR/p/d/b5005035264/) |
| Carga de referência | 1 pacote nominal de 1 kg, com massa total conferida em balança | NC para preço na página consultada. [Pacote de 1 kg](https://www.paodeacucar.com/produto/102639/especial) |
| Bancada | ESP32 68c0, USB, balança, multímetro com capacitância e meios de medir a saída final. Para o portão senoidal, fonte de 0,20 Hz e capacitor de injeção, sugerido 1 nF C0G, com C medido | NC para compra de instrumentos. Usar os disponíveis e registrar os modelos e a faixa. [Hardware do projeto](HARDWARE.md) |

Como referência de mercado, a Newark Brasil exibia o filme TE LDT0-028K a US$ 6,86 por unidade, com estoque no Reino Unido. O filme fica fora da lista de compra do ensaio. [Oferta Newark Brasil](https://www.newark.com/pt-BR/te-connectivity/ldt0-028k/piezoelectric-sensor-voltage/dp/27AC7261)

Há resistor unitário de 100 MΩ ofertado para compra no Brasil. Se o componente ficar indisponível, **10 × 10 MΩ em série** somam os mesmos 100 MΩ nominais. Com elementos de ±5%, o pior caso da soma continua ±5%, pois todos podem desviar no mesmo sentido. Cada ilha intermediária cria um caminho adicional de fuga superficial e a distribuição de fuga muda em relação à peça única. Nesse caso, soldar e limpar a montagem e conferir o corte e o ruído pelo portão antes de congelar o circuito.

## Roteiro e entregas

1. **PR 1.** Integrar este documento, o diário e o backlog com merge automático condicionado ao `CI ok`. Parar para o autor comprar e montar.
2. **PR 2, depois do aviso de montagem.** Antes de gravar, identificar por USB a 68c0, confirmar porta, FQBN, versão de produção e fila vazia, e separar o binário de produção correto. Ler e guardar localmente tabela de partições, NVS e fila. Comparar o layout com `firmware/partitions.csv`. Gravar só o binário de aplicação em **0x10000**, sem erase global, bootloader ou tabela. Usar o caminho de inicialização de bancada que evita formatação da NVS. Fazer os testes, o portão e a captura curta. Conferir, byte a byte, NVS, tabela e fila antes de voltar a iniciar produção. Restaurar só a aplicação de produção em **0x10000**, confirmar versão e um envio **HTTP 200** identificado como **Bancada 68c0** e registrar no diário. O mesmo cuidado vale para voltar temporariamente ao sketch de bancada no dia das sessões. [Procedimento de preservação do EXP-05](BANCADA-TRAVESSEIRO-EXP-05.md#antes-de-gravar) · [Tabela de partições](../firmware/partitions.csv) · [esptool, apagamento por faixa](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/basic-commands.html#erasing-flash-before-write)
3. **PR 3, depois das sessões.** Registrar o resultado e a figura agregada com vírgula decimal, atualizar o diário, o backlog e a tabela **O que pode entrar no TCC**. Nenhum dado bruto entra no Git.
