"""Seleciona noites da BOAS por metadados antes de abrir os EDFs."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path

from boas_dados import baixar_edf, ler_hipnograma, ler_tsv, metadado, prefixo
from exp05_alinhamento import (EEG_FAIXA, EEG_PSG, EOG_PSG, alinhar_eeg, ler_edf,
                               medir_ancoras_secundarias)

EIXOS = ("HB_IMU_1", "HB_IMU_2", "HB_IMU_3")
MINIMO_PESSOAS = 15


@dataclass(frozen=True)
class Noite:
    identificador: str
    epocas: tuple[str | None, ...]
    taxas: tuple[float, ...]


def prefixo_faixa(noite):
    return prefixo(noite).replace("_acq-psg", "_acq-headband")


def verificar_metadados(linha, ler):
    noite = linha["participant_id"]
    psg = {c["name"] for c in ler_tsv(ler(prefixo(noite) + "_channels.tsv"))}
    faixa = {c["name"]: c for c in ler_tsv(ler(prefixo_faixa(noite) + "_channels.tsv"))}
    tem_eixos = all(eixo in faixa for eixo in EIXOS)
    tem_cinta = "PSG_THOR" in psg
    if not tem_eixos or not tem_cinta:
        if not tem_eixos and not tem_cinta:
            return "sem_eixos_e_sem_cinta", None
        return ("sem_eixos" if not tem_eixos else "sem_cinta"), None
    epocas = ler_hipnograma(ler(prefixo(noite) + "_events.tsv"))
    if epocas.count("REM") < 20:
        return "rem_insuficiente", None
    taxas = tuple(float(faixa[eixo]["sampling_frequency"]) for eixo in EIXOS)
    return "selecionada", Noite(noite, epocas, taxas)


def selecionar(ler=metadado):
    cadastro = ler_tsv(ler("participants.tsv"))
    ordem = sorted(cadastro, key=lambda linha: int(linha["participant_id"].removeprefix("sub-")))
    if len(ordem) != 128 or len({linha["pid"] for linha in ordem}) != 100:
        raise ValueError("Cadastro diverge da versão 1.1.3 da BOAS")
    escolhidas = {}
    contagem = Counter()
    pessoas_com_pareamento = set()
    with ThreadPoolExecutor(max_workers=8) as pool:
        resultados = pool.map(lambda linha: verificar_metadados(linha, ler), ordem)
        for linha, (motivo, noite) in zip(ordem, resultados, strict=True):
            pid = linha["pid"]
            if motivo in {"selecionada", "rem_insuficiente"}:
                pessoas_com_pareamento.add(pid)
            if noite is not None:
                if pid in escolhidas:
                    motivo = "outra_noite_elegivel_da_mesma_pessoa"
                else:
                    escolhidas[pid] = noite
            contagem[motivo] += 1
    resumo = {
        "noites": dict(contagem),
        "pessoas": {
            "selecionadas": len(escolhidas),
            "sem_pareamento": 100 - len(pessoas_com_pareamento),
            "com_pareamento_sem_rem_suficiente": len(pessoas_com_pareamento - escolhidas.keys()),
        },
        "taxas_publicadas_por_eixo_hz": [
            sorted({noite.taxas[i] for noite in escolhidas.values()}) for i in range(len(EIXOS))
        ],
    }
    return list(escolhidas.values()), resumo


def conferir_grade_psg(psg, epocas):
    cinta = psg.sinais["PSG_THOR"]
    if cinta.taxa != 256 or len(cinta.valores) // (30 * 256) != len(epocas):
        raise ValueError("Grade do hipnograma diverge do EDF da PSG")


def resumir_relogios(faixa, psg):
    return {
        "diferenca_inicio_cabecalho_s": (faixa.inicio - psg.inicio).total_seconds(),
        "duracao_faixa_s": faixa.duracao,
        "duracao_psg_s": psg.duracao,
        "amostras_por_eixo_faixa": [len(faixa.sinais[eixo].valores) for eixo in EIXOS],
        "amostras_cinta": len(psg.sinais["PSG_THOR"].valores),
        "unidades_faixa_no_edf": [faixa.sinais[eixo].unidade for eixo in EIXOS],
    }


def avaliar_portao(noites, raiz):
    resumo = {"piloto": [], "exclusoes_depois_do_piloto": Counter(), "alinhadas": 0}
    for indice, noite in enumerate(noites):
        caminho_psg = caminho_faixa = None
        try:
            caminho_psg = baixar_edf(noite.identificador, raiz / "psg")
            caminho_faixa = baixar_edf(noite.identificador, raiz / "faixa", prefixo_edf=prefixo_faixa)
            relogios = {}
            try:
                faixa = ler_edf(caminho_faixa, (*EIXOS, *EEG_FAIXA))
                psg = ler_edf(caminho_psg, ("PSG_THOR", *EEG_PSG), (*EOG_PSG, "PSG_EMG"))
                relogios = resumir_relogios(faixa, psg)
                if tuple(faixa.sinais[eixo].taxa for eixo in EIXOS) != noite.taxas:
                    raise ValueError("Taxa dos eixos diverge dos metadados")
                principal = alinhar_eeg(faixa, psg)
                resultado = {"principal": principal}
                if indice < 3:
                    try:
                        resultado["secundarias"] = medir_ancoras_secundarias(faixa, psg, EIXOS)
                    except ValueError as erro:
                        resultado["secundarias"] = {"motivo": str(erro)}
                motivo = None if principal["passou"] else principal.get(
                    "motivo", "Deslocamento, deriva ou resíduo fora da tolerância"
                )
            except ValueError as erro:
                resultado = {}
                motivo = str(erro)
            passou = motivo is None
            if indice < 3:
                resumo["piloto"].append({"ordem": indice + 1, "passou": passou,
                                         "motivo": motivo, **relogios, **resultado})
            elif not passou:
                categoria = motivo.split(". ", 1)[0]
                resumo["exclusoes_depois_do_piloto"][categoria] += 1
            if passou:
                resumo["alinhadas"] += 1
            print(f"Portão 0, noite {indice + 1}/{len(noites)}: "
                  f"{'passou' if passou else motivo}", flush=True)
            if indice < 3 and not passou:
                resumo["passou"] = False
                return resumo
        finally:
            for caminho in (caminho_psg, caminho_faixa):
                if caminho is not None:
                    caminho.unlink(missing_ok=True)
    resumo["passou"] = resumo["alinhadas"] >= MINIMO_PESSOAS
    return resumo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, help="Destino local do resumo agregado de seleção")
    parser.add_argument("--portao", action="store_true", help="Verifica o alinhamento dos EDFs")
    args = parser.parse_args()
    noites, resumo = selecionar()
    args.saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resumo, ensure_ascii=False), flush=True)
    if len(noites) < MINIMO_PESSOAS:
        raise SystemExit("Portão 0: menos de 15 pessoas elegíveis. Nenhum EDF foi aberto.")

    if args.portao:
        portao = avaliar_portao(noites, args.saida.parent / "brutos")
        resumo["portao"] = portao
        args.saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not portao["passou"]:
            raise SystemExit("Portão 0 reprovado. Nenhuma análise de estágio foi executada.")


if __name__ == "__main__":
    main()
