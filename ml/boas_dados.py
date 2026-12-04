"""Leitura da versão 1.1.3 da BOAS, restrita à cinta e ao hipnograma humano."""

import csv
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import io
from pathlib import Path
import re
import time
from urllib.request import urlopen

import numpy as np

from boas_respiracao import SEGUNDOS_EPOCA, TAXA


VERSAO = "1.1.3"
METADADOS = f"https://raw.githubusercontent.com/OpenNeuroDatasets/ds005555/{VERSAO}/"
DOWNLOAD = f"https://openneuro.org/crn/datasets/ds005555/snapshots/{VERSAO}/files/"
HUMANO = {0: "Wake", 1: "NonREM1", 2: "NonREM2", 3: "NonREM3", 4: "REM", 8: None}
AMOSTRAS_EPOCA = TAXA * SEGUNDOS_EPOCA


def ler_tsv(texto):
    return list(csv.DictReader(io.StringIO(texto), delimiter="\t"))


def metadado(relativo):
    with urlopen(METADADOS + relativo, timeout=30) as resposta:
        return resposta.read().decode("utf-8-sig")


def prefixo(noite):
    if not re.fullmatch(r"sub-\d+", noite):
        raise ValueError("Identificador de sessão inválido")
    return f"{noite}/eeg/{noite}_task-Sleep_acq-psg"


def ler_hipnograma(texto):
    """Valida a grade em segundos contra os índices inclusivos, a partir de 1."""
    epocas = []
    for i, linha in enumerate(ler_tsv(texto)):
        inicio = i * AMOSTRAS_EPOCA
        if (
            Decimal(linha["onset"]) != i * SEGUNDOS_EPOCA
            or Decimal(linha["duration"]) != SEGUNDOS_EPOCA
            or Decimal(linha["begsample"]) != inicio + 1
            or Decimal(linha["endsample"]) != inicio + AMOSTRAS_EPOCA
        ):
            raise ValueError("Grade temporal ou índices do hipnograma divergentes")
        codigo = Decimal(linha["stage_hum"])
        if codigo not in HUMANO:
            raise ValueError("Estágio humano não reconhecido")
        epocas.append(HUMANO[codigo])
    if not epocas:
        raise ValueError("Hipnograma humano vazio")
    return tuple(epocas)


@dataclass(frozen=True)
class Cabecalho:
    tamanho: int
    registros: int
    segundos: Decimal
    amostras: tuple[int, ...]
    thor: int
    anotacao: int | None

    @property
    def total_thor(self):
        return self.registros * self.amostras[self.thor]


def ler_cabecalho(caminho: Path, canal=b"PSG_THOR"):
    with caminho.open("rb") as f:
        fixo = f.read(256)
        if len(fixo) != 256 or fixo[:8].strip() != b"0":
            raise ValueError("Cabeçalho EDF inválido")
        campos = int(fixo[252:256])
        tamanho = int(fixo[184:192])
        registros = int(fixo[236:244])
        segundos = Decimal(fixo[244:252].decode("ascii").strip())
        variante = fixo[192:236].strip()
        if campos <= 0 or tamanho != 256 * (campos + 1) or registros <= 0 or segundos <= 0:
            raise ValueError("Dimensões EDF inconsistentes")
        if variante.startswith(b"EDF+D"):
            raise ValueError("EDF descontínuo sem relógio verificável neste leitor")
        sinais = f.read(campos * 256)
    if len(sinais) + 256 != tamanho:
        raise ValueError("Cabeçalho EDF truncado")
    rotulos = [sinais[16 * i:16 * (i + 1)].strip() for i in range(campos)]
    if rotulos.count(canal) != 1:
        raise ValueError(f"Esperada apenas uma cinta {canal.decode('ascii')}")
    amostras = tuple(int(sinais[216 * campos + 8 * i:216 * campos + 8 * (i + 1)])
                     for i in range(campos))
    thor = rotulos.index(canal)
    if min(amostras) <= 0 or amostras[thor] != TAXA * segundos:
        raise ValueError("A taxa da cinta diverge dos 256 Hz dos metadados")
    if caminho.stat().st_size != tamanho + 2 * registros * sum(amostras):
        raise ValueError("Tamanho do EDF diverge do cabeçalho")
    anotacao = rotulos.index(b"EDF Annotations") if b"EDF Annotations" in rotulos else None
    if variante.startswith(b"EDF+C") and anotacao is None:
        raise ValueError("EDF+ contínuo sem canal de controle do relógio")
    return Cabecalho(tamanho, registros, segundos, amostras, thor, anotacao)


