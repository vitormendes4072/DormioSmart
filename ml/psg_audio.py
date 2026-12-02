"""Leitura local de RML e EDF para o EXP-03."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np


ESTAGIOS = {"Wake", "NonREM1", "NonREM2", "NonREM3", "REM", "NotScored"}


@dataclass(frozen=True)
class Segmento:
    inicio: datetime
    segundos: float


@dataclass(frozen=True)
class Estudo:
    inicio: datetime
    segmentos: tuple[Segmento, ...]
    epocas: tuple[tuple[int, str], ...]


def ler_rml(caminho: Path) -> Estudo:
    raiz = ET.parse(caminho).getroot()
    sessoes = raiz.findall("./{*}Acquisition/{*}Sessions/{*}Session")
    if len(sessoes) != 1:
        raise ValueError("Esperada uma sessão no RML")
    sessao = sessoes[0]
    inicio = datetime.fromisoformat(sessao.findtext("./{*}RecordingStart"))
    duracao = float(sessao.findtext("./{*}Duration"))
    segmentos = tuple(
        Segmento(datetime.fromisoformat(no.findtext("./{*}StartTime")),
                 float(no.findtext("./{*}Duration")))
        for no in sessao.findall("./{*}Segments/{*}Segment")
    )
    if not segmentos or segmentos[0].inicio != inicio:
        raise ValueError("Origem da sessão e do primeiro segmento divergem")
    limites = [((s.inicio - inicio).total_seconds(), s.segundos) for s in segmentos]
    if any(t < 0 or d <= 0 or t + d > duracao for t, d in limites):
        raise ValueError("Segmento fora da sessão")
    if any(a + da > b for (a, da), (b, _) in zip(limites, limites[1:])):
        raise ValueError("Segmentos sobrepostos ou fora de ordem")

    estadios = raiz.findall("./{*}ScoringData/{*}StagingData/{*}UserStaging/*/{*}Stage")
    if not estadios:
        raise ValueError("RML sem UserStaging")
    marcas = [(float(e.attrib["Start"]), e.attrib["Type"]) for e in estadios]
    if any(tipo not in ESTAGIOS or t < 0 or t % 30 for t, tipo in marcas):
        raise ValueError("Estágio fora da grade de 30 s ou tipo desconhecido")
    if any(a >= b for (a, _), (b, _) in zip(marcas, marcas[1:])):
        raise ValueError("Estágios duplicados ou fora de ordem")

    # Unir segmentos adjacentes preserva a grade de PSG na virada de arquivo.
    cobertura = []
    for offset, segundos in limites:
        if cobertura and cobertura[-1][1] == offset:
            cobertura[-1] = (cobertura[-1][0], offset + segundos)
        else:
            cobertura.append((offset, offset + segundos))
    epocas = []
    fins = [t for t, _ in marcas[1:]] + [duracao]
    for (t, tipo), fim in zip(marcas, fins):
        if tipo == "NotScored":
            continue
        for inicio_epoca in range(int(t), int(min(fim, duracao)) - 29, 30):
            if any(a <= inicio_epoca and inicio_epoca + 30 <= b for a, b in cobertura):
                epocas.append((inicio_epoca, tipo))
    return Estudo(inicio, segmentos, tuple(epocas))


@dataclass(frozen=True)
class CabecalhoEDF:
    inicio: datetime
    bytes_cabecalho: int
    registros: int
    segundos_registro: float
    amostras: tuple[int, ...]
    microfone: int

    @property
    def segmento(self):
        return Segmento(self.inicio, self.registros * self.segundos_registro)


def ler_cabecalho_edf(caminho: Path) -> CabecalhoEDF:
    with caminho.open("rb") as arquivo:
        fixo = arquivo.read(256)
        if (len(fixo) != 256 or fixo[:8].strip() != b"0"
                or fixo[192:236].strip() not in {b"", b"EDF"}):
            raise ValueError("Esperado EDF contínuo clássico")
        canais = int(fixo[252:256])
        bytes_cabecalho = int(fixo[184:192])
        registros = int(fixo[236:244])
        segundos_registro = float(fixo[244:252])
        if canais <= 0 or bytes_cabecalho != 256 * (1 + canais):
            raise ValueError("Tamanho de cabeçalho inválido")
        if registros <= 0 or segundos_registro <= 0:
            raise ValueError("Grade EDF inválida")
        sinais = arquivo.read(256 * canais)
    if len(sinais) != 256 * canais:
        raise ValueError("Cabeçalho EDF truncado")
    rotulos = tuple(sinais[i * 16:(i + 1) * 16].strip() for i in range(canais))
    ambiente = [i for i, rotulo in enumerate(rotulos) if rotulo in {b"Microphone", b"Mic"}]
    if len(ambiente) != 1 or not any(r.startswith(b"EEG ") for r in rotulos):
        raise ValueError("EDF sem canal ambiente único e canais de PSG")
    inicio = datetime.strptime(fixo[168:184].decode("ascii"), "%d.%m.%y%H.%M.%S")
    amostras = tuple(int(sinais[216 * canais + 8 * i:216 * canais + 8 * (i + 1)])
                     for i in range(canais))
    microfone = ambiente[0]
    if amostras[microfone] != 48000 * segundos_registro or min(amostras) <= 0:
        raise ValueError("Esperado Microphone a 48 kHz")
    if caminho.stat().st_size != bytes_cabecalho + 2 * registros * sum(amostras):
        raise ValueError("Tamanho EDF diverge da grade declarada")
    return CabecalhoEDF(inicio, bytes_cabecalho, registros, segundos_registro, amostras, microfone)


def casar_segmentos(estudo, caminhos):
    arquivos = sorted(((ler_cabecalho_edf(p), p) for p in caminhos), key=lambda par: par[0].inicio)
    if tuple(c.segmento for c, _ in arquivos) != estudo.segmentos:
        raise ValueError("Início, extensão ou ordem do EDF diverge do relógio do RML")
    return arquivos


def blocos_microfone(cabecalho, caminho):
    fatia_inicio = sum(cabecalho.amostras[:cabecalho.microfone])
    fatia_fim = fatia_inicio + cabecalho.amostras[cabecalho.microfone]
    dados = np.memmap(caminho, dtype="<i2", mode="r", offset=cabecalho.bytes_cabecalho,
                      shape=(cabecalho.registros, sum(cabecalho.amostras)))
    por_bloco = max(1, int(30 / cabecalho.segundos_registro))
    for i in range(0, cabecalho.registros, por_bloco):
        yield np.ravel(dados[i:i + por_bloco, fatia_inicio:fatia_fim])


def sortear(pasta, quantidade=25):
    elegiveis = [
        caminho.stem
        for caminho in sorted(pasta.glob("*.rml"))
        if sum(estagio == "REM" for _, estagio in ler_rml(caminho).epocas) >= 20
    ]
    if len(elegiveis) < quantidade:
        raise ValueError("Menos participantes elegíveis que o tamanho da amostra")
    rng = np.random.Generator(np.random.PCG64(20261202))
    escolhidos = rng.choice(elegiveis, size=quantidade, replace=False).tolist()
    return len(elegiveis), escolhidos
