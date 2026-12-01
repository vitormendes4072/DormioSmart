"""Confere a bancada no manifesto mesclado, no manifesto do APK, no DEX e no NDK."""

import argparse
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile


ANDROID_NAME = "{http://schemas.android.com/apk/res/android}name"
PERMISSAO = "android.permission.RECORD_AUDIO"
TELA = "app.dormiosmart.coleta.bancada.BancadaAudioActivity"
CLASSE_DEX = b"Lapp/dormiosmart/coleta/bancada/"
BIBLIOTECA = "libdormio_audio_bancada.so"
ABIS = ("arm64-v8a", "armeabi-v7a", "x86_64")


def sinais_no_apk(aapt2: Path, apk: Path) -> tuple[bool, bool, bool, set[str]]:
    arvore = subprocess.check_output(
        [str(aapt2), "dump", "xmltree", str(apk), "--file", "AndroidManifest.xml"],
        text=True,
        encoding="utf-8",
    )
    with ZipFile(apk) as pacote:
        dex = [nome for nome in pacote.namelist() if nome.startswith("classes") and nome.endswith(".dex")]
        if not dex:
            raise ValueError("O APK não tem classes DEX")
        contem_bancada = any(CLASSE_DEX in pacote.read(nome) for nome in dex)
        bibliotecas = {nome for nome in pacote.namelist() if nome.endswith("/" + BIBLIOTECA)}
    return PERMISSAO in arvore, TELA in arvore, contem_bancada, bibliotecas


def conferir(variant: str, manifesto: Path, apk: Path, aapt2: Path) -> list[str]:
    debug = variant == "debug"
    raiz = ET.parse(manifesto).getroot()
    pede_audio = any(
        item.tag.startswith("uses-permission") and item.get(ANDROID_NAME) == PERMISSAO
        for item in raiz
    )
    tem_tela = any(
        item.get(ANDROID_NAME) in (TELA, ".bancada.BancadaAudioActivity")
        for item in raiz.findall("./application/activity")
    )
    permissao_apk, tela_apk, dex_bancada, bibliotecas = sinais_no_apk(aapt2, apk)
    esperadas = {f"lib/{abi}/{BIBLIOTECA}" for abi in ABIS} if debug else set()
    verificacoes = {
        "RECORD_AUDIO no manifesto mesclado": pede_audio == debug,
        "Activity da bancada no manifesto mesclado": tem_tela == debug,
        "RECORD_AUDIO no manifesto do APK": permissao_apk == debug,
        "Activity da bancada no manifesto do APK": tela_apk == debug,
        "classes da bancada no DEX": dex_bancada == debug,
        "biblioteca nativa da bancada": bibliotecas == esperadas,
    }
    return [descricao for descricao, passou in verificacoes.items() if not passou]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=("debug", "release"))
    parser.add_argument("manifesto", type=Path)
    parser.add_argument("apk", type=Path)
    parser.add_argument("aapt2", type=Path)
    args = parser.parse_args()
    falhas = conferir(args.variant, args.manifesto, args.apk, args.aapt2)
    if falhas:
        for falha in falhas:
            print(f"FALHOU {args.variant} — {falha}", file=sys.stderr)
        return 1
    print(f"OK {args.variant} — manifesto mesclado, APK, DEX e biblioteca nativa")
    return 0


if __name__ == "__main__":
    sys.exit(main())
