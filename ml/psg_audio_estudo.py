"""Executa o estudo local PSG-Audio e mantém EDFs de uma pessoa por vez."""

import argparse
import json
from pathlib import Path

from threadpoolctl import threadpool_limits

from psg_audio import ler_rml, sortear
from psg_audio_download import baixar_pessoa, manifesto_rml, preparar_anotacoes
from psg_audio_features import extrair


def gravar_json(destino, objeto):
    parcial = destino.with_suffix(".json.part")
    parcial.write_text(json.dumps(objeto, indent=2, ensure_ascii=False), encoding="utf-8")
    parcial.replace(destino)


def executar(raiz, comando, piloto, via_espelho=False):
    raiz.mkdir(parents=True, exist_ok=True)
    manifesto_path = raiz / "manifesto-rml.json"
    if not manifesto_path.exists():
        gravar_json(manifesto_path, manifesto_rml())
    manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    if len(manifesto) != 194:
        raise ValueError("Esperadas 194 anotações no manifesto")
    preparar_anotacoes(raiz, manifesto)
    nomes_esperados = {Path(linha["path"]).name for linha in manifesto}
    if {c.name for c in (raiz / "rml").glob("*.rml")} != nomes_esperados:
        raise ValueError("Pasta RML diverge do manifesto pré-especificado")
    elegiveis, selecionados = sortear(raiz / "rml")
    amostra = {"elegiveis": elegiveis, "selecionados": selecionados, "seed": 20261202}
    arquivo_amostra = raiz / "amostra.json"
    if arquivo_amostra.exists() and json.loads(arquivo_amostra.read_text()) != amostra:
        raise ValueError("A seleção divergiu do sorteio já registrado")
    gravar_json(arquivo_amostra, amostra)
    tabelas = raiz / "epocas"
    tabelas.mkdir(exist_ok=True)
    print(f"{elegiveis} elegíveis de 194. Amostra fixa: {len(selecionados)}.", flush=True)
    for posicao, pessoa in enumerate(selecionados[:1] if piloto else selecionados, 1):
        print(f"Participante {posicao}/{len(selecionados)}.", flush=True)
        rml = ler_rml(raiz / "rml" / f"{pessoa}.rml")
        tabela = tabelas / f"{pessoa}.csv"
        registro = tabelas / f"{pessoa}.json"
        if tabela.exists() and registro.exists():
            pasta_bruta = raiz / "brutos" / pessoa
            if pasta_bruta.is_dir() and any(pasta_bruta.iterdir()):
                apagar_edfs(raiz, list(pasta_bruta.glob("*.edf")))
            continue
        arquivos = baixar_pessoa(raiz, pessoa, len(rml.segmentos), via_espelho)
        with threadpool_limits(limits=1):
            medidas, excluidas = extrair(rml, arquivos, comando)
        if medidas.empty or len(medidas) + excluidas != len(rml.epocas):
            raise ValueError("Contagens de épocas divergem da anotação ou sem áudio aproveitável")
        parcial = tabela.with_suffix(".csv.part")
        medidas.to_csv(parcial, index=False)
        parcial.replace(tabela)
        gravar_json(registro, {
            "epocas_userstaging": len(rml.epocas),
            "epocas_excluidas_zero_digital": excluidas,
            "epocas_avaliaveis": len(medidas),
            "segmentos_verificados": len(arquivos),
        })
        print(f"Relógio e extração confirmados em {len(arquivos)} segmentos. Tabela verificada.", flush=True)
        apagar_edfs(raiz, arquivos)


def apagar_edfs(raiz, arquivos):
    if not arquivos:
        return
    brutos = (raiz / "brutos").resolve()
    pasta = arquivos[0].resolve().parent
    if pasta.parent != brutos or any(
        a.resolve().parent != pasta or a.suffix.lower() != ".edf" or a.is_symlink()
        for a in arquivos
    ):
        raise ValueError("EDF fora da área de trabalho de uma pessoa")
    for arquivo in arquivos:
        arquivo.unlink()
    pasta.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--piloto", action="store_true")
    parser.add_argument("--via-espelho", action="store_true",
                        help="Transfere a cópia pública, mantendo o MD5 oficial obrigatório")
    parser.add_argument("--nucleo", nargs=argparse.REMAINDER, required=True)
    args = parser.parse_args()
    executar(args.raiz, args.nucleo, args.piloto, args.via_espelho)


if __name__ == "__main__":
    main()
