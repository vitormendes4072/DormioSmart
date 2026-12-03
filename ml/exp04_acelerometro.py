"""Analisa CSVs da bancada e salva as curvas e figuras somente na pasta local."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import butter, periodogram, sosfiltfilt


TAXA = 50
BANDA = (0.1, 0.5)
JANELA = 30
AMOSTRAS = TAXA * JANELA
GRADE = np.arange(300 * TAXA) / TAXA
RITMOS = {"12a": 12, "15a": 15, "15b": 15, "12b": 12}
MODOS = (*RITMOS, "repouso", "vazio")


def ler_csv(caminho, modo):
    dados = pd.read_csv(caminho, encoding="utf-8-sig")
    if dados.empty or not dados["sessao"].eq(modo).all():
        raise ValueError(f"CSV vazio ou sessão divergente: {modo}")
    tempo = dados["t_us"].to_numpy(dtype=float) / 1e6
    z = dados["z_m_s2"].to_numpy(dtype=float)
    sensor = dados["sensor_ns"].to_numpy(dtype=np.int64)
    resolucao = dados["resolucao_m_s2"].to_numpy(dtype=float)
    if (not np.isfinite([tempo, z, resolucao]).all() or (tempo < 0).any()
            or (tempo >= 300).any() or not np.all(resolucao == resolucao[0])):
        raise ValueError(f"Amostras ou resolução inválidas: {modo}")
    fim = dados["fim"].unique()
    if len(fim) != 1:
        raise ValueError(f"CSV tem mais de um encerramento: {modo}")
    invalidas = np.zeros(10, dtype=bool)
    for i in np.flatnonzero((np.diff(tempo) <= 0) | (np.diff(sensor) <= 0)):
        a, b = sorted((int(tempo[i] // JANELA), int(tempo[i + 1] // JANELA)))
        invalidas[a:b + 1] = True
    tempos, primeiros = np.unique(tempo, return_index=True)
    return tempos, z[primeiros], float(resolucao[0]), fim[0], invalidas


def curva_filtrada(tempo, sinal, grade, taxa):
    """Interpola apenas em trechos sem lacuna e filtra cada trecho em fase zero."""
    curva = np.full(grade.shape, np.nan)
    filtro = butter(2, BANDA, fs=taxa, btype="bandpass", output="sos")
    cortes = np.flatnonzero(np.diff(tempo) > 0.100 + 1e-9) + 1
    for bloco in np.split(np.arange(len(tempo)), cortes):
        if len(bloco) < 2:
            continue
        t, x = tempo[bloco], sinal[bloco]
        dentro = (grade >= t[0]) & (grade <= t[-1])
        if dentro.sum() <= taxa:
            continue
        y = np.interp(grade[dentro], t, x)
        curva[dentro] = sosfiltfilt(filtro, y - y.mean())
    return curva


def potencia(curva):
    pos = np.flatnonzero(np.isfinite(curva))
    inteira = np.interp(np.arange(len(curva)), pos, curva[pos])
    return periodogram(inteira, fs=TAXA, window="hann", nfft=8 * len(curva), detrend="constant")


def examinar_janelas(tempo, curva, invalidas):
    janelas = []
    for i, sinal in enumerate(curva.reshape(10, AMOSTRAS)):
        a, b = i * JANELA, (i + 1) * JANELA
        t = tempo[(tempo >= a) & (tempo < b)]
        lacuna = np.diff(np.r_[a, t, b]).max()
        cobertura = min(np.isfinite(sinal).mean(), np.minimum(np.diff(t), 1 / TAXA).sum() / JANELA)
        valida = not invalidas[i] and lacuna <= 0.100 + 1e-9 and cobertura >= 0.95
        janelas.append({"cobertura": cobertura, "maior_lacuna_s": lacuna,
                        "ordem_invalida": bool(invalidas[i]),
                        "espectro": potencia(sinal) if valida else None})
    return janelas


def pico(espectro):
    f, p = espectro
    faixa = (f >= BANDA[0]) & (f <= BANDA[1])
    return f[faixa][np.argmax(p[faixa])]


def energia(espectro, centro):
    f, p = espectro
    dentro = np.abs(f - centro) <= 1 / JANELA + 1e-9
    return float(p[dentro].sum() * (f[1] - f[0]))


def avaliar_picos(janelas, controle, ritmo=None, negativo=False):
    medidas = []
    for i, janela in enumerate(janelas):
        atual = janela["espectro"]
        refs = [c["espectro"] for j, c in enumerate(controle) if not negativo or i != j]
        registro = {k: v for k, v in janela.items() if k != "espectro"}
        registro.update(rpm=None, margem_db=None, aceitou=False)
        if atual is not None and all(ref is not None for ref in refs):
            centro = pico(atual)
            pot = energia(atual, centro)
            ref = np.median([energia(espectro, centro) for espectro in refs])
            piso = np.finfo(float).tiny
            margem = 10 * (np.log10(max(pot, piso)) - np.log10(max(ref, piso)))
            rpm = 60 * centro
            registro.update(rpm=rpm, margem_db=margem,
                            aceitou=bool(margem >= 6 and (ritmo is None or abs(rpm - ritmo) <= 1)))
        medidas.append(registro)
    return medidas


def analisar(pasta, contagem):
    filtradas = pasta / "curvas-filtradas"
    filtradas.mkdir(exist_ok=True)
    dados = {}
    janelas = {}
    for modo in MODOS:
        tempo, z, resolucao, fim, invalidas = ler_csv(pasta / f"{modo}.csv", modo)
        curva = curva_filtrada(tempo, z, GRADE, TAXA)
        np.savez_compressed(filtradas / f"{modo}.npz", segundos=GRADE, z_filtrado_m_s2=curva)
        janelas[modo] = examinar_janelas(tempo, curva, invalidas)
        intervalos = np.diff(tempo)
        quartis = np.percentile(intervalos, [25, 50, 75]).tolist() if len(intervalos) else None
        dados[modo] = {
            "fim": fim, "amostras": len(tempo), "resolucao_declarada_m_s2": resolucao,
            "quartis_intervalo_s": quartis,
            "taxa_mediana_hz": 1 / quartis[1] if quartis else None,
            "maior_lacuna_s": float(np.diff(np.r_[0, tempo, 300]).max()),
        }
    controle = janelas["vazio"]
    controle_valido = dados["vazio"]["fim"] == "limite" and all(j["espectro"] is not None for j in controle)
    for modo in (*RITMOS, "vazio"):
        medidas = avaliar_picos(janelas[modo], controle, RITMOS.get(modo), negativo=(modo == "vazio"))
        dados[modo]["janelas"] = medidas
        dados[modo]["aceitas"] = sum(m["aceitou"] for m in medidas)
    repouso = janelas["repouso"][2:4]
    estimativa = None
    if all(j["espectro"] is not None for j in repouso):
        a, b = (j["espectro"] for j in repouso)
        estimativa = float(60 * pico((a[0], (a[1] + b[1]) / 2)))
    dados["repouso"].update(minuto_s=[60, 120], contagem_autor=contagem, rpm_estimado=estimativa,
                            diferenca_rpm=estimativa - contagem if estimativa is not None else None)
    passou = (controle_valido and dados["vazio"]["aceitas"] <= 1
              and all(dados[m]["fim"] == "limite" and dados[m]["aceitas"] >= 8 for m in RITMOS))
    return {"passou": passou, "controle_com_10_janelas_validas": controle_valido, "sessoes": dados}


def trecho_agregado(curva, taxa):
    """Média dos trechos de 10 s de janelas completas, centrados no pico central."""
    passo = 30 * taxa
    raio = 5 * taxa
    linhas = []
    for inicio in range(0, min(len(curva), 10 * passo) - passo + 1, passo):
        janela = curva[inicio:inicio + passo]
        centro = np.nanargmax(janela[10 * taxa:20 * taxa]) + 10 * taxa if np.isfinite(janela).all() else None
        if centro is None:
            continue
        trecho = janela[centro - raio:centro + raio]
        if trecho.std() > 0:
            linhas.append((trecho - trecho.mean()) / trecho.std())
    if len(linhas) < 5:
        raise ValueError("São necessárias pelo menos cinco janelas completas por curva")
    media = np.mean(linhas, axis=0)
    return np.arange(-raio, raio) / taxa, media, len(linhas)


def figura(pasta, boas, destino):
    from boas_dados import TAXA as taxa_boas, ler_cinta, ler_hipnograma
    from matplotlib import pyplot as plt

    meta = boas.with_suffix(".json")
    anotacoes = boas.with_suffix(".tsv")
    hipnograma = ler_hipnograma(anotacoes.read_text(encoding="utf-8-sig"))
    duracao = json.loads(meta.read_text(encoding="utf-8"))["RecordingDuration"]
    _, cinta = ler_cinta(boas, hipnograma, duracao, fisico=True)
    t = np.arange(min(len(cinta), 300 * taxa_boas)) / taxa_boas
    curva_boas = curva_filtrada(t, cinta[:len(t)], t, taxa_boas)
    with np.load(pasta / "curvas-filtradas" / "12a.npz", allow_pickle=False) as sessao:
        acel = sessao["z_filtrado_m_s2"]
    f, eixos = plt.subplots(1, 2, sharex=True, sharey=True, figsize=(9, 3.5), layout="constrained")
    for eixo, curva, taxa, rotulo in zip(
            eixos, (acel, curva_boas), (TAXA, taxa_boas), ("Moto E7, sessão 12a", "BOAS, cinta torácica")):
        x, y, n = trecho_agregado(curva, taxa)
        eixo.plot(x, y)
        eixo.set_title(f"{rotulo} (média de {n} janelas)")
        eixo.grid(alpha=0.3)
    eixos[0].set_ylabel("Amplitude em DP")
    f.supxlabel("Segundos em relação ao pico central")
    f.savefig(destino, dpi=160)
    plt.close(f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--contagem-repouso", type=int, required=True)
    parser.add_argument("--edf-boas", type=Path, help="Opcional, acompanhado do .json e do .tsv BIDS locais")
    args = parser.parse_args()
    if args.contagem_repouso < 0:
        parser.error("A contagem do repouso deve ser não negativa")
    if args.pasta.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("A pasta de dados e resultados deve ficar fora do repositório")
    relatorio = analisar(args.pasta, args.contagem_repouso)
    (args.pasta / "resultado.json").write_text(json.dumps(relatorio, indent=2, allow_nan=False), encoding="utf-8")
    if args.edf_boas:
        figura(args.pasta, args.edf_boas, args.pasta / "comparacao-qualitativa.png")