def ler_cinta(caminho, epocas, duracao_bids, *, canal=b"PSG_THOR", fisico=False):
    cab = ler_cabecalho(caminho, canal)
    if cab.registros * cab.segundos != Decimal(str(duracao_bids)):
        raise ValueError("Duração do EDF diverge de RecordingDuration")
    if len(epocas) != cab.total_thor // AMOSTRAS_EPOCA:
        raise ValueError("Quantidade de épocas completas não coincide com o EDF")
    registros = np.memmap(caminho, dtype="<i2", mode="r", offset=cab.tamanho,
                         shape=(cab.registros, sum(cab.amostras)))
    try:
        if cab.anotacao is not None:
            a = sum(cab.amostras[:cab.anotacao])
            b = a + cab.amostras[cab.anotacao]
            for i, linha in enumerate(registros[:, a:b]):
                primeiro_tal = linha.tobytes().split(b"\x14", 1)[0]
                if not primeiro_tal.startswith((b"+", b"-")):
                    raise ValueError("EDF+ sem TAL de relógio")
                if Decimal(primeiro_tal.decode("ascii")) != i * cab.segundos:
                    raise ValueError("Relógio EDF+ diverge do zero ou da grade de amostras BIDS")
        a = sum(cab.amostras[:cab.thor])
        b = a + cab.amostras[cab.thor]
        cinta = registros[:, a:b].copy().reshape(-1)
    finally:
        del registros

    if fisico:
        # EDF guarda os campos por coluna de cabeçalho, depois por canal.
        n = len(cab.amostras)
        with caminho.open("rb") as f:
            def campo(offset):
                f.seek(256 + offset * n + 8 * cab.thor)
                return f.read(8).strip()

            unidade = campo(96)
            fis_min, fis_max, dig_min, dig_max = (
                float(campo(offset)) for offset in (104, 112, 120, 128)
            )
        multiplicador = {b"V": 1e6, b"mV": 1e3, b"uV": 1}.get(unidade)
        if (multiplicador is None or not np.isfinite([fis_min, fis_max, dig_min, dig_max]).all()
                or fis_max <= fis_min or dig_max <= dig_min):
            raise ValueError("Escala ou unidade física EDF inválida para a cinta")
        cinta = (fis_min + (cinta.astype(float) - dig_min)
                 * (fis_max - fis_min) / (dig_max - dig_min)) * multiplicador
    return cab, cinta


def baixar_edf(noite, destino: Path, *, prefixo_edf=prefixo):
    """Recupera um arquivo do snapshot e confere seu ponteiro git-annex."""
    rel = prefixo_edf(noite) + "_eeg.edf"
    ponteiro = metadado(rel).strip().rsplit("/", 1)[-1]
    partes = re.fullmatch(r"SHA256E-s(\d+)--([0-9a-f]{64})\.edf", ponteiro)
    if not partes:
        raise ValueError("Ponteiro sem SHA-256 e tamanho verificáveis")
    destino.mkdir(exist_ok=True, parents=True)
    arquivo = destino / f"{noite}.edf"
    parcial = arquivo.with_suffix(".edf.part")
    if any(p not in {arquivo, parcial} for p in destino.iterdir()):
        raise ValueError("Outra noite bruta ainda está presente")
    if not arquivo.exists():
        try:
            for tentativa in range(3):
                try:
                    with urlopen(DOWNLOAD + rel.replace("/", ":"), timeout=60) as resposta:
                        with parcial.open("wb") as f:
                            while bloco := resposta.read(1024 * 1024):
                                f.write(bloco)
                    break
                except OSError:
                    if tentativa == 2:
                        raise
                    time.sleep(5 * (tentativa + 1))
            parcial.replace(arquivo)
        finally:
            parcial.unlink(missing_ok=True)
    with arquivo.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if arquivo.stat().st_size != int(partes[1]) or digest != partes[2]:
        arquivo.unlink()
        raise ValueError("Tamanho ou SHA-256 diverge do snapshot")
    return arquivo
