# EXP-05 | Bancada de respiração no travesseiro

## Pré-registro da trilha B

A pergunta é se o MPU no ponto de produção capta a respiração guiada acima do travesseiro vazio. O Moto E7 reprovou nas duas montagens do EXP-04. Sua resolução efetiva e a amplitude respiratória no travesseiro seguem **NÃO CONFERIDAS**. O resumo dos autores de Park e Shin descreve acelerometria em um módulo inserido num travesseiro, com sensores de força em paralelo e 12 participantes. O texto integral é **NÃO CONFERIDO**. O artigo contextualiza a montagem. O critério vem do EXP-04. [Park e Shin, IEEE Sensors Journal, DOI 10.1109/JSEN.2017.2695565](https://doi.org/10.1109/JSEN.2017.2695565) · [EXP-04](ESTAGIAMENTO-CAMINHOS.md)

1. Integrar esta PR documental com CI ok. Na PR 2, compilar o sketch de bancada, testar o coletor e o leitor em sintético e fazer uma captura de cerca de 30 s no travesseiro vazio para conferir cabeçalho e cadência. Apagar essa captura e preservá-la fora da análise. Integrar a PR 2 com CI ok e fixar o commit antes das sessões. Na PR 3, registrar o resultado. Qualquer alteração do script após ver os dados encerra a análise confirmatória e exige relato antes de prosseguir.
2. Usar a placa do próprio travesseiro por USB, de dia, com o sensor no ponto de produção e o mesmo enchimento. A placa 68c0 é reserva. Se for usada, colocá-la no mesmo ponto e orientação, com o mesmo enchimento por cima, e registrar a troca. A A434 fica na bancada de energia.
3. Usar o sketch isolado em `firmware/bancada-respiracao/`. Detectar o MPU por `WHO_AM_I` (`0x70` para MPU6500, `0x68` para MPU6050). Fixar `ACCEL_CONFIG` (`0x1C`) com `AFS_SEL=0`, ±2 g e 16.384 LSB/g. Para o MPU6500, usar `ACCEL_CONFIG2` (`0x1D = 0x06`) e `CONFIG` (`0x1A = 0x06`) com o caminho de 1 kHz habilitado. Para o MPU6050, usar `CONFIG` (`0x1A = 0x06`) para o filtro, sem acesso a `0x1D` para esse fim. Ambos usam passa-baixas de 5 Hz e divisor 19 para 50 Hz nominais, com apenas os três eixos na FIFO. Conferir os registradores por leitura e interromper a captura em caso de divergência. O corte preserva a banda até 0,8 Hz e atenua acima dela antes da saída a 50 Hz. A ficha do MPU6500 indica 300 µg/√Hz típicos em modo de baixo ruído. O mapa cita 220 µg/√Hz na tabela do filtro em modo normal. O vazio mede o ruído efetivo da montagem. [Ficha MPU6500, tabela 2](https://s3.amazonaws.com/snapeda/datasheet/MPU-6500_TDK_InvenSense.pdf#page=8) · [Mapa MPU6500, §§4.4 e 4.8](https://www.ic-components.jp/files/5b/MPU-6500.pdf#page=15) · [Mapa MPU6050, §§4.2 e 4.3](https://www.electrokit.com/upload/product/41013/41013621/RM-MPU-60xxA_rev_4.pdf#page=13)
4. Enviar por serial USB a 115.200 baud uma linha de configuração e amostras em texto com contador, `micros()`, X, Y e Z em LSB. O arquivo do PC registra chip, escala, filtro e taxa declarados pela placa, além de baud, porta, versão do sketch, sessão e hora. O coletor detecta lacunas pelo contador, distingue a volta normal de `micros()` de reinício e registra erro da FIFO. Guardar arquivos com nome da sessão e hora em `dados-locais/exp-05/travesseiro/`, fora do Git. A aquisição de bancada é local, sem Wi-Fi, servidor ou credenciais.
5. No leitor, escolher X, Y ou Z pelo maior valor absoluto da média dos primeiros 10 s, em ordem X, Y, Z se houver empate. Manter o eixo escolhido até o fim da sessão. Converter a escala com 9,80665 m/s² por g. As janelas, o espectro e a decisão do analisador do EXP-04 permanecem fixos. Cada guiada exige ≥ 8/10 janelas com pico a ±1 rpm e margem ≥ 6 dB sobre a mediana do vazio na faixa do pico. O vazio exige dez janelas válidas e ≤ 1/10 falso positivo. A janela válida exige cobertura ≥ 95% e lacuna ≤ 100 ms. Calcular, em separado, o RMS da curva filtrada de 0,1 a 0,5 Hz, em mg, nos dois vazios do travesseiro e nos dois do Moto E7. Usar a mesma definição nos quatro controles. A contagem no repouso tem função descritiva. [Analisador do EXP-04](../ml/exp04_acelerometro.py)
6. Se ambas as montagens válidas reprovarem, encerrar a trilha B. O resultado sustenta que o sensor do travesseiro a ±2 g ficou abaixo do critério para respiração guiada nas posições testadas. Se uma montagem passar, o resultado sustenta captação naquela posição. Outros acelerômetros, posições, microfone e desempenho de estagiamento ficam fora do alcance do teste.

## Roteiro diurno

### Antes de gravar

- Identifique por USB a porta da placa e o FQBN. O repositório usa `esp32:esp32:esp32` para compilar o firmware. Confirme a associação com a placa e os comandos do Arduino CLI na PR 2. A porta e o FQBN físico estão pendentes de validação nesta PR.
- No firmware ainda instalado, confirme versão e `WHO_AM_I`, e aguarde o log **`Fila na flash: 0 pendentes`**. Deixe enviar se houver épocas pendentes e confira novamente. Separe o binário de produção da versão instalada, compilado com o `secrets.h` local, e anote a versão a restaurar.
- Confira por leitura a tabela na placa contra `firmware/partitions.csv`. O layout esperado é NVS em `0x9000` com `0x5000` bytes, aplicação `factory` em `0x10000` com `0x1F0000` bytes e fila `dormio` em `0x200000` com `0x200000` bytes. Na placa de produção, compile com Arduino CLI e grave somente a imagem da aplicação em `0x10000`, dentro de `factory`, tanto na ida quanto na volta. Use o gravador da toolchain sobre o binário da aplicação, sem erase global, sem imagem combinada e sem regravar a tabela ou o bootloader.
- O núcleo Arduino ESP32 pode formatar a NVS em erros de inicialização. O executável de bancada deve evitar esse caminho e o teste curto deve conferir que NVS, tabela e fila permanecem byte a byte idênticas antes de voltar a iniciar a produção. Guarde a cópia da NVS, da tabela e da fila apenas localmente. Se a proteção não puder ser confirmada, suspenda a gravação no aparelho do VIA-02. A perda da fila pode apagar épocas e fazer o contador de sessão voltar a 1. A perda da NVS pode apagar estado persistente gravado pelo núcleo ou pelas bibliotecas. A calibração e as credenciais compiladas são recuperadas com o binário correto de produção. [Partições do Dormio](../firmware/partitions.csv) · [Contador de sessão](../firmware/nucleo/fila_flash.cpp) · [Inicialização Arduino ESP32 3.3.12](https://raw.githubusercontent.com/espressif/arduino-esp32/3.3.12/cores/esp32/esp32-hal-misc.c#L312-L328) · [Gravação por faixa no esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/basic-commands.html#erasing-flash-before-write)

### Sessões

Abra o coletor da PR 2 na porta confirmada. Faça primeiro em decúbito dorsal e depois em lateral direito. Marque a cama e o travesseiro, mantenha sensor e enchimento no mesmo ponto, e centre a cabeça sobre o sensor. Fique acordado. Use o cronômetro de outro celular e comece cada sessão de cinco minutos com a posição já preparada.

| Ordem | Sessão | Orientação |
| --- | --- | --- |
| 1 | 12a | 2 s inspirando e 3 s expirando |
| 2 | 15a | 2 s inspirando e 2 s expirando |
| 3 | 15b | 2 s inspirando e 2 s expirando |
| 4 | 12b | 2 s inspirando e 3 s expirando |
| 5 | Repouso | Respire naturalmente e conte os ciclos entre 01:00 e 02:00 |
| 6 | Vazio | Saia da cama e deixe o travesseiro no lugar, sem cabeça |

Anote a contagem do repouso de cada montagem. Avise ao Codex quando as sessões terminarem para que ele rode a análise.

### Volta à produção no mesmo dia

Feche o coletor, regrave o `sketch.ino` da versão registrada com o `secrets.h` local e confirme a versão, o `WHO_AM_I`, um envio com `HTTP 200` e a presença das épocas como **Travesseiro** no app do autor. Registre a versão gravada no diário. Conclua a restauração ainda de dia e antes de qualquer noite do VIA-02. [Log do firmware](../firmware/sketch.ino)

## Trilha C, decisão depois da B

Só propor execução se ao menos uma montagem passar, a licença do ResSleepNet estiver disponível e o autor der o sim após ver o resultado da B. Se só uma montagem passar, usar essa posição e indicar a reprovação da outra na figura. Reservar uma noite fora do VIA-02. Gravar por USB num notebook local. Oito horas a 50 Hz são 1,44 milhão de amostras, até cerca de 60 MB no CSV proposto.

Usar a preparação da fase 1 com o ResSleepNet congelado como adaptação de canal único. O κ 0,5318 da cinta torácica na BOAS é referência descritiva. A figura offline terá o título **Demonstração não validada** e indicará que o movimento vem do bruto da própria noite, processado pela cadeia C2 congelada em executável local. As conferências descritivas são ciclos, coerência com esse movimento e anotações ao acordar. Se a licença for negada, encerrar a trilha C. Restaurar a produção na manhã seguinte pelo procedimento acima. [Fase 1 e referência com cinta torácica](ESTAGIAMENTO-CAMINHOS.md)
