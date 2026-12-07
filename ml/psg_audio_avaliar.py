"""Avaliação agrupada por pessoa do EXP-03. Emite somente agregados."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

from psg_audio_features import ENVELOPE, MEL, SAIDAS_NUCLEO, SENSIVEIS


SEMENTE = 20261202
REFERENCIAS = ("maioria", "tempo", "nivel")
MODELOS = {
    "tempo": ("segundos",),
    "nivel": ("nivel_medio",),
    "estado_e_rpm": SAIDAS_NUCLEO,
    "envelope_sem_sensiveis": tuple(c for c in ENVELOPE if c not in SENSIVEIS),
    "envelope_com_sensiveis": ENVELOPE,
    "mel": MEL,
}
CLASSES = {
    3: (("Wake",), ("NonREM1", "NonREM2", "NonREM3"), ("REM",)),
    4: (("Wake",), ("NonREM1", "NonREM2"), ("NonREM3",), ("REM",)),
}


def predizer(tabela, rotulo, particoes, n, *, balanceado=False, representacoes=None):
    modelos = ({"maioria": None} | MODELOS) if representacoes is None else representacoes
    saida = {}
    for nome, colunas in modelos.items():
        x = None if colunas is None else tabela[list(colunas)].to_numpy(dtype=float)
        pred = np.empty_like(rotulo)
        for treino, teste in particoes:
            if x is None:
                pred[teste] = np.bincount(rotulo[treino], minlength=n).argmax()
            else:
                modelo = HistGradientBoostingClassifier(
                    learning_rate=0.05, max_iter=100, max_leaf_nodes=15, min_samples_leaf=50,
                    l2_regularization=1.0, early_stopping=False, random_state=SEMENTE,
                    class_weight="balanced" if balanceado else None,
                )
                modelo.fit(x[treino], rotulo[treino])
                pred[teste] = modelo.predict(x[teste])
        saida[nome] = pred
    return saida


def partes_matriz(rotulos, predicao, grupos, pessoas, n):
    return np.bincount(
        (grupos * n + rotulos) * n + predicao,
        minlength=pessoas * n * n,
    ).reshape(pessoas, n, n)


def resumir(matriz):
    observado = matriz.diagonal(axis1=-2, axis2=-1)
    linhas, colunas = matriz.sum(axis=-1), matriz.sum(axis=-2)
    total = linhas.sum(axis=-1)
    esperado = (linhas * colunas).sum(axis=-1)
    denominador = total ** 2 - esperado
    kappa = np.full(total.shape, np.nan)
    np.divide(observado.sum(axis=-1) * total - esperado, denominador, out=kappa,
              where=denominador != 0)
    sens = np.full(linhas.shape, np.nan)
    np.divide(observado, linhas, out=sens, where=linhas != 0)
    return kappa, sens


def intervalo(valores):
    validos = np.asarray(valores)[np.isfinite(valores)]
    return np.percentile(validos, [2.5, 97.5]).tolist() if len(validos) else [None, None]


def resumir_modelos(n, rotulo, predicoes, grupos, pesos, *, aplicar_criterios=True):
    resultados = {}
    kappas_bootstrap = {}
    for nome, pred in predicoes.items():
        partidas = partes_matriz(rotulo, pred, grupos, pesos.shape[1], n)
        total = partidas.sum(axis=0)
        k, sens = resumir(total)
        individual, _ = resumir(partidas)
        replicas = (pesos @ partidas.reshape(len(partidas), -1)).reshape(-1, n, n)
        k_replica, s_replica = resumir(replicas)
        kappas_bootstrap[nome] = k_replica
        validos = individual[np.isfinite(individual)]
        resultados[nome] = {
            "matriz": total.tolist(),
            "kappa": float(k),
            "kappa_ic95": intervalo(k_replica),
            "kappa_pessoa_0_25_50_75_100": np.percentile(validos, [0, 25, 50, 75, 100]).tolist()
            if len(validos) else [],
            "kappa_pessoa_ausente": int(len(individual) - len(validos)),
            "sensibilidade": sens.tolist(),
            "sensibilidade_ic95": [intervalo(s_replica[:, i]) for i in range(n)],
        }
    melhor = max(REFERENCIAS, key=lambda nome: resultados[nome]["kappa"])
    melhor_replica = np.maximum.reduce([kappas_bootstrap[nome] for nome in REFERENCIAS])
    for nome in ("estado_e_rpm", "envelope_sem_sensiveis", "envelope_com_sensiveis", "mel"):
        resultado = resultados[nome]
        ganho = resultado["kappa"] - resultados[melhor]["kappa"]
        ic = intervalo(kappas_bootstrap[nome] - melhor_replica)
        resultado.update(melhor_referencia=melhor, ganho_kappa=ganho, ganho_ic95=ic)
        if aplicar_criterios and n == 3 and nome.startswith("envelope"):
            resultado["atingiu_criterios"] = bool(
                resultado["kappa"] >= 0.40 and resultado["sensibilidade"][-1] >= 0.50
                and ganho >= 0.10 and ic[0] is not None and ic[0] > 0
            )
    return resultados


def avaliar(raiz, *, balanceado=False):
    pasta = raiz / "epocas"
    amostra = json.loads((raiz / "amostra.json").read_text(encoding="utf-8"))
    selecionados = amostra["selecionados"]
    if len(selecionados) != 25 or len(set(selecionados)) != 25:
        raise ValueError("A avaliação exige as 25 pessoas pré-sorteadas")
    tabelas = []
    lacunas = []
    for i, pessoa in enumerate(selecionados):
        epocas = pd.read_csv(pasta / f"{pessoa}.csv")
        resumo = json.loads((pasta / f"{pessoa}.json").read_text(encoding="utf-8"))
        if epocas.empty or len(epocas) != resumo["epocas_avaliaveis"]:
            raise ValueError("Tabela de épocas não confere com o registro local")
        lacunas.append(resumo["epocas_excluidas_zero_digital"])
        tabelas.append(epocas.assign(pessoa=i))
    tabela = pd.concat(tabelas, ignore_index=True)
    grupos = tabela["pessoa"].to_numpy()
    particoes = list(GroupKFold(5, shuffle=True, random_state=SEMENTE).split(tabela, groups=grupos))
    pesos = np.random.default_rng(SEMENTE).multinomial(25, np.full(25, 1 / 25), size=10000)
    saida = {
        "elegiveis": amostra["elegiveis"],
        "n_pessoas": len(tabelas),
        "epocas_avaliaveis": len(tabela),
        "exclusoes_por_zero_histograma": pd.Series(lacunas).value_counts().sort_index().to_dict(),
    }
    if balanceado:
        saida["analise"] = "exploratoria_com_pesos_de_classe"
    for n, classes in CLASSES.items():
        mapa = {rml: i for i, grupo in enumerate(classes) for rml in grupo}
        rotulo = tabela["estagio"].map(mapa).to_numpy(dtype=int)
        if len(np.unique(rotulo)) != n:
            raise ValueError("A amostra não cobre todas as classes")
        with threadpool_limits(limits=1):
            predicoes = predizer(tabela, rotulo, particoes, n, balanceado=balanceado)
        saida[str(n)] = {
            "classes": classes,
            "respiracao_detectada_por_classe": [
                [int(tabela.loc[rotulo == i, "detectada"].sum()), int((rotulo == i).sum())]
                for i in range(n)
            ],
            "modelos": resumir_modelos(
                n, rotulo, predicoes, grupos, pesos, aplicar_criterios=not balanceado,
            ),
        }
    return saida


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--balanceado", action="store_true",
                        help="Análise exploratória com pesos de classe calculados no treino")
    args = parser.parse_args()
    print(json.dumps(avaliar(args.raiz, balanceado=args.balanceado), indent=2, allow_nan=False))
