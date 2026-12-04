"""Relógio EDF e alinhamento por movimento, sem consultar etiquetas de estágio."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
from scipy.signal import butter, correlate, sosfiltfilt

TAXA_ENVELOPE = 8
BUSCA_S = 30
CORRELACAO_MINIMA = 0.20
MARGEM_DO_PICO = 0.05
DISTANCIA_PICOS_S = 2
DESLOCAMENTO_MAX_S = 1
DERIVA_MAX_S_H = 1
RESIDUO_MAX_S = 0.5
EEG_FAIXA = ("HB_1", "HB_2")
EEG_PSG = ("PSG_F3", "PSG_F4")
EOG_DUPLO = ("PSG_EOGL", "PSG_EOGR")
EOG_PSG = ("PSG_EOG", *EOG_DUPLO)
BANDA_OCULAR_HZ = (0.5, 10)


@dataclass(frozen=True)
class Sinal:
    valores: np.ndarray
    taxa: float
    unidade: str


@dataclass(frozen=True)
class Registro:
    inicio: datetime
    duracao: float
    sinais: dict[str, Sinal]


def ler_edf(caminho: Path, obrigatorios, opcionais=()):
    with caminho.open("rb") as arquivo:
        fixo = arquivo.read(256)
        if len(fixo) != 256 or fixo[:8].strip() != b"0":
            raise ValueError("Cabeçalho EDF inválido")
        canais = int(fixo[252:256])
        tamanho = int(fixo[184:192])
        registros = int(fixo[236:244])
        periodo = Decimal(fixo[244:252].decode("ascii").strip())
        variante = fixo[192:236].strip()
        if canais <= 0 or tamanho != 256 * (canais + 1) or registros <= 0 or periodo <= 0:
            raise ValueError("Dimensões EDF inválidas")
        if variante.startswith(b"EDF+D"):
            raise ValueError("EDF descontínuo")
        inicio = datetime.strptime(fixo[168:184].decode("ascii"), "%d.%m.%y%H.%M.%S")
        campos = arquivo.read(canais * 256)
    if len(campos) + 256 != tamanho:
        raise ValueError("Cabeçalho EDF truncado")

    def campo(offset, largura, indice):
        posicao = offset * canais + largura * indice
        return campos[posicao:posicao + largura].strip()

    nomes = [campo(0, 16, i).decode("ascii") for i in range(canais)]
    for nome in obrigatorios:
        if nomes.count(nome) != 1:
            raise ValueError("Canal obrigatório ausente ou duplicado")
    por_registro = [int(campo(216, 8, i)) for i in range(canais)]
    if min(por_registro) <= 0 or caminho.stat().st_size != tamanho + 2 * registros * sum(por_registro):
        raise ValueError("Número de amostras diverge do tamanho do arquivo")
    limites = np.r_[0, np.cumsum(por_registro)]
    bruto = np.memmap(caminho, dtype="<i2", mode="r", offset=tamanho,
                     shape=(registros, int(limites[-1])))
    sinais = {}
    try:
        if variante.startswith(b"EDF+C") and "EDF Annotations" not in nomes:
            raise ValueError("EDF+C sem relógio")
        if "EDF Annotations" in nomes:
            i = nomes.index("EDF Annotations")
            for j, linha in enumerate(bruto[:, limites[i]:limites[i + 1]]):
                tal = linha.tobytes().split(b"\x14", 1)[0]
                if not tal.startswith((b"+", b"-")) or Decimal(tal.decode("ascii")) != j * periodo:
                    raise ValueError("Relógio EDF+ diverge da grade de amostras")
        for nome in (*obrigatorios, *opcionais):
            if nome not in nomes:
                continue
            i = nomes.index(nome)
            fis_min, fis_max, dig_min, dig_max = (float(campo(p, 8, i)) for p in (104, 112, 120, 128))
            if not np.isfinite([fis_min, fis_max, dig_min, dig_max]).all() or not (
                fis_min < fis_max and dig_min < dig_max
            ):
                raise ValueError("Escala EDF inválida")
            dados = bruto[:, limites[i]:limites[i + 1]].astype(np.float32).reshape(-1)
            dados -= dig_min
            dados *= (fis_max - fis_min) / (dig_max - dig_min)
            dados += fis_min
            sinais[nome] = Sinal(dados, float(por_registro[i] / periodo),
                                 campo(96, 8, i).decode("latin-1"))
    finally:
        del bruto
    return Registro(inicio, float(registros * periodo), sinais)


def envelope(amostras, taxa, corte):
    """Energia em blocos de 125 ms, com saturação no percentil 99,9."""
    bloco = int(taxa / TAXA_ENVELOPE)
    if bloco * TAXA_ENVELOPE != taxa:
        raise ValueError("Taxa incompatível com o envelope de alinhamento")
    filtro = butter(2, corte, btype="highpass", fs=taxa, output="sos")
    filtrado = sosfiltfilt(filtro, np.atleast_2d(amostras), axis=-1)
    n = filtrado.shape[-1] // bloco
    rms = np.sqrt(np.square(filtrado[:, :n * bloco].reshape(len(filtrado), n, bloco)).sum(axis=0).mean(axis=1))
    return np.minimum(rms, np.percentile(rms, 99.9))


def medir_atrasos(psg, faixa, diferenca_cabecalho_s):
    """Atraso positivo indica que a amostra da faixa ocorre mais tarde na PSG."""
    centro = round(diferenca_cabecalho_s * TAXA_ENVELOPE)
    raio = BUSCA_S * TAXA_ENVELOPE
    limite_inicio = max(0, -centro) + raio
    limite_fim = min(len(faixa), len(psg) - centro) - raio
    bordas = np.linspace(limite_inicio, limite_fim, 4, dtype=int)
    tercos = []
    for terco, (ini, fim) in enumerate(zip(bordas[:-1], bordas[1:], strict=True), 1):
        if fim - ini < 300 * TAXA_ENVELOPE:
            raise ValueError("Sobreposição insuficiente para três âncoras")
        a = faixa[ini:fim].astype(float)
        a -= a.mean()
        b = psg[ini + centro - raio:fim + centro + raio].astype(float)
        b -= b.mean()
        cruzada = correlate(b, a, mode="valid", method="fft")
        soma = np.r_[0.0, np.cumsum(b)]
        soma2 = np.r_[0.0, np.cumsum(b * b)]
        n = len(a)
        variacao = soma2[n:] - soma2[:-n] - (soma[n:] - soma[:-n]) ** 2 / n
        norma = np.sqrt(np.dot(a, a) * np.maximum(variacao, 0))
        r = np.divide(cruzada, norma, out=np.zeros_like(cruzada), where=norma > 0)
        pico = int(np.argmax(r))
        distantes = np.abs(np.arange(len(r)) - pico) >= DISTANCIA_PICOS_S * TAXA_ENVELOPE
        margem = float(r[pico] - max(r[distantes]))
        borda = pico in (0, len(r) - 1)
        tercos.append({
            "terco": terco,
            "tempo_central_h": (ini + fim) / (2 * TAXA_ENVELOPE * 3600),
            "atraso_candidato_s": (centro + pico - raio) / TAXA_ENVELOPE,
            "pico": float(r[pico]),
            "margem": margem,
            "borda": borda,
            "valido": bool(not borda and r[pico] >= CORRELACAO_MINIMA and margem >= MARGEM_DO_PICO),
        })
    if not all(t["valido"] for t in tercos):
        return {"tercos": tercos, "passou": False, "motivo": "Pico insuficiente ou ambíguo"}
    tempos = [t["tempo_central_h"] for t in tercos]
    atrasos = [t["atraso_candidato_s"] for t in tercos]
    deriva, inicio = np.polyfit(tempos, atrasos, 1)
    residuo = float(max(abs(np.array(atrasos) - np.polyval([deriva, inicio], tempos))))
    return {
        "atraso_inicial_s": float(inicio),
        "deriva_s_h": float(deriva),
        "residuo_maximo_s": residuo,
        "correlacao_minima": min(t["pico"] for t in tercos),
        "tercos": tercos,
        "passou": bool(abs(inicio) <= DESLOCAMENTO_MAX_S and abs(deriva) <= DERIVA_MAX_S_H
                       and residuo <= RESIDUO_MAX_S),
    }


def atrasos_por_terco(psg, faixa, diferenca_cabecalho_s):
    """Interface do piloto de 03/12, que rejeitava o primeiro pico inválido."""
    resultado = medir_atrasos(psg, faixa, diferenca_cabecalho_s)
    for t in resultado["tercos"]:
        if not t["valido"]:
            borda = "sim" if t["borda"] else "não"
            raise ValueError(f"Terço {t['terco']}: pico {t['pico']:.3f}, margem {t['margem']:.3f}, "
                             f"borda da busca: {borda}")
    return resultado


def energia_ocular(sinal):
    bloco = int(sinal.taxa / TAXA_ENVELOPE)
    if bloco <= 0 or bloco * TAXA_ENVELOPE != sinal.taxa:
        raise ValueError("Taxa incompatível com blocos de 125 ms")
    filtro = butter(2, BANDA_OCULAR_HZ, btype="bandpass", fs=sinal.taxa, output="sos")
    filtrado = sosfiltfilt(filtro, sinal.valores)
    rms2 = np.dot(filtrado, filtrado) / len(filtrado)
    if not np.isfinite(rms2) or rms2 <= 0:
        raise ValueError("Canal ocular ou frontal sem energia na banda")
    n = len(filtrado) // bloco
    return np.square(filtrado[:n * bloco].reshape(n, bloco)).mean(axis=1) / rms2


def energia_media(sinais, nomes):
    return np.mean([energia_ocular(sinais[nome]) for nome in nomes], axis=0)


def limitar_envelope(energia):
    rms = np.sqrt(energia)
    return np.minimum(rms, np.percentile(rms, 99.9))


def alinhar_eeg(faixa, psg):
    eog = ("PSG_EOG",) if "PSG_EOG" in psg.sinais else EOG_DUPLO
    if not all(nome in psg.sinais for nome in eog):
        raise ValueError("Configuração de EOG obrigatória ausente")
    e_faixa = energia_media(faixa.sinais, EEG_FAIXA)
    e_frontal = energia_media(psg.sinais, EEG_PSG)
    e_eog = energia_media(psg.sinais, eog)
    inicio = (faixa.inicio - psg.inicio).total_seconds()
    resultado = medir_atrasos(limitar_envelope((e_frontal + e_eog) / 2),
                               limitar_envelope(e_faixa), inicio)
    return {"canais_eog": list(eog), **resultado}


def medir_ancoras_secundarias(faixa, psg, eixos):
    inicio = (faixa.inicio - psg.inicio).total_seconds()
    env_faixa = envelope([faixa.sinais[e].valores for e in eixos], faixa.sinais[eixos[0]].taxa, 0.8)
    resultados = {}
    for nome, corte in (("PSG_THOR", 0.8), ("PSG_EMG", 15)):
        sinal = psg.sinais.get(nome)
        if sinal is None:
            resultados[nome] = {"motivo": "Canal ausente"}
            continue
        try:
            resultados[nome] = medir_atrasos(envelope(sinal.valores, sinal.taxa, corte), env_faixa, inicio)
        except ValueError as erro:
            resultados[nome] = {"motivo": str(erro)}
    return resultados


def alinhar(faixa, psg, eixos):
    taxas = {faixa.sinais[eixo].taxa for eixo in eixos}
    if len(taxas) != 1:
        raise ValueError("Eixos com taxas diferentes")
    taxa, = taxas
    cabecalho = (faixa.inicio - psg.inicio).total_seconds()
    env_faixa = envelope([faixa.sinais[eixo].valores for eixo in eixos], taxa, 0.8)
    falhas = []
    for ancora, corte in (("PSG_THOR", 0.8), ("PSG_EMG", 15)):
        if ancora not in psg.sinais:
            continue
        sinal = psg.sinais[ancora]
        try:
            resultado = atrasos_por_terco(envelope(sinal.valores, sinal.taxa, corte), env_faixa, cabecalho)
        except ValueError as erro:
            falhas.append(f"{ancora}: {erro}")
            continue
        return {"ancora": ancora, **resultado}
    raise ValueError("Nenhuma âncora independente convincente nos três terços. "
                     + " / ".join(falhas))
