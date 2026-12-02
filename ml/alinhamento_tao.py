"""Sondagem local de alinhamento Tao V5, sem consultar o hipnograma."""

import argparse
import json
from pathlib import Path
import wave

import numpy as np


DESLOCAMENTOS = np.arange(-7200, 21601)
MIN_EVENTOS = 30
PERMUTACOES = 999
SEMENTE = 20261202
TIPOS = {"osa", "csa", "msa", "hypo"}


def ler_eventos(caminho):
    anotacao = json.loads(caminho.read_text(encoding="utf-8"))
    eventos = [
        ((evento["evnet_start"] - anotacao["record_start"]) % 86400,
         evento["event_duration"])
        for evento in anotacao["events"]
        if evento["event_type"] in TIPOS and evento["event_duration"] >= 4
    ]
    if len(eventos) < MIN_EVENTOS:
        raise ValueError("Poucos eventos elegíveis para a checagem")
    return np.rint(eventos).astype(np.int64).T


def ler_envelope(caminho):
    niveis = []
    with wave.open(str(caminho), "rb") as audio:
        if audio.getnchannels() != 1 or audio.getsampwidth() != 2:
            raise ValueError("Esperado WAV mono PCM16")
        taxa = audio.getframerate()
        while bloco := audio.readframes(taxa * 60):
            pcm = np.frombuffer(bloco, dtype="<i2")
            completos = len(pcm) // taxa * taxa
            janelas = pcm[:completos].reshape(-1, taxa).astype(np.float64)
            potencia = np.square(janelas / 32768).mean(axis=1)
            niveis.append(10 * np.log10(np.maximum(potencia, 1e-12)))
    return np.concatenate(niveis)


def escores(envelope, inicios, duracoes, deslocamentos):
    acumulado = np.r_[0.0, np.cumsum(envelope)]
    soma = np.zeros(len(deslocamentos))
    contagem = np.zeros(len(deslocamentos), dtype=int)
    for inicio, duracao in zip(inicios, duracoes):
        comeco = inicio - deslocamentos
        fim = comeco + duracao
        dentro = (comeco >= 5) & (fim + 5 <= len(envelope))
        comeco, fim = comeco[dentro], fim[dentro]
        meio = comeco + duracao // 2
        antes = (acumulado[comeco] - acumulado[comeco - 5]) / 5
        depois = (acumulado[fim + 5] - acumulado[fim]) / 5
        durante = (acumulado[fim] - acumulado[meio]) / (fim - meio)
        soma[dentro] += (antes + depois) / 2 - durante
        contagem[dentro] += 1
    media = np.full(len(deslocamentos), -np.inf)
    np.divide(soma, contagem, out=media, where=contagem >= MIN_EVENTOS)
    return media, contagem


def avaliar(envelope, inicios, duracoes, deslocamentos=DESLOCAMENTOS, n=PERMUTACOES):
    observado, contagem = escores(envelope, inicios, duracoes, deslocamentos)
    indice = int(observado.argmax())
    pico = float(observado[indice])
    distancia = np.abs(deslocamentos - deslocamentos[indice])
    concorrente = float(observado[distancia > 5].max())
    if not np.isfinite(concorrente):
        raise ValueError("Cobertura insuficiente para comparar picos")
    meia_altura = (pico + concorrente) / 2
    esquerda = direita = indice
    while esquerda > 0 and observado[esquerda - 1] >= meia_altura:
        esquerda -= 1
    while direita + 1 < len(observado) and observado[direita + 1] >= meia_altura:
        direita += 1

    # Uma rotação aleatória por hora mantém volume local, durações e
    # espaçamento circular dos inícios. O nulo repete a busca inteira.
    rng = np.random.default_rng(SEMENTE)
    horas, hora_por_evento = np.unique(inicios // 3600, return_inverse=True)
    excedencias = 0
    for _ in range(n):
        rotacao = rng.integers(0, 3600, size=len(horas))
        permutados = (inicios + rotacao[hora_por_evento]) % 3600 + inicios // 3600 * 3600
        nulo, _ = escores(envelope, permutados, duracoes, deslocamentos)
        excedencias += nulo.max() >= pico

    largura = int(deslocamentos[direita] - deslocamentos[esquerda] + 1)
    margem = pico - concorrente
    p = float((1 + excedencias) / (n + 1))
    alinhado = (
        0 < esquerda <= direita < len(observado) - 1
        and pico >= 1
        and largura <= 7
        and margem >= max(0.5, 0.20 * abs(concorrente))
        and p <= 0.01
    )
    return {
        "deslocamento_s": int(deslocamentos[indice]),
        "eventos_no_pico": int(contagem[indice]),
        "pico_db": pico,
        "concorrente_db": concorrente,
        "margem_db": margem,
        "largura_s": largura,
        "p": p,
        "alinhado": bool(alinhado),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path)
    parser.add_argument("anotacao", type=Path)
    args = parser.parse_args()
    print(json.dumps(avaliar(ler_envelope(args.wav), *ler_eventos(args.anotacao)), indent=2))


if __name__ == "__main__":
    main()
