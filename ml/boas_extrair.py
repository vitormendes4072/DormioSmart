"""Seleciona a BOAS por metadados e guarda apenas características por época."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path

import pandas as pd

from boas_dados import baixar_edf, ler_cinta, ler_hipnograma, ler_tsv, metadado, prefixo
from boas_respiracao import COLUNAS_R, COLUNAS_R_MAIS, SEGUNDOS_EPOCA, TAXA, medir_epoca


def selecionar():
    cadastro = ler_tsv(metadado("participants.tsv"))

    def checar(linha):
        noite = linha["participant_id"]
        p = prefixo(noite)
        canais = ler_tsv(metadado(p + "_channels.tsv"))
        if not any(c["name"] == "PSG_THOR" for c in canais):
            return linha, "sem_cinta", ()
        epocas = ler_hipnograma(metadado(p + "_events.tsv"))
        motivo = "elegivel" if epocas.count("REM") >= 20 else "rem_insuficiente"
        return linha, motivo, epocas

    ordem = sorted(cadastro, key=lambda l: int(l["participant_id"].removeprefix("sub-")))
    if len(ordem) != 128 or len({l["pid"] for l in ordem}) != 100:
        raise ValueError("Manifesto da BOAS diverge da versão verificada")
    escolhidas = {}
    pessoas_com_cinta = set()
    noites = Counter()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for linha, motivo, epocas in pool.map(checar, ordem):
            pid = linha["pid"]
            if motivo != "sem_cinta":
                pessoas_com_cinta.add(pid)
            if motivo == "elegivel":
                if pid in escolhidas:
                    motivo = "outra_noite_elegivel_da_mesma_pessoa"
                else:
                    escolhidas[pid] = (linha["participant_id"], epocas)
            noites[motivo] += 1
    pessoas = {
        "elegiveis": len(escolhidas),
        "sem_cinta": len({l["pid"] for l in ordem} - pessoas_com_cinta),
        "com_cinta_sem_rem_suficiente": len(pessoas_com_cinta - escolhidas.keys()),
    }
    return list(escolhidas.values()), {"noites": dict(noites), "pessoas": pessoas}


def extrair(cinta, epocas):
    registros = []
    anterior_t, anterior_rpm = None, math.nan
    for i, estagio in enumerate(epocas):
        if estagio is None:
            continue
        t = i * SEGUNDOS_EPOCA
        sinal = cinta[t * TAXA:(t + SEGUNDOS_EPOCA) * TAXA]
        detectada, rpm, *ampliadas = medir_epoca(sinal)
        delta = rpm - anterior_rpm if anterior_t == t - SEGUNDOS_EPOCA else math.nan
        registros.append((t, estagio, detectada, rpm, delta, abs(delta), *ampliadas))
        anterior_t, anterior_rpm = t, rpm
    return pd.DataFrame(registros, columns=("segundos", "estagio") + COLUNAS_R + COLUNAS_R_MAIS)


def gravar_json(caminho, valor):
    parcial = caminho.with_suffix(".json.part")
    parcial.write_text(json.dumps(valor, ensure_ascii=False, indent=2), encoding="utf-8")
    parcial.replace(caminho)


def executar(raiz, *, piloto=False):
    raiz.mkdir(exist_ok=True, parents=True)
    pastatabelas = raiz / "epocas"
    pastatabelas.mkdir(exist_ok=True)
    escolhidas, selecao = selecionar()
    gravar_json(raiz / "selecao-agregada.json", selecao)
    total = len(escolhidas)
    print(json.dumps(selecao, ensure_ascii=False), flush=True)
    if total < 20:
        raise ValueError(f"Somente {total} pessoas elegíveis; nenhum EDF aberto")
    for i, (noite, epocas) in enumerate(escolhidas[:1] if piloto else escolhidas, 1):
        tabela = pastatabelas / f"{noite}.csv"
        auditoria = tabela.with_suffix(".json")
        if tabela.is_file() and auditoria.is_file():
            continue
        arquivo = baixar_edf(noite, raiz / "brutos")
        try:
            dados = json.loads(metadado(prefixo(noite) + "_eeg.json"))
            cab, cinta = ler_cinta(arquivo, epocas, dados["RecordingDuration"])
            resumo = {
                "onset_primeira_epoca_s": 0,
                "primeira_amostra_bids": 1,
                "duracao_edf_s": float(cab.registros * cab.segundos),
                "epocas_completas_edf": cab.total_thor // (SEGUNDOS_EPOCA * TAXA),
                "epocas_stage_hum": len(epocas),
                "cauda_incompleta_s": cab.total_thor / TAXA - len(epocas) * SEGUNDOS_EPOCA,
                "epocas_sem_estagio": epocas.count(None),
                "codigo_local": dados.get("InstitutionName"),
            }
            if i == 1:
                print("Alinhamento piloto confirmado", json.dumps(resumo, ensure_ascii=False),
                      flush=True)
            medidas = extrair(cinta, epocas)
            if len(medidas) != len(epocas) - epocas.count(None):
                raise ValueError("Uma época com estágio ficou fora da extração")
            parcial = tabela.with_suffix(".csv.part")
            medidas.to_csv(parcial, index=False)
            parcial.replace(tabela)
            gravar_json(auditoria, resumo)
            print(f"Noite {i}/{total}: SHA-256 e relógio conferidos, tabela salva.", flush=True)
        finally:
            arquivo.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--piloto", action="store_true")
    args = parser.parse_args()
    executar(args.raiz, piloto=args.piloto)
