"""Baixa, verifica e retoma EDFs da V3 para um participante por vez."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import time
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


CATALOGO = "https://www.scidb.cn/api/gin-sdb-filetree/public/file/childrenFileListByPath"
BASE = "778740145531650048"
TRANSFERENCIA = "https://china.scidb.cn/download?fileId="
ESPELHO_V3 = (
    "https://huggingface.co/datasets/Samuelsantos777/psg-audio-v3-unofficial-mirror/resolve/"
    "cb22565b02c6161be30d791ad72847ec8bd0de5a/"
)


def listar_catalogo(versao, pasta, quantidade=2000):
    consulta = Request(
        CATALOGO,
        data=json.dumps({
            "dataSetId": BASE, "version": versao, "path": f"/{versao}/{pasta}",
            "lastIndex": 0, "pageSize": quantidade,
        }).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(consulta, timeout=30) as resposta:
        catalogo = json.load(resposta)
    if catalogo["code"] != 20000 or not catalogo["data"]:
        raise ValueError("Pasta ausente no catálogo")
    return catalogo["data"]


def md5_catalogo(linha):
    return (linha.get("signature") or linha.get("md5") or "").lower()


def manifesto_rml():
    def estudo(linha):
        return Path(linha["path"]).stem.lower()

    def por_versao(versao):
        pastas = {estudo(linha) for linha in listar_catalogo(versao, "APNEA_EDF")}
        mapa = {}
        for linha in listar_catalogo(versao, "APNEA_RML"):
            chave = estudo(linha)
            if chave not in pastas or not md5_catalogo(linha):
                continue
            if chave in mapa and md5_catalogo(mapa[chave]) != md5_catalogo(linha):
                raise ValueError("Anotações conflitantes para uma pessoa")
            mapa.setdefault(chave, linha)
        return mapa

    v2, v3 = por_versao("V2"), por_versao("V3")
    comum = [v3[k] for k in sorted(v2.keys() & v3.keys())
             if md5_catalogo(v2[k]) == md5_catalogo(v3[k])]
    if (len(v2), len(v3), len(comum)) != (212, 287, 194):
        raise ValueError("Catálogo diverge da coorte pré-especificada")
    return comum


def preparar_anotacoes(raiz, manifesto):
    pasta = raiz / "rml"
    pasta.mkdir(exist_ok=True)
    for linha in manifesto:
        transferir(linha, pasta)


def listar_edfs(pessoa):
    entradas = listar_catalogo("V3", f"APNEA_EDF/{pessoa}", quantidade=100)
    linhas = [r for r in entradas if r["path"].lower().endswith(".edf")]
    prefixo = f"/V3/APNEA_EDF/{pessoa}/"
    if not all(r["path"] == prefixo + r["path"].rsplit("/", 1)[-1]
               and r["size"] > 0 and md5_catalogo(r) for r in linhas):
        raise ValueError("Entrada inesperada na pasta da pessoa")
    return linhas


def verificar_md5(caminho, linha):
    esperado = md5_catalogo(linha)
    if caminho.stat().st_size != linha["size"] or not esperado:
        return False
    with caminho.open("rb") as arquivo:
        return hashlib.file_digest(arquivo, "md5").hexdigest() == esperado


def transferir(linha, pasta, via_espelho=False):
    caminho = pasta / linha["path"].rsplit("/", 1)[-1]
    if caminho.exists():
        if not verificar_md5(caminho, linha):
            raise ValueError("Arquivo completo existente com MD5 divergente")
        return caminho
    parcial = caminho.with_suffix(caminho.suffix + ".part")
    tamanho = linha["size"]
    for tentativa in range(5):
        inicio = parcial.stat().st_size if parcial.exists() else 0
        try:
            if inicio < tamanho:
                fim = tamanho - 1
                url = (ESPELHO_V3 + quote(linha["path"].removeprefix("/V3/"), safe="/")
                       if via_espelho else TRANSFERENCIA + linha["id"])
                requisicao = Request(
                    url,
                    headers={"Range": f"bytes={inicio}-{fim}", "User-Agent": "Mozilla/5.0"},
                )
                with urlopen(requisicao, timeout=60) as resposta:
                    if (resposta.status != 206
                            or resposta.headers.get("Content-Range") != f"bytes {inicio}-{fim}/{tamanho}"):
                        raise OSError("Resposta sem o intervalo esperado")
                    with parcial.open("ab") as destino:
                        shutil.copyfileobj(resposta, destino, 1024 * 1024)
            if verificar_md5(parcial, linha):
                parcial.replace(caminho)
                return caminho
            if parcial.stat().st_size >= tamanho:
                raise ValueError("MD5 do arquivo baixado não confere")
        except HTTPError as erro:
            if erro.code not in {429, 500, 502, 503, 504}:
                raise
            if tentativa == 4:
                raise
            espera = erro.headers.get("Retry-After", "")
            print(f"Transferência HTTP {erro.code}. Aguardando para retomar.", flush=True)
            time.sleep(max(60, int(espera)) if espera.isdecimal() else 60 * (tentativa + 1))
        except (OSError, TimeoutError):
            if tentativa == 4:
                raise
            print("Transferência interrompida. Retomando o trecho faltante.", flush=True)
            time.sleep(10 * (tentativa + 1))
    raise RuntimeError("Não foi possível concluir a transferência")


def baixar_pessoa(raiz: Path, pessoa: str, segmentos: int, via_espelho=False):
    if not pessoa or not all(c in "0123456789-" for c in pessoa):
        raise ValueError("Identificador inválido para a pasta")
    brutos = raiz / "brutos"
    brutos.mkdir(exist_ok=True)
    pasta = brutos / pessoa
    if any(d != pasta and (not d.is_dir() or any(d.iterdir())) for d in brutos.iterdir()):
        raise ValueError("Outra pessoa ainda tem arquivos brutos em disco")
    pasta.mkdir(exist_ok=True)
    linhas = listar_edfs(pessoa)
    if len(linhas) != segmentos:
        raise ValueError("Número de EDFs não corresponde ao RML")
    faltam = 0
    for linha in linhas:
        caminho = pasta / linha["path"].rsplit("/", 1)[-1]
        parcial = caminho.with_suffix(".edf.part")
        recebido = caminho.stat().st_size if caminho.exists() else (
            parcial.stat().st_size if parcial.exists() else 0
        )
        faltam += max(0, linha["size"] - recebido)
    if shutil.disk_usage(pasta).free <= faltam:
        raise OSError("Sem espaço para concluir o paciente")
    arquivos = []
    with ThreadPoolExecutor(max_workers=4 if via_espelho else 1) as pool:
        for arquivo in pool.map(lambda linha: transferir(linha, pasta, via_espelho), linhas):
            arquivos.append(arquivo)
            print(f"EDF confirmado por MD5 ({len(arquivos)}/{segmentos}).", flush=True)
    return arquivos
