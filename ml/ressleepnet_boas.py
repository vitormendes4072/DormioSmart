"""Avalia os pesos congelados em BOAS, com inferência isolada do ambiente de ML."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.signal import cheby2, sosfiltfilt
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits

from boas_avaliar import REPLICAS, SEMENTE, ler_tabelas
from boas_dados import AMOSTRAS_EPOCA, TAXA, baixar_edf, ler_cinta, ler_hipnograma, metadado, prefixo
from boas_respiracao import COLUNAS_R, COLUNAS_R_MAIS
from psg_audio_avaliar import CLASSES, intervalo, partes_matriz, predizer, resumir


MAX_EPOCAS = 1200
AMOSTRAS_MODELO = 1024
NOMES = ("soma", "torax")
IMAGEM = "dormio-ressleepnet:py38-tf29"


def preparar(sinal, n_epocas):
    n = min(n_epocas, MAX_EPOCAS)
    sinal = np.asarray(sinal[:n * AMOSTRAS_EPOCA], dtype=float)
    if n < 1 or len(sinal) != n * AMOSTRAS_EPOCA or not np.isfinite(sinal).all():
        raise ValueError("Cinta inválida para a grade do hipnograma")
    filtro = cheby2(8, 40, 8, fs=TAXA, output="sos")
    filtrado = sosfiltfilt(filtro, sinal)
    origem = np.arange(len(sinal))
    destino = np.arange(n * AMOSTRAS_MODELO) * (AMOSTRAS_EPOCA / AMOSTRAS_MODELO)
    interpolado = np.interp(destino, origem, filtrado)
    entrada = np.pad(interpolado, (0, (MAX_EPOCAS - n) * AMOSTRAS_MODELO))
    media, desvio = entrada.mean(), entrada.std()
    entrada = np.clip(entrada, media - 3 * desvio, media + 3 * desvio)
    desvio = entrada.std()
    if desvio == 0:
        raise ValueError("Cinta sem variação")
    return ((entrada - entrada.mean()) / desvio).astype(np.float32)


def validar_referencia(hipnograma, tabela):
    indices = [i for i, estagio in enumerate(hipnograma) if estagio is not None]
    if (tabela["segundos"].tolist() != [30 * i for i in indices]
            or tabela["estagio"].tolist() != [hipnograma[i] for i in indices]):
        raise ValueError("Grade ou rótulos divergem da avaliação anterior")
    return indices


def classes_modelo(probs, n):
    if n == 3:
        probs = np.column_stack((probs[:, 0], probs[:, 1] + probs[:, 2], probs[:, 3]))
    return probs.argmax(axis=1)


def iniciar(upstream, temporarios):
    modulo = Path(__file__).resolve().with_name("ressleepnet_inferencia.py")
    return subprocess.Popen(
        ["docker", "run", "--rm", "-i", "--network", "none", "--cap-drop", "ALL",
         "-v", f"{upstream}:/upstream:ro", "-v", f"{modulo}:/inferencia.py:ro",
         "-v", f"{temporarios}:/intercambio", IMAGEM, "python", "-u",
         "/inferencia.py", "/upstream"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    )


def prever(processo, temporarios, sinal):
    entrada = temporarios / "entrada.npy"
    saida = temporarios / "saida.npy"
    np.save(entrada, sinal, allow_pickle=False)
    try:
        pedido = {"entrada": "/intercambio/entrada.npy", "saida": "/intercambio/saida.npy"}
        processo.stdin.write(json.dumps(pedido) + "\n")
        processo.stdin.flush()
        if processo.stdout.readline().strip() != "ok":
            raise RuntimeError("Falha no processo isolado do ResSleepNet")
        return np.load(saida, allow_pickle=False)
    finally:
        entrada.unlink(missing_ok=True)
        saida.unlink(missing_ok=True)


def executar_noites(raiz, caminhos, tabela, pasta):
    # Os resultados individuais ficam fora do Git e permitem retomar sem repetir downloads.
    with tempfile.TemporaryDirectory(dir=raiz) as tmp:
        temporarios = Path(tmp)
        processo = iniciar(raiz / "upstream", temporarios)
        try:
            for i, caminho in enumerate(caminhos):
                noite = caminho.stem
                final = pasta / (noite + ".npz")
                if final.is_file():
                    continue
                p = prefixo(noite)
                hipnograma = ler_hipnograma(metadado(p + "_events.tsv"))
                indices = validar_referencia(hipnograma, tabela[tabela.pessoa == i])
                if not indices or indices[-1] >= MAX_EPOCAS:
                    raise ValueError("Corte de 1.200 épocas impediria o pareamento completo")
                duracao = json.loads(metadado(p + "_eeg.json"))["RecordingDuration"]
                edf = baixar_edf(noite, raiz / "brutos")
                try:
                    _, thor = ler_cinta(edf, hipnograma, duracao, fisico=True)
                    _, abd = ler_cinta(edf, hipnograma, duracao, canal=b"PSG_ABD", fisico=True)
                    previsoes = {
                        nome: prever(processo, temporarios, preparar(sinal, len(hipnograma)))[indices]
                        for nome, sinal in zip(NOMES, (thor + abd, thor))
                    }
                    parcial = final.with_suffix(".part")
                    with parcial.open("wb") as f:
                        np.savez(f, **previsoes)
                    parcial.replace(final)
                finally:
                    edf.unlink()
                print(f"{i + 1}/{len(caminhos)} noites processadas", flush=True)
        finally:
            processo.stdin.close()
            processo.stdout.close()
            processo.wait(timeout=30)


def ler_previsoes(pasta, caminhos, tabela):
    blocos = {nome: [] for nome in NOMES}
    for i, caminho in enumerate(caminhos):
        n = int((tabela.pessoa == i).sum())
        with np.load(pasta / (caminho.stem + ".npz"), allow_pickle=False) as f:
            for nome in NOMES:
                probs = f[nome]
                if (probs.shape != (n, 4) or not np.isfinite(probs).all()
                        or (probs < 0).any() or not np.allclose(probs.sum(axis=1), 1, atol=1e-5)):
                    raise ValueError("Probabilidades locais incompatíveis com a noite")
                blocos[nome].append(probs)
    return {nome: np.concatenate(valores) for nome, valores in blocos.items()}


def avaliar(tabela, blocos):
    grupos = tabela.pessoa.to_numpy()
    n_pessoas = len(np.unique(grupos))
    folds = list(GroupKFold(5, shuffle=True, random_state=SEMENTE).split(tabela, groups=grupos))
    pesos = np.random.default_rng(SEMENTE).multinomial(n_pessoas, np.full(n_pessoas, 1 / n_pessoas),
                                                       size=REPLICAS)
    resultado = {"pessoas": n_pessoas, "epocas": len(tabela)}
    for n, classes in CLASSES.items():
        mapa = {estagio: i for i, grupo in enumerate(classes) for estagio in grupo}
        y = tabela.estagio.map(mapa).to_numpy(dtype=int)
        with threadpool_limits(limits=1):
            r_mais = predizer(tabela, y, folds, n, balanceado=True, representacoes={
                "R+": ("segundos",) + COLUNAS_R + COLUNAS_R_MAIS
            })["R+"]
        preds = {"R+": r_mais, **{nome: classes_modelo(probs, n) for nome, probs in blocos.items()}}
        resumo, boot, kappas_pessoas = {}, {}, {}
        for nome, pred in preds.items():
            partes = partes_matriz(y, pred, grupos, n_pessoas, n)
            matriz = partes.sum(axis=0)
            k, sens = resumir(matriz)
            boot[nome], _ = resumir((pesos @ partes.reshape(n_pessoas, -1)).reshape(-1, n, n))
            kp, _ = resumir(partes)
            kappas_pessoas[nome] = kp
            validos = kp[np.isfinite(kp)]
            resumo[nome] = {"kappa": float(k), "ic95": intervalo(boot[nome]),
                            "sensibilidade": sens.tolist(), "matriz": matriz.tolist(),
                            "kappa_por_pessoa_n": len(validos),
                            "kappa_por_pessoa_quantis":
                                np.percentile(validos, [0, 25, 50, 75, 100]).tolist()}
            if nome != "R+":
                ganhos = kp - kappas_pessoas["R+"]
                resumo[nome]["delta"] = float(k) - resumo["R+"]["kappa"]
                resumo[nome]["delta_ic95"] = intervalo(boot[nome] - boot["R+"])
                resumo[nome]["delta_extremos_por_pessoa"] = np.percentile(
                    ganhos[np.isfinite(ganhos)], [0, 50, 100]
                ).tolist()
                resumo[nome]["passou"] = bool(k >= 0.60 if n == 4 else k >= 0.40 and sens[-1] >= 0.50)
        resultado[str(n)] = resumo
    return resultado


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    parser.add_argument("boas", type=Path)
    args = parser.parse_args()
    raiz = args.local.resolve()
    tabela, _, _ = ler_tabelas(args.boas)
    if tabela.pessoa.nunique() != 39 or len(tabela) != 36541:
        raise ValueError("A coorte difere do EXP-03")
    caminhos = sorted((args.boas / "epocas").glob("*.csv"),
                      key=lambda p: int(p.stem.removeprefix("sub-")))
    pasta = raiz / "previsoes"
    pasta.mkdir(exist_ok=True)
    if not all((pasta / (caminho.stem + ".npz")).is_file() for caminho in caminhos):
        executar_noites(raiz, caminhos, tabela, pasta)
    blocos = ler_previsoes(pasta, caminhos, tabela)
    resultado = avaliar(tabela, blocos)
    parcial = args.local / "resultado-agregado.json.part"
    parcial.write_text(json.dumps(resultado, indent=2, allow_nan=False), encoding="utf-8")
    parcial.replace(args.local / "resultado-agregado.json")
