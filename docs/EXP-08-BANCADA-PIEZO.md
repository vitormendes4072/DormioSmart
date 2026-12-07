# EXP-08 | Respiração com disco piezoelétrico na cama

Pré-registro aprovado em 07/12/2026 e revisado na #371 antes da compra e de qualquer coleta. A revisão separa a escolha mecânica de ganho da medição elétrica do corte, consolida a compra, fixa o assentamento por sessão e inclui a leitura descritiva de `Vmid`. Item L3. O teste avalia se um disco piezoelétrico de 27 mm e um ESP32 captam a respiração guiada de um participante acordado acima do sinal da cama vazia em alguma das duas montagens. O EXP-08 é independente da trilha B do EXP-05. O ensaio é de captação no ponto de uso e não mede equivalência à cinta, estagiamento ou diagnóstico.

## Evidência de referência

O EarlySense usou um piezo sob o colchão. Na comparação de 2.162 pontos com contagem de um minuto pela cinta torácica RIP, o artigo relata 94,2% de detecção e 4,7% de erro relativo absoluto. Outro estudo dispôs sensores piezocerâmicos sob um colchão de látex e comparou a frequência respiratória em dez conjuntos de resultados com um oxímetro de dedo simultâneo. São precedentes para testar a modalidade. O desempenho do disco genérico de 27 mm nestas duas montagens é **NÃO CONFERIDO**. [EarlySense, métodos e resultados](https://pmc.ncbi.nlm.nih.gov/articles/PMC5337599/) · [Colchão piezocerâmico, seção 5](https://www.mdpi.com/1424-8220/19/18/3843#sec5-sensors-19-03843)

O EXP-07 obteve κ agregado de 0,4342 com cintas na PSG-Audio. Esse número contextualiza a modalidade de entrada do modelo. A medida do EXP-08 é a frequência guiada em bancada. O filme PVDF fica fora do confirmatório. Para referência, a ficha do TE LDT0-028K traz cerca de 480 pF no ensaio elétrico. No disco, registrar o risco de deriva térmica lenta e a presença ou ausência de deriva no repouso, em caráter descritivo. [EXP-07](EXP-07-QUALIDADE-DO-SINAL.md#execução-da-emenda-1--psg-audio) · [Ficha LDT0-028K, experimento 3](https://media.digikey.com/pdf/Data%20Sheets/Measurement%20Specialties%20PDFs/LDT0-028K.pdf#page=3) · [Manual técnico de filme piezoelétrico](https://www.elotek.com/wp-content/uploads/piezo_tech_manual.pdf)

O TE LDT0-028K aparecia a US$ 6,86 por unidade com estoque no Reino Unido. Esta cotação do filme é referência de mercado fora dos dois pedidos do ensaio. [Oferta Newark Brasil](https://www.newark.com/pt-BR/te-connectivity/ldt0-028k/piezoelectric-sensor-voltage/dp/27AC7261)

## Circuito e conta do corte

A capacitância do disco Smart Kits SK4461 é **NÃO CONFERIDA**. Se houver multímetro com capacitância, medir o exemplar desconectado para descrição e registrar instrumento, faixa, frequência de teste se declarada e leitura em nF. Sem essa medição, o valor do exemplar permanece NC. A ficha do Murata 7BB-27-4 dá **20 nF ±30% a 1 kHz** para outro disco de 27 mm. Esse valor ilustra o problema do modo de tensão. Para `f_c = 1/(2πRC) ≤ 0,1 Hz`, seriam necessários pelo menos 79,6 MΩ a 20 nF ou 113,7 MΩ a 14 nF. [Disco SK4461](https://www.smartkits.com.br/disco-piezoeletrico-27mm) · [Catálogo Murata, p. 18 impressa](https://www.mouser.com/datasheet/2/281/p37e-737754.pdf#page=20)

Usar um **MCP6002-I/P** dual CMOS em 3,3 V, com entrada e saída rail-to-rail. A folha informa corrente de polarização típica de ±1 pA nas condições de tabela a 25 °C. É um valor típico. Conferir em bancada a fuga efetiva do conjunto, inclusive diodos, solda e umidade. [Microchip, características elétricas](https://ww1.microchip.com/downloads/en/devicedoc/mcp6001-1r-1u-2-4-1-mhz-low-power-op-amp-ds20001733l.pdf#page=3) · [Microchip, ficha do componente](https://www.microchip.com/en-us/product/MCP6002)

- **Referência.** Divisor de 154 Ω do 3,3 V ao nó `Vmid` e de 100 Ω do nó ao GND, com resistores de ±1% e pelo menos 1/8 W, 10 µF e 100 nF em paralelo ao resistor inferior. O nominal é 1,30 V, com consumo de cerca de 13 mA e impedância de Thévenin de 60,6 Ω, baixa frente ao resistor de ganho de 10 kΩ. Esse divisor é exclusivo da bancada alimentada por USB. O consumo de cerca de 13 mA inviabiliza seu uso no produto a bateria. Em baixa frequência, a componente do 3,3 V aparece em `Vmid` com fator nominal de `100/254 ≈ 0,39`. Como o ADC lê contra GND, registrar também `Vmid` no GPIO36 (ADC1), com 16 conversões por amostra no mesmo disparo de 50 Hz, para ajudar a localizar deriva da alimentação. Essa série é descritiva e não entra no critério. [Espressif, mapa do ADC1](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/peripherals/gpio.html) Usar 100 nF de desacoplamento junto ao CI. `Vmid` é o retorno do disco, a referência de U1A e o ponto inferior do ganho de U1B.
- **Proteção e carga.** Centro do cabo do disco passa por 47 kΩ até o nó inversor de U1A. Usar BAV199LT1G com os dois terminais externos da série unidos a `Vmid` e o nó comum dos diodos na entrada protegida, formando uma limitação antiparalela. A entrada não inversora recebe `Vmid`. Na realimentação de U1A, usar `100 MΩ ∥ 22 nF`, ambos ±5%, com capacitor de filme ou C0G. Soldar o SOT-23 em adaptador SOT-23 para DIP de passo 0,95 mm no lado SMD. Unir os pinos 1 e 2 a `Vmid` e ligar o pino 3 ao nó protegido. A folha especifica no máximo 5 nA por diodo a 70 V reversos e 25 °C. A fuga efetiva com tensão quase nula, nesta montagem, é NC. Para uma corrente líquida de fuga `I_fuga`, o desvio em U1A é `|ΔV| ≈ I_fuga × 100 MΩ`. Por exemplo, 10 pA dão 1 mV, 1 nA dá 100 mV e 5 nA dariam 500 mV. O estágio seguinte amplifica esse desvio por G. Conferir o offset em bancada com o adaptador limpo e o disco montado. [Folha onsemi BAV199LT1G](https://www.onsemi.com/download/data-sheet/pdf/bav199lt1-d.pdf) · [Modo carga, manual do fabricante](https://media.digikey.com/pdf/Data%20Sheets/Measurement%20Specialties%20PDFs/Piezo%20Film%20Lab%20Amplifier.pdf#page=2)
- **Ganho em DC e antialiasing.** U1A alimenta um RC de 33 kΩ em série e 1 µF a GND na entrada não inversora de U1B. U1B é não inversor, com `Rg = 10 kΩ` para `Vmid` e `Rf2 = 0 Ω, 30 kΩ, 68 kΩ ou 150 kΩ` da saída à entrada inversora. Os ganhos nominais são 1, 4, 7,8 e 16. A saída de U1B alimenta o segundo RC de 33 kΩ em série e 1 µF a GND, junto ao GPIO34. Cada RC tem polo nominal em 4,82 Hz. Os dois estágios são acoplados em DC, com os RCs separados pelo amplificador. O segundo estágio preserva a referência e não acrescenta um passa-altas.
- **ADC.** Alvo GPIO34 do ADC1, ESP32 clássico, 12 bits e maior atenuação, rotulada 11 dB na API Arduino consultada. A tabela Arduino dá 0,15 a 3,10 V. Para dimensionar o circuito, usar o intervalo efetivo calibrado de **0,15 a 2,45 V** publicado pela Espressif. O centro é 1,30 V. Na PR 2, confirmar que GPIO34, GPIO36 e GPIO25 estão livres fisicamente na 68c0 e conferir o nome da constante de atenuação na toolchain. O passo local em mV e o ruído no ADC montado são **NÃO CONFERIDOS**. [API Arduino-ESP32](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/adc.html) · [Espressif, faixa efetiva calibrada e capacitor de entrada](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/schematic-checklist.html)

```text
Disco, malha em Vmid
  sinal ← 1 nF ← GPIO25 / DAC (só no portão elétrico)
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

Soldar o circuito em **placa perfurada limpa e seca**, com percurso curto e ilhas isoladas no nó de alta impedância. Limpar o fluxo após soldar. A protoboard serve para conferir ligações. O portão e as sessões usam a placa soldada. Usar cabo blindado de até 20 cm entre disco e primeiro estágio, com alívio de tração nas duas pontas. Ligar um condutor ao sinal e a malha ao retorno `Vmid`. Se o cabo tiver vias extras, isolar as não usadas. Imobilizar o cabo junto à cápsula. O movimento do cabo pode gerar carga triboelétrica na banda da respiração. A carcaça da eletrônica fica fora do ponto de carga.

## Escolha cega do ganho e portão elétrico

1. Escolher o ganho na cápsula montada, sobre apoio rígido e com cama vazia. Usar qualquer objeto com massa adicional total de **1,00 kg ± 0,02 kg**, conferida em balança com a interface móvel que apoia o objeto na tampa. Manter a pré-carga, a posição do ressalto e a mesma carga em todas as medições.
2. Registrar três degraus por ganho ensaiado. Registrar pelo menos 5 s de linha de base, aplicar a carga rapidamente sem impacto e mantê-la imóvel por pelo menos 25 s. Medir no GPIO34 depois de U1A, U1B e dos dois RCs, com o mesmo ADC e a mesma média da coleta. Cada degrau precisa de excursão de pelo menos **32 LSB**, saída entre **0,35 e 2,25 V** e ausência de códigos de saturação. A faixa deixa 0,20 V de margem em cada extremo do intervalo efetivo. 32 LSB são cerca de 19 mV na aproximação de 0,6 mV/LSB. Registrar também o ruído em repouso.
3. Fixar o maior ganho da lista que satisfizer essas condições nos três degraus. Registrar os resistores, o ganho e a montagem antes de qualquer captura com o autor deitado. Usar esse ganho nas duas posições. Se nenhum ganho servir, ajustar o circuito e repetir os degraus antes das sessões. Em caráter descritivo, ajustar `y(t) = b + A exp(−t/τ)` entre 0,25 s e 15 s se um único exponencial for identificável. O silicone pode continuar cedendo sob carga e aumentar o τ aparente. Reportar o ajuste e o resíduo ou indicar que τ ficou inconclusivo.
4. Com o ganho fixo, usar sempre a injeção elétrica para decidir o corte. A própria 68c0 fornece a senoide pelo **DAC de 8 bits do GPIO25**. O núcleo Arduino-ESP32 **3.3.12** declara `bool dacWrite(uint8_t pin, uint8_t value)`. Usar o mesmo centro e amplitude em códigos DAC nas duas frequências, com amplitude nominal próxima a 1 V de pico. Conectar o GPIO25 por um capacitor **C0G de 1 nF** ao lado do sensor da entrada de 47 kΩ, mantendo o disco e o cabo ligados. O capacitor bloqueia DC e a placa fornece o GND comum. Com 1 V de pico, `Q = C_inj × V = 1 nC` e `Q/C_f ≈ 45,5 mV`, ou cerca de `45,5 mV × G` na banda passante. A amplitude real é NC. Desconectar a injeção e desabilitar o DAC ao terminar o portão. [Espressif, DAC do ESP32](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/peripherals/dac.html) · [Cabeçalho da versão 3.3.12](https://raw.githubusercontent.com/espressif/arduino-esp32/3.3.12/cores/esp32/esp32-hal-dac.h#L15-L19)
5. Fazer três pares de registros, cada par com 0,20 Hz seguido de 1,0 Hz. Após selecionar cada frequência, descartar os primeiros 30 s e registrar um trecho de 60 s no GPIO34. Estimar a amplitude de pico na frequência comandada pelo ajuste de seno, cosseno e nível DC pelos tempos das amostras. Exigir **`A(0,20)/A(1,0) ≥ 0,9359` em cada um dos três pares**, com resposta mensurável e sem saturação nos dois trechos. Registro inválido ou inconclusivo é documentado e repetido antes de decidir. Se um par válido ficar abaixo do limite, ajustar o circuito e repetir o portão antes das sessões. Se a revisão do circuito afetar o ganho, repetir também sua seleção pelo degrau.

### Derivação do limite elétrico

Em frequência `f`, o módulo da cadeia nominal é proporcional a `[f / √(f² + f_H²)] × ∏ᵢ[1 / √(1 + (f/f_Li)²)]`, onde `f_H` é o corte do passa-altas e `f_Li` são os cortes dos dois passa-baixas. A razão resulta da divisão desse módulo em 0,20 Hz pelo módulo em 1,0 Hz. A amplitude de comando, `C_inj/C_f` e G cancelam nessa razão enquanto a cadeia operar linearmente. O divisor também incorpora a atenuação dos passa-baixas na referência de 1,0 Hz.

Com `f_H = 0,10 Hz` e `f_L1 = f_L2 = 4,8229 Hz`, a razão calculada é **0,935924**. Para `f_H = 0,0723 Hz` e os mesmos passa-baixas, é **0,9817**. Com os dois resistores de filtro em ±1% e os dois capacitores em ±5%, cada `f_Li` pode ficar entre 4,5477 e 5,1280 Hz. Para `f_H = 0,10 Hz`, a faixa da razão vai de **0,93165 a 0,94053**, de −0,00427 a +0,00461 frente ao nominal. O corte de decisão continua fixado em **0,9359** para a cadeia nominal. Perto do limiar, a tolerância dos passa-baixas limita a inferência sobre o polo individual.

Registrar cada tentativa no diário com carga, componentes, ganho, faixa, ruído, amplitude de cada trecho, razão de cada par e decisão. Se houver estimativa descritiva de τ ou medida de capacitância do disco, registrá-la também. Os registros do portão caracterizam o instrumento e ficam fora do confirmatório.

## Aquisição e protocolo confirmatório

- Usar a **Bancada 68c0**. A placa do travesseiro fica no VIA-02 e na trilha B do EXP-05. A A434 fica na bancada de energia. Se a 68c0 estiver ocupada, com fila pendente que não pode ser esvaziada ou sem condições de preservação, interromper e avisar o autor. Na PR 2, confirmar por inspeção que os GPIO34, GPIO36 e GPIO25 estão livres.
- Usar sketch isolado em `firmware/bancada-piezo/`. Temporizador de **50 Hz**, com **M = 16** conversões consecutivas por disparo e uma média aritmética por amostra. Fixar o formato da média e identificar os limites de código antes de arredondá-la. A média reduz a componente aleatória do ruído. A redução real será medida. A linha de configuração informa GPIOs, atenuação, 12 bits, taxa, M, versão, componentes e ganho. Se medida, também inclui a capacitância do disco. Serial USB a **115.200 baud**, com contador de disparo, `micros()`, média do GPIO34, indicador de saturação e média descritiva do GPIO36. Sem Wi-Fi, servidor ou token. Manter `sketch.ino` e `firmware/nucleo/` intactos.
- Marcar uma amostra de 50 Hz como saturada quando **qualquer** uma das 16 conversões brutas atingir **0 ou 4095**, inclusive se a média esconder o limite. Por janela, dividir amostras marcadas por amostras recebidas. Invalidar a janela com **mais de 1%**. Informar a fração de saturação de cada sessão. As regras de cobertura e lacuna também se aplicam. Mudança de postura que exceder o limite de saturação invalida a janela pela mesma regra.
- Coletor local com detecção de lacunas pelo contador, distinção entre volta de `micros()` e reinício e registro dos metadados. Guardar em `Dormio-TCC/dados-locais/exp-08/`, fora do Git. Na PR 2, testar em sintético os eventos de contador, tempo e saturação, o leitor e o portão. No teste sintético, injetar as senoides de 0,20 e 1,0 Hz pelo passa-altas de 0,10 Hz e pelos dois passa-baixas nominais de 4,8229 Hz. Conferir a razão esperada de cerca de 0,9359. Fazer uma captura curta de cerca de 30 s para conferir cabeçalho e cadência. Apagar essa captura antes das sessões.
- O único participante é o autor, de dia, acordado e deitado em decúbito dorsal. Fazer primeiro **sob o lençol na altura do tórax** e depois **sob o travesseiro no ponto do produto**, com cama e posição marcadas. Em cada montagem, deixar o disco na mesma posição para o vazio, com a cama desocupada.

| Ordem | Sessão | Instrução |
| --- | --- | --- |
| 1 | 12a | Inspirar 2 s e expirar 3 s |
| 2 | 15a | Inspirar 2 s e expirar 2 s |
| 3 | 15b | Inspirar 2 s e expirar 2 s |
| 4 | 12b | Inspirar 2 s e expirar 3 s |
| 5 | Repouso | Respirar naturalmente e contar os ciclos de 01:00 a 02:00 |
| 6 | Vazio | Deixar cama e travesseiro desocupados, com o disco no lugar |

Antes de cada guiada e do repouso, deitar na posição marcada e aguardar pelo menos **30 s** (cerca de 14 τ nominais) para a saída assentar. No vazio, aguardar os mesmos 30 s depois de sair da cama. O autor marca o início no coletor. A análise usa exatamente **300 s** a partir dessa marca. Uma guiada ou um vazio interrompidos antes do fim deixam a montagem inconclusiva. Guiar com o cronômetro de outro celular. Cada montagem tem seu próprio vazio. O portão e a captura curta precedem as sessões. Congelar o commit da PR 2 com `CI ok` antes de coletar.

## Análise, decisão e alcance

Reusar o analisador do EXP-04. A adaptação é o leitor do novo formato, que fornece tempo, contagens ADC em escala comum e máscara de janelas inválidas. Conservar banda de **0,1 a 0,5 Hz**, dez janelas de 30 s, espectro, cálculo da margem na faixa do pico e decisão. A referência é a mediana de energia das janelas de vazio na faixa do pico. O falso positivo do vazio é avaliado contra as outras nove janelas. Cobertura **≥ 95%** e maior lacuna **≤ 100 ms** são exigidas por janela. [Analisador do EXP-04](../ml/exp04_acelerometro.py) · [Protocolo de bancada da trilha B](BANCADA-TRAVESSEIRO-EXP-05.md)

- Para passar, cada guiada precisa de **≥ 8/10** janelas válidas com pico a **±1 rpm** do alvo e margem **≥ 6 dB**. O vazio precisa de dez janelas válidas e **≤ 1/10** falso positivo. Uma montagem sem vazio válido fica inconclusiva.
- Relatar as três razões do portão elétrico, o τ descritivo do degrau quando estimável, a saturação por sessão e a contagem de repouso ao lado do pico do mesmo minuto. Relatar a deriva de `Vmid` ao lado da série do sensor em caráter descritivo, fora do critério.
- Se uma montagem passar, o disco naquela posição captou a frequência respiratória guiada acima da cama vazia pelo critério fixado. Duas reprovações válidas encerram o EXP-08. O alcance fica restrito ao disco de 27 mm, ao circuito medido e às duas montagens. O teste não mede estagiamento. Se o script precisar mudar após abrir os dados, parar e relatar. Uma mudança após ver os dados vira análise exploratória.
- Uma eventual demonstração com ResSleepNet só pode virar plano posterior se houver uma montagem aprovada, permissão dos autores do modelo e aprovação do autor do projeto. O título seria **Demonstração não validada**, offline, com o modelo congelado. A trilha C e a tela do app (ML-10) ficam fora do EXP-08.

## Lista de compras

Dois pedidos, na Smart Kits e na Mouser Brasil. Valores unitários exibidos nas ofertas consultadas em 07/12/2026. **NC** significa não conferido. Subtotais somam os preços publicados e deixam pendentes as linhas NC.

| Loja | Item e quantidade | Preço unitário ou referência |
| --- | --- | --- |
| Smart Kits | 1 disco passivo SK4461 de 27 mm | R$ 0,90. [Disco](https://www.smartkits.com.br/disco-piezoeletrico-27mm) |
| Smart Kits | 1 placa perfurada SK1174 com ilhas isoladas | R$ 1,45 na oferta da página direta. [Placa](https://www.smartkits.com.br/placa-fenolite-perfurada-5x7cm) |
| Smart Kits | 1 m de cabo manga flexível blindado SK4002. Instalar até 20 cm | R$ 7,90 por metro. [Cabo](https://www.smartkits.com.br/cabo-manga-4-vias-26-awg-blindagem-trancada-metro) |
| Mouser Brasil | 1 MCP6002-I/P, DIP-8 | NC para preço unitário. [Amplificador](https://br.mouser.com/pt/ProductDetail/Microchip-Technology/MCP6002-I-P?qs=Ux5rHyN1IXStLRM979v6Rg%3D%3D) |
| Mouser Brasil | 1 Vishay CRCW1206100MJPTAHR, 100 MΩ ±5%, 1206. Soldar sobre ilhas individuais | US$ 0,77 em fita cortada na consulta do pré-registro. [Resistor](https://br.mouser.com/en/c/passive-components/resistors/?resistance=100%20MOhms) |
| Mouser Brasil | 1 TDK FA26NP02E223JNU06, 22 nF ±5% C0G/NP0, com terminais radiais. Mesmos valor e tolerância da opção 1812 | US$ 1,49. [Capacitor de realimentação](https://br.mouser.com/en/c/passive-components/capacitors/ceramic-capacitors/?packaging=Ammo+Pack&pg=4) |
| Mouser Brasil | 1 onsemi BAV199LT1G SOT-23 e 1 adaptador SchmartBoard 204-0003-01 SOT-23 para DIP, passo de 0,95 mm no lado SMD | NC para preço no pedido brasileiro. [Diodo](https://br.mouser.com/en/ProductDetail/onsemi/BAV199LT1G) · [Adaptador](https://www.mouser.com/en/ProductDetail/SchmartBoard/204-0003-01?qs=Nxfnlnd%252BiAeG8kXWWM8atw%3D%3D) |
| Mouser Brasil | Resistores ±1% de 154 Ω, 100 Ω, 10 kΩ, 30 kΩ, 68 kΩ, 150 kΩ e 47 kΩ, um de cada, mais dois de 33 kΩ e um jumper | NC por valor. [Resistores](https://br.mouser.com/pt/c/passive-components/resistors/through-hole-resistors/) |
| Mouser Brasil | 2 KEMET MMK5105J63J04L16.5TA18, 1 µF de filme ±5%, radiais com passo de 5 mm | US$ 1,24 cada. [Capacitores de filtro](https://br.mouser.com/en/c/passive-components/capacitors/film-capacitors/?packaging=Ammo+Pack&pg=2&termination+style=Radial) |
| Mouser Brasil | 1 de 10 µF, 2 de 100 nF e 1 de 1 nF C0G para injeção | NC por valor. [Capacitores](https://br.mouser.com/pt/c/passive-components/capacitors/) |
| Material de bancada | Dois recortes de policarbonato compacto de 2 mm para base e tampa. Silicone isolante, anel de apoio, calços, batente, adesivo e alívio de tração | Usar material de bancada ou reaproveitar recortes. Disponibilidade local e preço dos recortes NC. |
| Material de bancada | Objeto de 1,00 kg ± 0,02 kg com massa conferida em balança, ESP32 68c0 e cabo USB | Usar os disponíveis. Multímetro com capacitância opcional, para descrever o disco. [Hardware do projeto](HARDWARE.md) |

| Pedido | Subtotal publicado e frete | Prazo publicado |
| --- | --- | --- |
| Smart Kits | **R$ 10,25** em peças. Total entregue e frete NC, dependem do CEP | Postagem no mesmo dia para pedidos confirmados até 11 h e no próximo dia útil após 11 h. Trânsito até o endereço NC. [Política de frete](https://www.smartkits.com.br/politica-de-fretes-e-envio) |
| Mouser Brasil | **US$ 4,74** em linhas precificadas. **US$ 39,74** somando o frete fixo publicado de US$ 35, sujeito a restrições. Sem pedido mínimo geral. Saldo das linhas NC, tributos e total entregue NC | A página anuncia despacho no mesmo dia para itens disponíveis. Prazo de trânsito ao endereço, desembaraço e disponibilidade final do carrinho NC. [Condições publicadas para o Brasil](https://br.mouser.com/en/localoffice-br/) |

Confirmar as linhas NC, o custo entregue e a previsão por CEP antes de decidir se a compra cabe no cronograma. Se o resistor unitário faltar, **10 × 10 MΩ em série** preservam os 100 MΩ nominais e o pior caso de ±5% se todas as peças tiverem essa tolerância. As ilhas intermediárias acrescentam caminhos de fuga superficial. Limpar a montagem e repetir o portão elétrico antes de congelar o circuito.

## Roteiro e entregas

1. **PR 1.** Integrar este documento, o diário e o backlog com merge automático condicionado ao `CI ok`. Parar para o autor comprar e montar.
2. **PR 2, depois do aviso de montagem.** Antes de gravar, identificar por USB a 68c0, confirmar porta, FQBN, versão de produção e fila vazia, e separar o binário de produção correto. Ler e guardar localmente tabela de partições, NVS e fila. Comparar o layout com `firmware/partitions.csv`. Gravar só o binário de aplicação em **0x10000**, sem erase global, bootloader ou tabela. Usar o caminho de inicialização de bancada que evita formatação da NVS. Fazer os testes, o portão e a captura curta. Conferir, byte a byte, NVS, tabela e fila antes de voltar a iniciar produção. Restaurar só a aplicação de produção em **0x10000**, confirmar versão e um envio **HTTP 200** identificado como **Bancada 68c0** e registrar no diário. O mesmo cuidado vale para voltar temporariamente ao sketch de bancada no dia das sessões. [Procedimento de preservação do EXP-05](BANCADA-TRAVESSEIRO-EXP-05.md#antes-de-gravar) · [Tabela de partições](../firmware/partitions.csv) · [esptool, apagamento por faixa](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/basic-commands.html#erasing-flash-before-write)
3. **PR 3, depois das sessões.** Registrar o resultado e a figura agregada com vírgula decimal, atualizar o diário, o backlog e a tabela **O que pode entrar no TCC**. Nenhum dado bruto entra no Git.
