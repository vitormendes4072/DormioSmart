"""Extrai características locais de áudio das épocas alinhadas à PSG."""

from itertools import chain
import subprocess

import numpy as np
import pandas as pd
from scipy.signal import resample_poly

from psg_audio import blocos_microfone, casar_segmentos


TAXA = 48000
AMOSTRAS_EPOCA = 30 * TAXA
ZERO_CONTINUO = TAXA // 50  # Os mesmos 20 ms de um bloco de nível.
CONTEXTO = ZERO_CONTINUO
BANDAS = (("pot_008_06", 0.08, 0.60), ("pot_06_2", 0.60, 2),
          ("pot_2_8", 2, 8), ("pot_8_25", 8, 25))
SENSIVEIS = ("pot_2_8", "pot_8_25")
SAIDAS_NUCLEO = ("inconclusiva", "sem_respiracao", "detectada", "rpm")
MEL = tuple(f"mel_{estat}_{i}" for estat in ("media", "dp") for i in range(40))
ESTATISTICAS = ("nivel_medio", "nivel_dp", "p10", "p25", "p50", "p75", "p90", "iqr")
VARIACAO = ("delta_rpm", "delta_rpm_abs")
ENVELOPE = SAIDAS_NUCLEO + ESTATISTICAS + tuple(b[0] for b in BANDAS) + VARIACAO


def epocas_pcm(estudo, arquivos):
    """Monta janelas completas na grade da PSG, inclusive entre EDFs adjacentes."""
    pendente = np.empty(0, dtype="<i2")
    fim_anterior = None
    for cabecalho, caminho in arquivos:
        inicio = round((cabecalho.inicio - estudo.inicio).total_seconds() * TAXA)
        if inicio != fim_anterior:
            pendente = np.empty(0, dtype="<i2")
        for pcms in blocos_microfone(cabecalho, caminho):
            offset = inicio - len(pendente)
            inicio += len(pcms)
            dados = np.concatenate((pendente, pcms))
            pular = (-offset) % AMOSTRAS_EPOCA
            if pular >= len(dados):
                pendente = np.empty(0, dtype="<i2")
                continue
            for i in range(pular, len(dados) - AMOSTRAS_EPOCA + 1, AMOSTRAS_EPOCA):
                yield (offset + i) // TAXA, dados[i:i + AMOSTRAS_EPOCA]
            sobra = (len(dados) - pular) % AMOSTRAS_EPOCA
            pendente = dados[-sobra:] if sobra else np.empty(0, dtype="<i2")
        fim_anterior = inicio


def com_contexto(epocas):
    vazia = (None, np.empty(0, dtype="<i2"))
    anterior = atual = vazia
    for seguinte in chain(epocas, [vazia]):
        t, pcm = atual
        if t is not None:
            antes = anterior[1][-CONTEXTO:] if anterior[0] == t - 30 else vazia[1]
            depois = seguinte[1][:CONTEXTO] if seguinte[0] == t + 30 else vazia[1]
            yield t, np.concatenate((antes, pcm, depois)), len(antes)
        anterior, atual = atual, seguinte


def lacuna_digital(pcm, inicio, tamanho=AMOSTRAS_EPOCA):
    """Zeros exatos contínuos por ≥20 ms e com interseção com a época."""
    mascara = pcm == 0
    limites = np.flatnonzero(np.diff(mascara, prepend=False, append=False))
    a, b = limites[::2], limites[1::2]
    return bool(np.any((b - a >= ZERO_CONTINUO) & (b > inicio) & (a < inicio + tamanho)))


def reamostrar(pcm, inicio):
    # O contexto segue a fase da decimação e supera a meia largura do FIR.
    decimado = resample_poly(pcm.astype(np.float32), 1, 3)
    corte = decimado[inicio // 3:inicio // 3 + 480000]
    return np.rint(corte).clip(-32768, 32767).astype("<i2")


def executar_nucleo(processo, pcm):
    if len(pcm) != 480000:
        raise ValueError("Esperada uma época PCM16 completa")
    processo.stdin.write(pcm.tobytes())
    processo.stdin.flush()
    dados = processo.stdout.read(1502 * 4)
    if len(dados) != 1502 * 4:
        raise RuntimeError("O núcleo retornou uma época truncada")
    resultado = np.frombuffer(dados, dtype="<f4")
    return resultado[:1500], int(resultado[1500]), float(resultado[1501])


def caracterizar_envelope(nivel):
    p10, p25, p50, p75, p90 = np.percentile(nivel, [10, 25, 50, 75, 90])
    media = nivel.mean()
    janela = np.hanning(len(nivel))
    potencia = np.abs(np.fft.rfft((nivel - media) * janela)) ** 2 / (janela @ janela)
    potencia[1:-1] *= 2
    frequencias = np.fft.rfftfreq(len(nivel), 1 / 50)
    valores = [media, nivel.std(), p10, p25, p50, p75, p90, p75 - p25]
    for _, a, b in BANDAS:
        faixa = (frequencias >= a) & (frequencias < b if b < 25 else frequencias <= b)
        valores.append(potencia[faixa].sum() / len(nivel))
    return valores


FREQ_MEL = np.fft.rfftfreq(512, 1 / 16000)
BORDAS_MEL = 700 * np.expm1(np.linspace(0, np.log1p(8000 / 700), 42))
FILTROS_MEL = np.maximum(
    0, np.minimum(
        (FREQ_MEL - BORDAS_MEL[:-2, None]) / np.diff(BORDAS_MEL)[:-1, None],
        (BORDAS_MEL[2:, None] - FREQ_MEL) / np.diff(BORDAS_MEL)[1:, None],
    )
).astype(np.float32)
JANELA_MEL = np.hanning(400).astype(np.float32) / 32768


def caracterizar_mel(pcm):
    quadros = np.lib.stride_tricks.sliding_window_view(pcm, 400)[::160]
    potencia = np.abs(np.fft.rfft(quadros * JANELA_MEL, n=512, axis=1)) ** 2
    log_mel = np.log(np.maximum(potencia @ FILTROS_MEL.T, 1e-12))
    return np.r_[log_mel.mean(axis=0), log_mel.std(axis=0)]


def extrair(estudo, caminhos, comando):
    arquivos = casar_segmentos(estudo, caminhos)
    rotulos = dict(estudo.epocas)
    linhas = []
    excluidas = 0
    anteriores = None, np.nan
    vistas = set()
    with subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as processo:
        try:
            for t, pcm48, contexto in com_contexto(epocas_pcm(estudo, arquivos)):
                if t not in rotulos:
                    continue
                vistas.add(t)
                if lacuna_digital(pcm48, contexto):
                    excluidas += 1
                    continue
                pcm16 = reamostrar(pcm48, contexto)
                niveis, estado, rpm = executar_nucleo(processo, pcm16)
                anterior_t, anterior_rpm = anteriores
                delta = rpm - anterior_rpm if anterior_t == t - 30 else np.nan
                anteriores = t, rpm
                linha = [t, rotulos[t], estado == 0, estado == 1, estado == 2, rpm]
                linha.extend(caracterizar_envelope(niveis))
                linha.extend((delta, abs(delta)))
                linha.extend(caracterizar_mel(pcm16))
                linhas.append(linha)
        finally:
            processo.stdin.close()
        if processo.wait():
            raise RuntimeError("O núcleo terminou com erro")
    if vistas != rotulos.keys():
        raise ValueError("Algumas épocas pontuadas não correspondem a janelas do EDF")
    return pd.DataFrame(linhas, columns=("segundos", "estagio") + ENVELOPE + MEL), excluidas
