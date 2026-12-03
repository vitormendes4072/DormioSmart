"""Processo de inferência local para Python 3.8 e TensorFlow 2.9."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import loadmat


def modelo(upstream):
    import tensorflow as tf

    np.random.seed(42)
    tf.random.set_seed(42)
    # CPU: evita a emulação lenta de float16. Os pesos ficam intactos.
    tf.keras.mixed_precision.set_global_policy("float32")
    pasta = upstream / "pretrained_model"
    prefixo = pasta / "best_model" / "best_model"
    for sufixo, tamanho, esperado in (
        (".data-00000-of-00001", 34525837,
         "ebc686441671c2ec698c28ad25825964c5f55ad1ca8e65d6a0d90c1bcb3d73fc"),
        (".index", 20678, "ed0141733ac0c590ea86f2f65cee689950b8d1659adb0982ebfbec58f67eeb66"),
    ):
        arquivo = prefixo.with_suffix(sufixo)
        if (arquivo.stat().st_size != tamanho
                or hashlib.sha256(arquivo.read_bytes()).hexdigest() != esperado):
            raise ValueError("Checkpoint diferente dos pesos congelados")
    spec = importlib.util.spec_from_file_location("model_backup", pasta / "model_backup.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    rede = modulo.Sleep_NET(n_kernel=9)
    restauracao = rede.load_weights(str(prefixo))

    def inferir(sinal):
        sinal = np.asarray(sinal, dtype=np.float32)
        if sinal.size != 1200 * 1024 or not np.isfinite(sinal).all():
            raise ValueError("Entrada inválida para o ResSleepNet")
        estagios, ahi, _ = rede(sinal.reshape(1, -1, 1), training=False)
        restauracao.assert_existing_objects_matched()
        probs = estagios.numpy().reshape(1200, 4)
        if (not np.isfinite(probs).all() or (probs < 0).any()
                or not np.allclose(probs.sum(axis=1), 1, atol=1e-5)
                or not np.isfinite(ahi.numpy()).all()):
            raise ValueError("Saída inválida do ResSleepNet")
        return probs

    return inferir


def demos(upstream, destino, inferir):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    destino.mkdir(exist_ok=True, parents=True)
    resumo = []
    for i, arquivo in enumerate(sorted((upstream / "data").glob("*.mat")), 1):
        dados = loadmat(arquivo)
        sinal, = (v for k, v in dados.items() if k.startswith("signal_"))
        mascara = dados["is_data"].ravel().astype(bool)
        probs = inferir(sinal)
        if not np.allclose(probs, inferir(sinal), rtol=0, atol=1e-6):
            raise ValueError("A demonstração não foi repetível")
        classes = probs[mascara].argmax(axis=1)
        contagens = np.bincount(classes, minlength=4).tolist()
        fig, eixos = plt.subplots()
        eixos.step(np.flatnonzero(mascara) / 120, classes, where="post")
        eixos.set(yticks=range(4), yticklabels=("Vigília", "Leve", "Profundo", "REM"),
                  xlabel="Horas desde o início")
        fig.savefig(destino / f"demo-{i}.png")
        plt.close(fig)
        resumo.append({"epocas_validas": len(classes), "por_classe": contagens,
                       "transicoes": int(np.count_nonzero(np.diff(classes)))})
    if len(resumo) != 4:
        raise ValueError("São esperadas quatro noites de exemplo")
    print(json.dumps(resumo))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--demos", type=Path)
    args = parser.parse_args()
    inferir = modelo(args.upstream)
    if args.demos:
        demos(args.upstream, args.demos, inferir)
        return
    for linha in sys.stdin:
        pedido = json.loads(linha)
        probs = inferir(np.load(pedido["entrada"], allow_pickle=False))
        np.save(pedido["saida"], probs, allow_pickle=False)
        print("ok", flush=True)


if __name__ == "__main__":
    main()
