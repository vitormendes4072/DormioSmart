"""Confere a bancada no manifesto mesclado, no manifesto do APK, no DEX e no NDK."""

import argparse
import re
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile


ANDROID_NAME = "{http://schemas.android.com/apk/res/android}name"
PERMISSAO = "android.permission.RECORD_AUDIO"
PERMISSAO_FGS = "android.permission.FOREGROUND_SERVICE_MICROPHONE"
SERVICO = "app.dormiosmart.coleta.ServicoDaNoite"
ANDROID_TIPO = "{http://schemas.android.com/apk/res/android}foregroundServiceType"
TELA = "app.dormiosmart.coleta.bancada.BancadaAudioActivity"
TELA_ACELEROMETRO = "app.dormiosmart.coleta.bancada.BancadaAcelerometroActivity"
CLASSE_DEX = b"Lapp/dormiosmart/coleta/bancada/"
CLASSE_ACELEROMETRO = CLASSE_DEX + b"BancadaAcelerometroSessao;"
BIBLIOTECA = "libdormio_audio_bancada.so"
ABIS = ("arm64-v8a", "armeabi-v7a", "x86_64")


def sinais_no_apk(aapt2: Path, apk: Path) -> tuple[bool, bool, bool, bool, bool, bool, set[str]]:
    arvore = subprocess.check_output(
        [str(aapt2), "dump", "xmltree", str(apk), "--file", "AndroidManifest.xml"],
        text=True,
        encoding="utf-8",
    )
    with ZipFile(apk) as pacote:
        dex = [nome for nome in pacote.namelist() if nome.startswith("classes") and nome.endswith(".dex")]
        if not dex:
            raise ValueError("O APK não tem classes DEX")
        classes = [pacote.read(nome) for nome in dex]
        contem_bancada = any(CLASSE_DEX in parte for parte in classes)
        contem_acelerometro = any(CLASSE_ACELEROMETRO in parte for parte in classes)
        bibliotecas = {nome for nome in pacote.namelist() if nome.endswith("/" + BIBLIOTECA)}
    tipo_correto = False
    for servico in re.split(r"(?m)^[ \t]*E: ", arvore):
        if servico.startswith("service ") and SERVICO in servico:
            tipo = re.search(r"foregroundServiceType[^\n]*?=0x([a-f\d]+)\s*$", servico, re.I | re.M)
            tipo_correto = tipo is not None and (int(tipo[1], 16) & 0x180) == 0x180
    return (PERMISSAO in arvore and PERMISSAO_FGS in arvore, tipo_correto, TELA in arvore,
            contem_bancada, TELA_ACELEROMETRO in arvore, contem_acelerometro, bibliotecas)


def conferir(variant: str, manifesto: Path, apk: Path, aapt2: Path) -> list[str]:
    debug = variant == "debug"
    raiz = ET.parse(manifesto).getroot()
    permissoes = {item.get(ANDROID_NAME) for item in raiz if item.tag.startswith("uses-permission")}
    tipos_da_noite = next((set(item.get(ANDROID_TIPO, "").split("|"))
                         for item in raiz.findall("./application/service")
                         if item.get(ANDROID_NAME) == SERVICO), set())
    tem_tela = any(
        item.get(ANDROID_NAME) in (TELA, ".bancada.BancadaAudioActivity")
        for item in raiz.findall("./application/activity")
    )
    tem_acelerometro = any(
        item.get(ANDROID_NAME) in (TELA_ACELEROMETRO, ".bancada.BancadaAcelerometroActivity")
        for item in raiz.findall("./application/activity")
    )
    (permissao_apk, tipo_apk, tela_apk, dex_bancada,
     acelerometro_apk, dex_acelerometro, bibliotecas) = sinais_no_apk(aapt2, apk)
    esperadas = {f"lib/{abi}/{BIBLIOTECA}" for abi in ABIS} if debug else set()
    verificacoes = {
        "permissões do microfone no manifesto mesclado": {PERMISSAO, PERMISSAO_FGS} <= permissoes,
        "tipos health e microphone no manifesto mesclado": {"health", "microphone"} <= tipos_da_noite,
        "Activity da bancada no manifesto mesclado": tem_tela == debug,
        "permissões do microfone no manifesto do APK": permissao_apk,
        "tipos health e microphone no manifesto do APK": tipo_apk,
        "Activity da bancada no manifesto do APK": tela_apk == debug,
        "classes da bancada no DEX": dex_bancada == debug,
        "Activity do acelerômetro no manifesto mesclado": tem_acelerometro == debug,
        "Activity do acelerômetro no manifesto do APK": acelerometro_apk == debug,
        "coletor do acelerômetro no DEX": dex_acelerometro == debug,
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
