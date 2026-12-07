# EXP-04 | Sessões do Moto E7 no colchão

## Preparação

1. Instale o APK de depuração da fase 2 e abra **Bancada de aceleração**
   na lista de apps. A bancada funciona diretamente, sem login.
2. Ligue **Não perturbe**. Tire o celular do carregador. Deixe o Moto E7
   com a tela para cima sobre o colchão, sob o lençol, **20 cm à direita do
   tórax, na altura do peito**, com o lado longo paralelo ao tronco. Marque
   a posição e mantenha o mesmo colchão, lençol e orientação.
3. Deite sozinho, de costas. Deixe o lençol fino sobre o aparelho, de modo
   que a tela possa ser vista sem mexer no celular ou no tronco. Se o
   lençol bloquear a leitura, use a mesma montagem e uma referência visual
   silenciosa externa sincronizada com a contagem inicial. Anote a
   referência usada. Mantenha som e vibração desligados.

## Seis sessões

Faça nesta ordem. Escolha a sessão no seletor e toque em **Iniciar**.
A bancada dá **10 segundos** para se acomodar ou sair da cama e, então,
captura **cinco minutos**. Nas guiadas, acompanhe **Inspire** e **Expire**.
Evite tocar no aparelho depois da contagem.

| Ordem | Sessão na tela | CSV no computador |
| --- | --- | --- |
| 1 | 12 resp/min | `12a.csv` |
| 2 | 15 resp/min | `15a.csv` |
| 3 | 15 resp/min | `15b.csv` |
| 4 | 12 resp/min | `12b.csv` |
| 5 | Repouso espontâneo | `repouso.csv` |
| 6 | Colchão vazio | `vazio.csv` |

No **repouso**, respire sem seguir ritmo. Quando a tela pedir a contagem,
conte mentalmente as respirações por um minuto, de **01:00 a 02:00**.
Anote o total depois da sessão. A diferença servirá só como descrição.
No **colchão vazio**, saia da cama durante a contagem, mantendo o telefone
na mesma posição marcada em relação ao local do tronco.

Aguarde **Sessão completa. CSV local salvo.** Se você bloquear a tela,
sair da bancada ou tocar em **Parar**, a sessão termina e o arquivo
parcial fica disponível. Anote o motivo e preserve esse arquivo à parte.

## Exportação por USB

Depois de cada sessão, copie o comando exibido na tela ou transcreva-o
para o computador. Conecte o celular por USB e rode o comando em
`dados-locais/exp-04/acelerometro/`, fora do Git, com o `adb` do SDK no
PATH. No Windows, use o **Prompt de Comando** para o redirecionamento `>`.
Se o `adb` não estiver no PATH, substitua a primeira palavra pelo caminho
do `platform-tools/adb.exe`. Se houver outro dispositivo conectado,
especifique o Moto E7 com `adb -s <serial> exec-out ...`.
O botão **Copiar comando de exportação** copia o comando no celular. A
transferência do CSV ocorre ao executá-lo no computador.

Guarde os seis CSVs e o total anotado no repouso na pasta local. Preserve
anotações de interrupções e repetições junto com os arquivos. Avise quando
as sessões estiverem prontas para a conferência dos agregados.
