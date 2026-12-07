"""Compara tempo, frequência respiratória e cinta ampliada na BOAS."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

from boas_respiracao import COLUNAS_R, COLUNAS_R_MAIS
from psg_audio_avaliar import CLASSES, intervalo, partes_matriz, predizer, resumir


SEMENTE = 20261203
REPLICAS = 10000
REPRESENTACOES = {
    "b": ("segundos",),
    "R": ("segundos",) + COLUNAS_R,
    "R+": ("segundos",) + COLUNAS_R + COLUNAS_R_MAIS,
}


def ler_tabelas(raiz):
    selecao = json.loads((raiz / "selecao-agregada.json").read_text(encoding="utf-8"))
    n = selecao["pessoas"]["elegiveis"]
    arquivos = sorted((raiz / "epocas").glob("*.csv"),
                      key=lambda p: int(p.stem.removeprefix("sub-")))
    if n < 20 or len(arquivos) != n:
        raise ValueError("As tabelas não correspondem à seleção completa")
    blocos = []
    auditorias = []
    for i, p in enumerate(arquivos):
        tabela = pd.read_csv(p)
        a = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        if len(tabela) != a["epocas_stage_hum"] - a["epocas_sem_estagio"]:
            raise ValueError("Número de épocas difere da conferência do relógio")
        if not np.array_equal(tabela["detectada"].to_numpy(), tabela["rpm"].notna()):
            raise ValueError("Estado de detecção e rpm inconsistentes")
        blocos.append(tabela.assign(pessoa=i))
        auditorias.append(a)
    return pd.concat(blocos, ignore_index=True), selecao, auditorias


def avaliar_classes(n, tabela, grupos, folds, pesos):
    chaves = CLASSES[n]
    mapa = {estagio: i for i, conjunto in enumerate(chaves) for estagio in conjunto}
    rotulo = tabela["estagio"].map(mapa).to_numpy(dtype=int)
    if len(np.unique(rotulo)) != n:
        raise ValueError("A amostra não contém todas as classes")
    with threadpool_limits(limits=1):
        preds = predizer(tabela, rotulo, folds, n, balanceado=True, representacoes=REPRESENTACOES)
    resultados = {}
    k_boot = {}
    k_pessoas = {}
    for nome, pred in preds.items():
        partes = partes_matriz(rotulo, pred, grupos, pesos.shape[1], n)
        matriz = partes.sum(axis=0)
        k, sens = resumir(matriz)
        boot = (pesos @ partes.reshape(pesos.shape[1], -1)).reshape(-1, n, n)
        k_boot[nome], _ = resumir(boot)
        k_pessoas[nome], _ = resumir(partes)
        resultados[nome] = {
            "matriz": matriz.tolist(), "kappa": float(k), "kappa_ic95": intervalo(k_boot[nome]),
            "sensibilidade": sens.tolist(),
        }
    for nome in ("R", "R+"):
        m = resultados[nome]
        delta = m["kappa"] - resultados["b"]["kappa"]
        dif = intervalo(k_boot[nome] - k_boot["b"])
        dp = k_pessoas[nome] - k_pessoas["b"]
        validos = dp[np.isfinite(dp)]
        m.update(delta_kappa=delta, delta_ic95=dif, delta_individual_validos=len(validos),
                 delta_individual_min_med_max=np.percentile(validos, [0, 50, 100]).tolist()
                 if len(validos) else [])
        if n == 3:
            m["passou"] = bool(m["kappa"] >= 0.40 and m["sensibilidade"][-1] >= 0.50
                               and delta >= 0.10 and dif[0] is not None and dif[0] > 0)
    ausentes = tabela["rpm"].isna().to_numpy()
    return {
        "classes": chaves,
        "sem_rpm_por_classe": [
            [int((ausentes & (rotulo == i)).sum()), int((rotulo == i).sum())]
            for i in range(n)
        ],
        "modelos": resultados,
    }


def avaliar(raiz):
    tabela, selecao, auditorias = ler_tabelas(raiz)
    grupos = tabela["pessoa"].to_numpy()
    n = selecao["pessoas"]["elegiveis"]
    folds = list(GroupKFold(5, shuffle=True, random_state=SEMENTE).split(tabela, groups=grupos))
    pesos = np.random.default_rng(SEMENTE).multinomial(n, np.full(n, 1 / n), size=REPLICAS)
    return {
        "selecao": selecao,
        "epocas_avaliadas": len(tabela),
        "epocas_sem_estagio": sum(a["epocas_sem_estagio"] for a in auditorias),
        "replicas_bootstrap": REPLICAS,
        "semente": SEMENTE,
        **{str(c): avaliar_classes(c, tabela, grupos, folds, pesos) for c in CLASSES},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    args = parser.parse_args()
    print(json.dumps(avaliar(args.raiz), indent=2, allow_nan=False))
