# CALC-05, parte 1 | Estimativa por simulação térmica

O [RD-12](REQUISITOS-DISPOSITIVO.md#3-aquecimento) limita a **1 °C** a elevação atribuível ao dispositivo na face após 8 h. Calcular **ΔT atribuível = (face − controle) ligado − (face − controle) na linha de base**, com o aparelho desligado, a mesma carga térmica e os mesmos dois pontos. O estado permanece **Proposto · a medir**. Este relatório dimensiona a medição com dois termopares, parte 2 do CALC-05.

## Cenário de referência e dados em faixa

| Entrada | Valor usado e faixa de sensibilidade | Procedência |
|---|---|---|
| Travesseiro | Bloco de 70 × 50 cm, com espessura comprimida uniforme de 10 cm. Exploração de 55–75 × 40–55 cm e espessura comprimida de 6–14 cm. | Dimensões de produto **NÃO CONFERIDAS**. A classe de fronha 50 × 70 cm e a faixa de altura livre de 12–17 cm são referências comerciais. A faixa comprimida é de projeto. [Duoflex Fresh](https://www.duoflex.com.br/travesseiros/travesseiro-fresh/) · [Catálogo Duoflex](https://www.duoflex.com.br/arquivos/catalogo-duoflex-2025-1754930477.pdf#page=13) |
| Posição | Caixa da placa e sensor empilhados. Topo do mais alto a 12 mm da face, varrendo 4–25 mm. Caixa da bateria afastada 35 mm da placa, varrendo 15–60 mm entre paredes em planta. Centro sob a cabeça e borda lateral simulados. | Posição, orientação, folga e comprimento de cabo no protótipo **NÃO CONFERIDOS**. A hipótese é de cabo flexível e contribuição térmica desprezível. |
| Cases | ESP32 de 57,5 × 30,3 × 17,5 mm, sensor de 28,5 × 24,0 × 15,5 mm e case provisório da bateria de 83 × 26 × 24 mm. Parede de 1,6 mm e folga equivalente de ar de 1 mm perto das placas. | Dimensões externas dos dois primeiros cases fornecidas pelo autor a partir dos modelos. Dimensões do case da bateria, parede real, preenchimento e folga **NÃO CONFERIDOS**. |
| Cabeça | Contato elíptico de 19 × 16 cm, varrendo 14 × 11 a 23 × 20 cm. Reservatório a 37 °C. Resistências superficiais em série de tecido, cabelo e interface de 0,020, 0,030 e 0,020 m²·K/W. Cabelo e interface varridos separadamente de 0,002 a 0,18 m²·K/W. | 37 °C representa a temperatura interna em repouso. Área e resistências reais **NÃO CONFERIDAS**. Os valores centrais de resistência definem um cenário exploratório. O estudo de Lasisi mediu trocas no ar com perucas, em túnel de vento. A interface cabelo/travesseiro comprimida carece de medida aplicável. [Temperatura interna](https://pmc.ncbi.nlm.nih.gov/articles/PMC8535559/) · [Propriedades de tecidos, IT’IS](https://itis.swiss/virtual-population/tissue-properties/database/database-summary) · [Ensaios de cabelo, Lasisi et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC10268308/) |
| Apoio e cobertura | Resistência do apoio de 0,30 m²·K/W. Para coberto, acrescentar 0,45 m²·K/W na parte livre da face superior. | Valores exploratórios **NÃO CONFERIDOS**. A cobertura, o colchão e o tecido da capa reais dependem dos dados do ensaio. |
| Ar externo | Quarto a 20, 25 ou 30 °C. Coeficientes fixados por rodada, 2,6 W/(m²·K) nas laterais e 3,5 W/(m²·K) na face superior. Faixas exploratórias 1–5 e 1–6 W/(m²·K). | Ordem de grandeza das correlações de placas verticais e horizontais com ar parado. O comprimento característico é a altura nas laterais e a área dividida pelo perímetro na face superior. A faixa inclui desvio da aproximação por placa, principalmente para pequenas diferenças de temperatura. [Handbook, tabela 2.1.2](https://ndl.ethernet.edu.et/bitstream/123456789/24990/1/290.pdf#page=47) · [NIST](https://www.nist.gov/publications/thermophysical-properties-fluids) |

### Propriedades

Condutividades em W/(m·K), massas específicas em kg/m³ e calores específicos em J/(kg·K). Os valores de literatura representam amostras de referência. O preenchimento, o plástico, a célula e a geometria reais do protótipo seguem em faixa até a identificação ou medição.

| Material | Propriedades e uso |
|---|---|
| Espuma flexível de PU | Cenário exploratório com k = 0,040, ρ = 45 e calor específico = 1 400. Faixa de enchimento de 0,030–0,060, 27–75 e 1 100–1 720, respectivamente. Os extremos são cenários de engenharia para o tornado, **NÃO CONFERIDOS** para o travesseiro. Compilação de PU com 1 400 para a matriz e estudos de espuma de célula aberta com k e ρ variáveis por formulação. [PU, tabela 1.4](https://users.abo.fi/rzevenho/tkk-eny-19.pdf#page=12) · [PU de célula aberta, tabela 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC7763016/) |
| Viscoelástico de PU | As fontes de PU viscoelástico sustentam tratar o material como espuma de célula aberta e separar k efetivo de propriedades da matriz. Propriedades específicas da formulação e da compressão deste travesseiro **NÃO CONFERIDAS**. Cobertas pela varredura de enchimento. [EP3840612B1, modelo e ensaio](https://data.epo.org/publication-server/rest/v1.0/publication-dates/20220921/patents/EP3840612NWB1/document.pdf#page=21) |
| Fibra de poliéster | Mantas de PET de literatura dão k próximo de 0,044 para a amostra de menor densidade estudada. O preenchimento solto e comprimido do produto **NÃO CONFERIDO** entra na faixa de enchimento. A massa específica aparente depende da fração de fibra. O calor específico do PET sólido e o do ar podem ser combinados pela capacidade térmica volumétrica das duas frações quando a fração de fibra estiver disponível. [Mantas PET, seção 3.2](https://www.mdpi.com/2073-4360/13/18/3090) · [Capacidade térmica do PET, UL FSRI](https://materials.fsri.org/materialdetail/polyethylene-terephthalate-pet) |
| Ar parado | Usados 0,026, 1,18 e 1 006, arredondados para ar próximo a 25 °C e pressão atmosférica. Condutividade efetiva sem circulação dentro das pequenas folgas. [Propriedades de fluidos, NIST](https://www.nist.gov/publications/thermophysical-properties-fluids) |
| PLA e PETG | PLA 0,11 / 1 240 / 1 590. PETG 0,21 / 1 270 / 1 300. Resistência normal de parede a partir da espessura dividida por k. A impressão real pode alterar os valores. [Schilperoort et al., tabela 1](https://pure.tudelft.nl/ws/portalfiles/portal/189429507/gi-13-85-2024.pdf#page=5) · [Influência do preenchimento, tabelas 2–5](https://www.mdpi.com/1996-1944/18/17/3950) |
| Placa FR-4 e cobre | FR-4 de referência com 0,30, 1 900 e 1 369. Condutividade equivalente no plano combinando ar e um plano efetivo de placa com 4,5 W/(m·K), hipótese de engenharia **NÃO CONFERIDA** para o cobre da DevKit. A capacidade do volume equivalente pondera a placa, o plástico e o ar. A média do volume aquecido aproxima a temperatura da placa. [FR-4, tabela de materiais](https://www.mdpi.com/1996-1073/19/18/4350) · [Modelo de placa equivalente em FR-4 com cobre](https://bdml.stanford.edu/uploads/Main/MedicalRoboticsPublications/BurkhardThesis.pdf#page=52) |
| LFP 18650 | Drake et al. mediram **uma LFP 18650 e uma LFP 26650**. Para a 18650, \(k_r=0,20\pm0,01\), \(k_z=30,4\pm1,5\), \(c_p=1720\pm86\) e ρ = 2 362. No modelo, a massa nominal de 40 g do estudo de energia e o volume discretizado determinam ρ. Testaram-se \(k_r=0,10–0,35\), \(k_z=15–45\), \(c_p=1400–2000\) e 35–45 g, faixas exploratórias que incluem variação entre células. Propriedades e massa desta unidade Rontek **NÃO CONFERIDAS**. [Drake et al., §§2 e 4.2, tabela 1](https://mentis.uta.edu/dashboard/file/download/id/140499#page=6) · [Estudo de energia](ESTUDO-ENERGIA.md) |

## Cálculo

Integração por Euler implícito com matriz esparsa. Cada volume armazena \(\rho c_p V\). A condutância pela face é dada pela área dividida pela soma das resistências das meias células e da interface. Para a célula cilíndrica, a condutividade na direção axial difere das radiais. O calor gerado no sensor, na placa e na célula é repartido por volume. As paredes dos cases entram nas interfaces, com folga de ar equivalente e capacidade concentrada no volume das placas. A bateria está em um compartimento com ar parado, com capacidade da parede desprezada.

No modelo da cabeça, a condição de Robin liga a área de contato a um reservatório interno de 37 °C pela resistência de tecido, cabelo e interface. A face livre perde calor por convecção. Sob a cabeça, o mesmo ponto térmico de superfície recebe o fluxo da cabeça e das fontes. O modelo pressupõe uma linha de base estabilizada antes da energização. A solução com fonte e a solução de fundo são somadas por linearidade, com geometria, h e propriedades fixas. A comparação de bancada depende de registrar a linha de base e de reproduzir a carga térmica da cabeça.

A cada ciclo de 600 s, a potência de repouso é reduzida pela energia dos pulsos já contada na média de 9, 31, 45 ou 50,1 mW. O perfil de referência é de 0,33 W por 2 s, média de 1,10 mW. O pior perfil é de 0,79 W por 8 s, média de 10,53 mW, e fica fora da série de 9 mW. Para os dois perfis, modelam-se as perdas na célula a partir do caso de 4,5 mW por \(I^2R\) no pico de 300 mA. No perfil de referência, a perda é reescalada pelo quadrado da razão das potências dos dois pulsos, com tensão e resistência interna fixas. A divisão de repouso usa 1,65 mW para o sensor (500 µA × 3,3 V) e uma contribuição \(I^2R\) da célula arredondada a 0,005 mW. O passo termina em cada transição. [Estudo de energia, §7](ESTUDO-ENERGIA.md#7-aquecimento) · [Cálculos do TCC, §Z.4.2](CALCULOS-TCC.md)

O controle é buscado na face de contato, na mesma cota de superfície dos dois termopares e com margem de 5 mm em relação ao contorno da elipse. A distância planar é medida da parede projetada mais próxima, considerando as duas caixas e o sensor. À resolução de amostragem de 1 mm, o afastamento informado é o menor candidato além de todos os pontos da área de busca que chegam a 0,05 °C de contribuição do dispositivo no ciclo final. Se essa distância não couber, o cenário fica sem controle adequado para estimar o ΔT atribuível. Na borda, o ponto quente pode ficar fora da área de contato, e o valor bruto inclui o gradiente térmico da cabeça. A parcela do dispositivo é então a diferença após subtrair a linha de base nos mesmos dois pontos.

## Verificação numérica e reprodução

Os testes pequenos comparam a solução com \(P/(4\pi k r)\) no exterior da fonte esférica e com \(P\,\mathrm{erfc}(r/(2\sqrt{\alpha t}))/(4\pi k r)\) para uma fonte pontual ligada em \(t=0\). As tolerâncias pré-fixadas são 5% na solução analítica, 1% no balanço estacionário, 2% na convergência da métrica em refinamentos independentes e 5% nas razões dos controles positivos de potência e condutividade. O teste verifica ainda que um ponto frio fora da área da cabeça não pode ser usado como controle. No pulso, o balanço integra perda pelos contornos e variação da energia armazenada no último ciclo.

### Execução

Para rodar o teste do CI e reproduzir as séries completas localmente, usar Python com NumPy, SciPy e Matplotlib. Não há aleatoriedade nem semente. As dimensões reais podem ser informadas num JSON com as chaves de Cenario no script. As unidades de entrada são do SI, salvo temperatura em °C.

    $env:OPENBLAS_NUM_THREADS = '1'
    python scripts/simulacao_termica.py --conferir
    python scripts/simulacao_termica.py --saida resultados-calc05 --dx 0.005 --somente convergencia --processos 4
    python scripts/simulacao_termica.py --saida resultados-calc05 --dx 0.005 --somente cenarios --processos 4
    python scripts/simulacao_termica.py --saida resultados-calc05 --dx 0.005 --somente fundo
    python scripts/simulacao_termica.py --saida resultados-calc05 --dx 0.005 --somente sensibilidade --processos 2
    python scripts/simulacao_termica.py --saida resultados-controle --dx 0.005 --somente convergencia --controle-fixo --processos 2

Simulador da rodada local em Windows no commit `8253ffb`, Python 3.13.5, NumPy 2.3.1, SciPy 1.17.0 e Matplotlib 3.10.3. Verificação adicional do ponto físico fixo em `7fc3440`. Refinamentos da borda coberta e do fundo térmico, além das figuras anotadas, reproduzíveis no commit `eac5a4e`. Na rodada local, os cenários foram também distribuídos por geometria, com os mesmos parâmetros listados nos comandos. Os seis ciclos finais usam os passos nominais. Os ciclos iniciais usam até quatro vezes esses passos e continuam alinhados às transições. No refinamento temporal, os limites dos dois trechos são reduzidos pela metade.

Verificações pequenas locais com erro de 0,63% em regime e 2,68% no transiente analítico, e variação de 0,56% na malha e 0,069% no tempo da caixa de teste. As razões de controle foram 2,00 para dobrar P e 0,50 para dobrar k, como esperado. As cópias locais com cada alteração neutralizada falharam com as razões 1,00 no respectivo teste.

Como checagem cruzada opcional, no SolidWorks Simulation térmico, reconstruir o bloco e os cases, atribuir as mesmas capacidades e condutividades, converter as resistências superficiais em coeficientes \(1/R''\) com os mesmos reservatórios, estabilizar o fundo e então simular 8 h. Usar os mesmos pontos de observação e a mesma fase do pulso. A checagem fica fora do ensaio confirmatório. [Procedimento do SolidWorks](https://help.solidworks.com/2021/english/SolidWorks/cworks/t_Performing_Thermal_Analysis.htm)

## Resultados em 8 h

O **ΔT atribuível ao dispositivo** é o resultado principal. A coluna **ΔT corrigido** aplica a fórmula do RD-12 aos mesmos pontos em cada cenário. Os valores acima de **1 °C** aparecem em negrito na coluna corrigida. Nas colunas com três valores, a ordem é quarto a 20, 25 e 30 °C. O **ΔT local máximo** é a maior elevação por causa da fonte sobre as caixas, medida em relação ao campo sem geração no próprio ponto. O **ΔT bruto** é apenas informativo. O asterisco indica que o ponto quente na borda fica fora do contato da cabeça, enquanto o controle continua sob ela. Placa e célula são médias do volume na leitura de 8 h.

### Centro

| mW | Perfil | ΔT corrigido (°C) | ΔT local máximo (°C) | ΔT bruto (°C) | Placa (°C) | Célula (°C) | Ondulação placa / face (°C) | Controle (mm) |
|---:|---|---|---:|---|---|---|---|---:|
| 9,0 | constante | 0,029 / 0,029 / 0,034 | 0,076 | 0,04 / 0,04 / 0,03 | 29,9 / 32,2 / 34,4 | 28,9 / 31,3 / 33,7 | 0,0000 / 0,0000 | 4,0 |
| 9,0 | referência | 0,029 / 0,029 / 0,034 | 0,077 | 0,04 / 0,04 / 0,03 | 29,9 / 32,2 / 34,4 | 28,9 / 31,3 / 33,7 | 0,0256 / 0,0001 | 4,0 |
| 31,0 | constante | 0,125 / 0,125 / 0,215 | 0,239 | 0,26 / 0,22 / 0,20 | 31,5 / 33,7 / 36,0 | 28,9 / 31,3 / 33,7 | 0,0001 / 0,0000 | 34,0 |
| 31,0 | referência | 0,125 / 0,125 / 0,215 | 0,239 | 0,26 / 0,22 / 0,20 | 31,5 / 33,7 / 36,0 | 28,9 / 31,3 / 33,7 | 0,0256 / 0,0001 | 34,0 |
| 31,0 | pior | 0,125 / 0,125 / 0,216 | 0,240 | 0,27 / 0,23 / 0,20 | 31,4 / 33,7 / 35,9 | 28,9 / 31,3 / 33,7 | 0,2420 / 0,0014 | 35,0 |
| 45,0 | constante | 0,187 / 0,259 / 0,324 | 0,342 | 0,64 / 0,52 / 0,43 | 32,5 / 34,7 / 37,0 | 28,9 / 31,3 / 33,7 | 0,0001 / 0,0001 | 49,0 |
| 45,0 | referência | 0,187 / 0,259 / 0,324 | 0,342 | 0,64 / 0,52 / 0,43 | 32,5 / 34,7 / 37,0 | 28,9 / 31,3 / 33,7 | 0,0256 / 0,0001 | 49,0 |
| 45,0 | pior | 0,187 / 0,259 / 0,325 | 0,343 | 0,64 / 0,52 / 0,43 | 32,4 / 34,7 / 36,9 | 28,9 / 31,3 / 33,8 | 0,2420 / 0,0014 | 49,0 |
| 50,1 | constante | 0,195 / 0,313 / 0,346 | 0,380 | 0,73 / 0,59 / 0,49 | 32,8 / 35,1 / 37,4 | 29,0 / 31,4 / 33,8 | 0,0001 / 0,0001 | 50,7 |
| 50,1 | referência | 0,195 / 0,313 / 0,347 | 0,380 | 0,73 / 0,59 / 0,49 | 32,8 / 35,1 / 37,4 | 29,0 / 31,4 / 33,8 | 0,0255 / 0,0001 | 50,7 |
| 50,1 | pior | 0,234 / 0,314 / 0,347 | 0,381 | 0,73 / 0,59 / 0,49 | 32,8 / 35,0 / 37,3 | 29,0 / 31,4 / 33,8 | 0,2420 / 0,0014 | 50,7 |

### Centro coberto

| mW | Perfil | ΔT corrigido (°C) | ΔT local máximo (°C) | ΔT bruto (°C) | Placa (°C) | Célula (°C) | Ondulação placa / face (°C) | Controle (mm) |
|---:|---|---|---:|---|---|---|---|---:|
| 9,0 | constante | 0,029 / 0,029 / 0,034 | 0,077 | 0,04 / 0,03 / 0,03 | 30,1 / 32,3 / 34,5 | 29,3 / 31,6 / 33,8 | 0,0000 / 0,0000 | 4,0 |
| 9,0 | referência | 0,029 / 0,029 / 0,034 | 0,077 | 0,04 / 0,03 / 0,03 | 30,1 / 32,3 / 34,5 | 29,3 / 31,6 / 33,8 | 0,0256 / 0,0001 | 4,0 |
| 31,0 | constante | 0,127 / 0,127 / 0,217 | 0,239 | 0,34 / 0,28 / 0,23 | 31,7 / 33,9 / 36,1 | 29,3 / 31,6 / 33,9 | 0,0001 / 0,0001 | 42,0 |
| 31,0 | referência | 0,127 / 0,127 / 0,217 | 0,239 | 0,34 / 0,28 / 0,23 | 31,7 / 33,9 / 36,1 | 29,3 / 31,6 / 33,9 | 0,0256 / 0,0001 | 42,0 |
| 31,0 | pior | 0,127 / 0,127 / 0,218 | 0,240 | 0,36 / 0,29 / 0,24 | 31,6 / 33,8 / 36,0 | 29,3 / 31,6 / 33,9 | 0,2420 / 0,0014 | 43,0 |
| 45,0 | constante | 0,174 / 0,247 / 0,312 | 0,343 | 0,62 / 0,50 / 0,42 | 32,7 / 34,9 / 37,1 | 29,4 / 31,7 / 33,9 | 0,0001 / 0,0001 | 50,7 |
| 45,0 | referência | 0,174 / 0,247 / 0,312 | 0,343 | 0,62 / 0,50 / 0,42 | 32,7 / 34,9 / 37,1 | 29,4 / 31,7 / 33,9 | 0,0255 / 0,0001 | 50,7 |
| 45,0 | pior | 0,187 / 0,259 / 0,325 | 0,344 | 0,64 / 0,52 / 0,43 | 32,7 / 34,9 / 37,1 | 29,4 / 31,7 / 33,9 | 0,2420 / 0,0014 | 51,0 |
| 50,1 | constante | 0,226 / 0,306 / 0,340 | 0,380 | 1,11 / 0,85 / 0,64 | 33,1 / 35,3 / 37,5 | 29,4 / 31,7 / 33,9 | 0,0001 / 0,0001 | 57,7 |
| 50,1 | referência | 0,226 / 0,306 / 0,340 | 0,381 | 1,11 / 0,85 / 0,64 | 33,1 / 35,3 / 37,5 | 29,4 / 31,7 / 33,9 | 0,0255 / 0,0001 | 57,7 |
| 50,1 | pior | 0,226 / 0,307 / 0,341 | 0,382 | 1,11 / 0,85 / 0,64 | 33,0 / 35,2 / 37,4 | 29,4 / 31,7 / 33,9 | 0,2420 / 0,0013 | 57,7 |

### Borda

| mW | Perfil | ΔT corrigido (°C) | ΔT local máximo (°C) | ΔT bruto (°C) | Placa (°C) | Célula (°C) | Ondulação placa / face (°C) | Controle (mm) |
|---:|---|---|---:|---|---|---|---|---:|
| 9,0 | constante | 0,204 / 0,206 / 0,206 | 0,207 | -14,51* / -10,18* / -5,85* | 20,7 / 25,7 / 30,6 | 20,1 / 25,1 / 30,0 | 0,0000 / 0,0000 | 133,7 |
| 9,0 | referência | 0,205 / 0,207 / 0,207 | 0,208 | -14,51* / -10,18* / -5,85* | 20,7 / 25,7 / 30,6 | 20,1 / 25,1 / 30,0 | 0,0256 / 0,0003 | 133,7 |
| 31,0 | constante | 0,644 / 0,645 / 0,645 | 0,648 | -14,07* / -9,74* / -5,41* | 22,3 / 27,2 / 32,2 | 20,1 / 25,1 / 30,1 | 0,0001 / 0,0001 | 133,7 |
| 31,0 | referência | 0,645 / 0,645 / 0,645 | 0,648 | -14,07* / -9,74* / -5,41* | 22,3 / 27,2 / 32,2 | 20,1 / 25,1 / 30,1 | 0,0256 / 0,0003 | 133,7 |
| 31,0 | pior | 0,648 / 0,648 / 0,648 | 0,652 | -14,07* / -9,74* / -5,41* | 22,2 / 27,2 / 32,1 | 20,1 / 25,1 / 30,1 | 0,2421 / 0,0030 | 133,7 |
| 45,0 | constante | 0,923 / 0,923 / 0,923 | 0,928 | -13,79* / -9,46* / -5,14* | 23,3 / 28,2 / 33,2 | 20,1 / 25,1 / 30,1 | 0,0001 / 0,0001 | 133,7 |
| 45,0 | referência | 0,924 / 0,924 / 0,924 | 0,929 | -13,79* / -9,46* / -5,13* | 23,2 / 28,2 / 33,2 | 20,1 / 25,1 / 30,1 | 0,0256 / 0,0003 | 133,7 |
| 45,0 | pior | 0,927 / 0,927 / 0,927 | 0,932 | -13,79* / -9,46* / -5,13* | 23,2 / 28,2 / 33,1 | 20,2 / 25,1 / 30,1 | 0,2420 / 0,0030 | 133,7 |
| 50,1 | constante | **1,025** / **1,025** / **1,025** | 1,031 | -13,69* / -9,36* / -5,03* | 23,6 / 28,6 / 33,6 | 20,2 / 25,1 / 30,1 | 0,0001 / 0,0001 | 133,7 |
| 50,1 | referência | **1,025** / **1,025** / **1,025** | 1,031 | -13,69* / -9,36* / -5,03* | 23,6 / 28,6 / 33,6 | 20,2 / 25,1 / 30,1 | 0,0256 / 0,0003 | 133,7 |
| 50,1 | pior | **1,029** / **1,029** / **1,029** | 1,034 | -13,69* / -9,36* / -5,03* | 23,6 / 28,5 / 33,5 | 20,2 / 25,2 / 30,1 | 0,2420 / 0,0030 | 133,7 |

### Borda coberta

| mW | Perfil | ΔT corrigido (°C) | ΔT local máximo (°C) | ΔT bruto (°C) | Placa (°C) | Célula (°C) | Ondulação placa / face (°C) | Controle (mm) |
|---:|---|---|---:|---|---|---|---|---:|
| 9,0 | constante | 0,335 / 0,335 / 0,335 | 0,338 | -14,63* / -10,23* / -5,83* | 20,8 / 25,8 / 30,7 | 20,1 / 25,1 / 30,1 | 0,0000 / 0,0000 | 133,7 |
| 9,0 | referência | 0,335 / 0,335 / 0,335 | 0,339 | -14,63* / -10,23* / -5,83* | 20,8 / 25,7 / 30,7 | 20,1 / 25,1 / 30,1 | 0,0256 / 0,0004 | 133,7 |
| 31,0 | constante | **1,054** / **1,054** / **1,054** | 1,063 | -13,91* / -9,51* / -5,11* | 22,4 / 27,4 / 32,4 | 20,2 / 25,2 / 30,1 | 0,0001 / 0,0002 | 133,7 |
| 31,0 | referência | **1,055** / **1,055** / **1,055** | 1,064 | -13,91* / -9,51* / -5,11* | 22,4 / 27,4 / 32,3 | 20,2 / 25,2 / 30,1 | 0,0255 / 0,0004 | 133,7 |
| 31,0 | pior | **1,060** / **1,060** / **1,060** | 1,070 | -13,91* / -9,50* / -5,10* | 22,4 / 27,3 / 32,3 | 20,2 / 25,2 / 30,1 | 0,2419 / 0,0040 | 133,7 |
| 45,0 | constante | **1,512** / **1,512** / **1,513** | 1,525 | -13,45* / -9,05* / -4,65* | 23,5 / 28,4 / 33,4 | 20,2 / 25,2 / 30,2 | 0,0002 / 0,0002 | 133,7 |
| 45,0 | referência | **1,513** / **1,513** / **1,513** | 1,526 | -13,45* / -9,05* / -4,65* | 23,5 / 28,4 / 33,4 | 20,2 / 25,2 / 30,2 | 0,0255 / 0,0004 | 133,7 |
| 45,0 | pior | **1,518** / **1,518** / **1,519** | 1,531 | -13,45* / -9,05* / -4,64* | 23,4 / 28,4 / 33,3 | 20,2 / 25,2 / 30,2 | 0,2419 / 0,0040 | 133,7 |
| 50,1 | constante | **1,679** / **1,679** / **1,679** | 1,693 | -13,29* / -8,89* / -4,48* | 23,9 / 28,8 / 33,8 | 20,2 / 25,2 / 30,2 | 0,0002 / 0,0003 | 133,7 |
| 50,1 | referência | **1,679** / **1,679** / **1,680** | 1,694 | -13,29* / -8,89* / -4,48* | 23,9 / 28,8 / 33,8 | 20,3 / 25,2 / 30,2 | 0,0255 / 0,0004 | 133,7 |
| 50,1 | pior | **1,685** / **1,685** / **1,686** | 1,700 | -13,28* / -8,88* / -4,48* | 23,8 / 28,8 / 33,7 | 20,3 / 25,2 / 30,2 | 0,2418 / 0,0040 | 133,7 |

### Refinamentos, balanço e tempo de aquecimento

- **Referência**. ΔT da fonte de 0,38344, 0,38100 e 0,38010 °C. Variações de 0,64% na malha e 0,24% no passo. Ondulação de face de 0,00135 °C no passo adotado e 0,00143 °C no refinado.
- **Coberto**. ΔT da fonte de 0,38403, 0,38166 e 0,38076 °C. Variações de 0,62% na malha e 0,24% no passo. Ondulação de face de 0,00135 °C no passo adotado e 0,00143 °C no refinado.
- **Borda coberta**. ΔT da fonte de 1,72581, 1,69956 e 1,69559 °C. Variações de 1,54% na malha e 0,23% no passo. Ondulação de face de 0,00396 °C no passo adotado e 0,00385 °C no refinado.

Dos 66 comparativos com os dois pontos sob a cabeça, três tiveram diferença bruta acima de 1 °C. Todos ocorreram no centro coberto, a 20 °C e 50,1 mW. Em nenhum deles o dispositivo causou a ultrapassagem. O ΔT corrigido ficou em cerca de 0,23 °C nos três perfis. A 25 °C, no mesmo cenário, com o pior pulso, aumentar de 45 para 50,1 mW elevou a diferença bruta de 0,52 para 0,85 °C, enquanto a diferença corrigida passou de 0,26 para 0,31 °C. O afastamento do controle mudou de 51,0 para 57,7 mm e deslocou a leitura para outra parte do gradiente térmico da cabeça. A maior alteração absoluta pelo refinamento do campo de fundo nesses 66 comparativos foi de 0,014 °C.

**Borda coberta.** O ΔT corrigido supera 1 °C já em **31 mW**, com 1,054 a 1,060 °C entre os perfis, e chega a 1,686 °C a 50,1 mW. Na borda livre, a ultrapassagem aparece em 50,1 mW. A posição da cabeça e as condições de cobertura fazem parte da descrição do cenário a reproduzir no ensaio.

Em todos os quartos e cenários, as médias da placa em 8 h ficaram entre 20,7 e 37,5 °C. Na célula, ficaram entre 20,1 e 33,9 °C.

Maior erro em regime de 0,000001% e por ciclo de 0,000014%. A constante de tempo efetiva é o tempo para atingir 63,2% da maior elevação de regime na face pela potência média, usando leituras no fim de cada ciclo.

- **Centro, 50,1 mW e pulso pior**. Tempo de 1,05 h. Em 8 h, atingiu 100,40% da elevação de regime.
- **Centro coberto, 50,1 mW e pulso pior**. Tempo de 1,05 h. Em 8 h, atingiu 100,39% da elevação de regime.
- **Borda, 50,1 mW e pulso pior**. Tempo de 1,06 h. Em 8 h, atingiu 100,43% da elevação de regime.
- **Borda coberta, 50,1 mW e pulso pior**. Tempo de 1,14 h. Em 8 h, atingiu 100,43% da elevação de regime.

Os percentuais acima de 100% comparam o fim do ciclo com o regime de potência constante de mesma média. Nesse lote, a diferença em 8 h é inferior a 0,5% em módulo. As ondas continuam presentes no regime periódico.

### Caso para dimensionar a bancada e cenário ilustrativo de falha

No centro, para 50,1 mW, pulso pior e quarto a 25 °C, o controle estimado fica a pelo menos **50,7 mm** da caixa mais próxima, arredondado para cima a **51 mm no roteiro**. O ponto calculado tem coordenadas (x, y) de 34,3 e 31,5 cm a partir do canto, e o ponto quente, de 32,6 e 24,9 cm. A contribuição no controle no último ciclo é de 0,0334 °C. A diferença bruta em 8 h é de 0,590 °C e a parcela do dispositivo nos mesmos pontos, de 0,314 °C.

Para o perfil de referência de 31 mW a 25 °C, o ΔT corrigido é de 0,125 °C e o bruto, de 0,220 °C. O controle desse cenário fica a 34,0 mm da caixa mais próxima.

| Fonte contínua em 8 h | 1 °C | 2 °C | 3 °C |
|---|---:|---:|---:|
| Placa | 149 mW | 298 mW | 447 mW |
| Célula | 65 mW | 129 mW | 194 mW |

A potência de falha corresponde à elevação atribuível ao dispositivo entre a projeção das caixas e o mesmo controle, para uma única fonte contínua no cenário central. Os valores de 2 e 3 °C são incrementos ilustrativos.

O corte mostra a temperatura absoluta no centro, quarto a 25 °C, 50,1 mW e pulso de pior caso.

![Corte vertical em 8 h](img/calc05/calc05-corte.png)

![Tornado de sensibilidade](img/calc05/calc05-tornado.png)

As barras em azul representam o primeiro extremo da faixa e as barras em vermelho, o segundo.

No tornado, a referência central com 50,1 mW e pulso pior é 0,381 °C. A ordem pelo maior intervalo entre os extremos explorados é cabelo (0,241 a 0,945 °C), interface (0,293 a 0,974 °C), profundidade (0,623 a 0,204 °C), enchimento (0,410 a 0,338 °C), dimensões do bloco (0,346 a 0,388 °C), case (0,381 a 0,391 °C), contato da cabeça (0,385 a 0,380 °C), separação das caixas (0,380 a 0,382 °C), convecção (0,382 a 0,381 °C), propriedades LFP (0,381 a 0,381 °C).

Nos extremos de menor área de contato, maior resistência de cabelo ou maior resistência de interface, a discriminação pelo afastamento mínimo conservador não coube na elipse. O menor ΔT encontrado na área ainda ficou abaixo de 0,05 °C, portanto há candidatos isolados que exigem coordenadas específicas. A regra de afastamento por si só não os identifica.

## Limites de interpretação

Mesmo com os dois termopares na área de contato, o gradiente da cabeça pode fazer o valor bruto passar pelo limiar de 1 °C. A verificação adicional no centro livre com quarto a 25 °C repetiu um controle físico (x = 32,5 cm, y = 17,9 cm, afastamento de 55 mm). Antes do refinamento separado da cabeça, nesse ponto a diferença bruta variou de 1,87 °C a 2,39 °C, enquanto a parcela do dispositivo ficou entre 0,310 °C e 0,305 °C. Para evitar atribuir à fonte um erro do campo de fundo, a etapa fundo resolve o problema estacionário da cabeça com planos adicionais na região do contato, a cada 5 e 3,5 mm, e interpola nos mesmos pontos físicos. O relatório soma a estimativa da fonte transiente ao fundo da malha mais fina. A incerteza do comparativo bruto inclui a geometria e a resistência de contato reais e justifica medir a linha de base.

- A Espressif especifica **temperatura ambiente de operação de −40 a 85 °C** para o módulo ESP32-WROOM-32. A temperatura do bloco equivalente da placa permite uma comparação de escala. O ar junto ao módulo exigiria uma região de ar resolvida e a temperatura de junção exigiria um modelo do encapsulamento e do chip. A corrente de referência a 25 °C continua sendo uma hipótese do orçamento energético, com magnitude do erro **NÃO CONFERIDA** enquanto faltar a medida de corrente nas temperaturas internas do ensaio. [Espressif, datasheet ESP32-WROOM-32, §1](https://documentation.espressif.com/esp32-wroom-32_datasheet_en.pdf)
- O limite de descarga da Rontek exata está **NÃO CONFERIDO**. A ficha de segurança localizada identifica uma IFR 18650 de 3,2 V e 2 000 mAh, sem faixa de temperatura de descarga que permita comparar a unidade do projeto. As propriedades de transferência de calor de Drake et al. descrevem uma célula de referência. [Ficha de segurança Rontek](https://asset.eezybridge.com/036e8776-ae5a-43ac-ae6b-dc8bc075bfab/11243892) · [Drake et al.](https://mentis.uta.edu/dashboard/file/download/id/140499#page=6)
- Umidade e suor, alteração da compressão durante a noite e troca da posição da cabeça estão fora do modelo. A análise também não resolve perfusão, evaporação, efeitos mecânicos, radiação da capa, pontos quentes em componentes individuais e circulação de ar nas folgas. O regime calculado vale para a mesma condição de apoio, contato e cobertura.
- O cenário de falha calcula a potência contínua para uma elevação dada, supondo deposição uniforme no volume indicado e parâmetros constantes. O valor de 1 °C é a referência do RD-12. Multiplicadores dessa elevação são exemplos térmicos, com limiar de percepção para contato lento, amplo e prolongado **NÃO CONFERIDO**. A estratégia de proteção inclui a química LFP, o fusível e carregar a célula fora do travesseiro.

## Roteiro para o ensaio com dois termopares

1. Definir e registrar a geometria real, a posição das duas caixas, a profundidade, o enchimento, a condição de apoio e a área de contato. Para repetir uma condição controlada, usar uma carga térmica estável e reproduzível com o mesmo contato nos dois pontos. Manter o carregador fora do travesseiro.
2. Fixar o primeiro termopar na face diretamente acima do ponto quente previsto, rente ao tecido. Fixar o segundo no mesmo plano do tecido, com a mesma fixação e sob a mesma área de contato. Medir o afastamento em planta até a borda da caixa mais próxima. Para a montagem central livre provisória, usar pelo menos 51 mm para o pior perfil. Se a distância mínima simulada não couber sob a cabeça, registrar a limitação e rever o arranjo do ensaio antes da comparação.
3. **Registrar a linha de base obrigatória.** Antes da montagem, conferir o desvio entre canais com as duas pontas lado a lado em condições térmicas semelhantes às do ensaio. Com as pontas fixas nos dois pontos e o dispositivo desligado, manter a mesma carga térmica, posição, compressão e cobertura previstas para a fase ligada. Aguardar no mínimo **6 h** após aplicar a carga. Esse mínimo arredonda cinco constantes de tempo estimadas de 1,05 a 1,14 h, o que deixa cerca de 0,7% de um transiente de primeira ordem. A constante foi estimada para o aquecimento do dispositivo e serve de referência inicial para a estabilização da montagem. Verificar a estabilidade observada antes de energizar. Na última hora, as médias de duas janelas consecutivas de 30 min de (face − controle) devem diferir em no máximo **0,05 °C**. Prolongar a linha de base até atender a esse critério. Usar a média dos 30 min finais como valor de base e registrar também a temperatura do quarto.
4. **Operar por 8 h** no perfil escolhido. Manter a carga térmica e os dois termopares exatamente nos mesmos pontos. Registrar os dois canais, a temperatura do quarto, a potência média, a duração e a cadência dos envios, e a fase do pulso na leitura de 8 h.
5. **Decidir pelo ΔT corrigido.** Subtrair a diferença da linha de base de (face − controle) às 8 h. Adotar como meta incerteza expandida total **U ≤ 0,05 °C** no ΔT corrigido, com contribuição residual entre canais de **até 0,03 °C** após a correção pela linha de base. Verificar a contribuição entre canais com as pontas lado a lado antes e depois do ensaio, na faixa de temperatura usada. Um desvio fixo se cancela na subtração. Incluir a deriva dos canais, a repetibilidade da leitura e a estabilidade da carga térmica em U. Atende se ΔT corrigido + U ≤ 1 °C. Excede se ΔT corrigido − U > 1 °C. Nos outros casos, o ensaio é inconclusivo. Com U = 0,05 °C, a decisão fica determinada para leituras até **0,95 °C** ou acima de **1,05 °C**. Registrar também a diferença bruta para diagnóstico.
