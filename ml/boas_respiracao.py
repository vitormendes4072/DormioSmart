"""Medidas por época da cinta torácica para o EXP-03."""

import math

import numpy as np
from scipy.signal import butter, find_peaks, periodogram, sosfiltfilt


TAXA = 256
SEGUNDOS_EPOCA = 30
BANDAS = ((0.08, 0.15), (0.15, 0.40), (0.40, 0.80))
COLUNAS_R = ("detectada", "rpm", "delta_rpm", "delta_rpm_abs")
COLUNAS_R_MAIS = ("cv_intervalos", "cv_proeminencias", "pot_008_015",
                  "pot_015_040", "pot_040_080")
FILTRO = butter(2, (0.08, 0.80), btype="bandpass", fs=TAXA, output="sos")


def cv(valores):
    media = valores.mean()
    return float(valores.std() / media) if media > 0 else math.nan


def medir_epoca(sinal):
    """Retorna detecção, rpm, dois CVs e três potências relativas."""
    sinal = np.asarray(sinal, dtype=np.float64)
    if sinal.shape != (SEGUNDOS_EPOCA * TAXA,):
        raise ValueError("Esperada uma época completa da cinta a 256 Hz")
    sem_medida = (False, math.nan, math.nan, math.nan, math.nan, math.nan, math.nan)
    if not np.all(np.isfinite(sinal)) or np.ptp(sinal) == 0:
        return sem_medida

    filtrado = sosfiltfilt(FILTRO, sinal - sinal.mean(), padlen=10 * TAXA)
    p5, p95 = np.percentile(filtrado, (5, 95))
    if p95 <= p5:
        return sem_medida
    picos, atributos = find_peaks(filtrado, distance=1.5 * TAXA, prominence=0.25 * (p95 - p5))
    intervalos = np.diff(picos) / TAXA
    if len(intervalos) >= 3:
        # Um décimo de rpm evita falsos cortes de fronteira pela grade da cinta.
        frequencia = round(60 / float(np.median(intervalos)), 1)
        detectada = 9 <= frequencia <= 24
        rpm = frequencia if detectada else math.nan
        cv_intervalos, cv_proeminencias = cv(intervalos), cv(atributos["prominences"])
    else:
        detectada, rpm, cv_intervalos, cv_proeminencias = sem_medida[:4]

    f, potencia = periodogram(filtrado, fs=TAXA, window="hann")
    partes = [potencia[(f >= a) & (f < b if b < 0.80 else f <= b)].sum() for a, b in BANDAS]
    total = sum(partes)
    relativas = [float(p / total) if total > 0 else math.nan for p in partes]
    return detectada, rpm, cv_intervalos, cv_proeminencias, *relativas
