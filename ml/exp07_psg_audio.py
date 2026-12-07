"""Triagem e avaliação local da emenda PSG-Audio do EXP-07."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

from exp07_cap import aceita
from psg_audio import ler_rml, sortear
from psg_audio_download import TRANSFERENCIA, listar_edfs, transferir, verificar_md5


ROTULOS = {
    "Wake": (0, 0), "NonREM1": (1, 1), "NonREM2": (1, 1),
    "NonREM3": (1, 2), "REM": (2, 3), "NotScored": None,
}
TORAX = "Effort THO"
ABDOMEN = "Effort ABD"
MINIMO_REM = 20
MINIMO_NOITES = 20
REPLICAS = 10_000
SEMENTE = 20261203


@dataclass(frozen=True)
class Canal:
    rotulo: str
    amostras: int
    dimensao: str
    fisico_min: float
    fisico_max: float
    digital_min: int
    digital_max: int


@dataclass(frozen=True)
class Cabecalho:
    inicio: datetime
    registros: int
    segundos_registro: Decimal
    bytes_cabecalho: int
    canais: tuple[Canal, ...]

    @property
    def segundos(self):
        return self.registros * self.segundos_registro


def ler_cabecalho(caminho):
    with caminho.open("rb") as arquivo:
        fixo = arquivo.read(256)
        if (len(fixo) != 256 or fixo[:8].strip() != b"0"
                or fixo[192:236].strip() not in {b"", b"EDF", b"EDF+C"}):
            raise ValueError("EDF fora do formato contínuo esperado")
        quantidade = int(fixo[252:256])
        bytes_cabecalho = int(fixo[184:192])
        registros = int(fixo[236:244])
        periodo = Decimal(fixo[244:252].decode("ascii").strip())
        if (quantidade <= 0 or bytes_cabecalho != 256 * (quantidade + 1)
                or registros <= 0 or not periodo.is_finite() or periodo <= 0):
            raise ValueError("Grade EDF inválida")
        campos = arquivo.read(256 * quantidade)
    if len(campos) != 256 * quantidade:
        raise ValueError("Cabeçalho EDF truncado")

    def campo(offset, largura, indice):
        inicio = offset * quantidade + largura * indice
        return campos[inicio:inicio + largura].decode("latin-1").strip()

    canais = tuple(
        Canal(campo(0, 16, i), int(campo(216, 8, i)), campo(96, 8, i),
              float(campo(104, 8, i)), float(campo(112, 8, i)),
              int(campo(120, 8, i)), int(campo(128, 8, i)))
        for i in range(quantidade)
    )
    if (any(c.amostras <= 0 for c in canais)
            or caminho.stat().st_size != bytes_cabecalho + 2 * registros * sum(c.amostras for c in canais)):
        raise ValueError("Extensão EDF incompatível com a grade declarada")
    inicio = datetime.strptime(fixo[168:184].decode("ascii"), "%d.%m.%y%H.%M.%S")
    return Cabecalho(inicio, registros, periodo, bytes_cabecalho, canais)


def cintas(cabecalho):
    rotulos = [canal.rotulo for canal in cabecalho.canais]
    esforco = [r for r in rotulos if r.casefold().startswith("effort")]
    if (rotulos.count(TORAX) != 1 or rotulos.count(ABDOMEN) > 1
            or any(r not in {TORAX, ABDOMEN} for r in esforco)):
        raise ValueError("Canal de esforço ausente ou ambíguo")
    return rotulos.index(TORAX), rotulos.index(ABDOMEN) if ABDOMEN in rotulos else None


def alinhar(estudo, cabecalhos):
    ordem = sorted(range(len(cabecalhos)), key=lambda i: cabecalhos[i].inicio)
    if len(ordem) != len(estudo.segmentos):
        raise ValueError("Número de segmentos divergente")
    cobertura = []
    for i, segmento in zip(ordem, estudo.segmentos):
        cab = cabecalhos[i]
        inicio = Decimal(str((cab.inicio - estudo.inicio).total_seconds()))
        fim = inicio + cab.segundos
        if (abs((cab.inicio - segmento.inicio).total_seconds()) > 1
                or cab.segundos != Decimal(str(segmento.segundos))):
            raise ValueError("Início ou duração diverge do RML")
        if cobertura and inicio <= cobertura[-1][1]:
            if inicio < cobertura[-1][1]:
                raise ValueError("Segmentos EDF sobrepostos ou duplicados")
            cobertura[-1] = (cobertura[-1][0], fim)
        else:
            cobertura.append((inicio, fim))
    if any(not any(a <= t and t + 30 <= b for a, b in cobertura) for t, _ in estudo.epocas):
        raise ValueError("Época pontuada sem cobertura EDF integral")
    return ordem


def salvar_json(caminho, valor):
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(valor, ensure_ascii=False, indent=2), encoding="utf-8")
    temporario.replace(caminho)


def candidatos(raiz):
    pasta = raiz / "rml"
    manifesto = json.loads((raiz / "manifesto-rml.json").read_text(encoding="utf-8-sig"))
    if len(manifesto) != 194 or len(list(pasta.glob("*.rml"))) != 194:
        raise ValueError("Esperados os 194 RMLs da interseção do EXP-03")
    noites = {}
    for linha in manifesto:
        arquivo = pasta / Path(linha["path"]).name
        if not verificar_md5(arquivo, linha):
            raise ValueError("MD5 do RML diverge do manifesto oficial")
        estudo = ler_rml(arquivo)
        if sum(r == "REM" for _, r in estudo.epocas) >= MINIMO_REM:
            noites[arquivo.stem] = estudo
    total, amostra = sortear(pasta)
    if total != len(noites) or total != 64 or len(amostra) != 25:
        raise ValueError("Funil dos RMLs diverge da emenda")
    return dict(sorted(noites.items())), set(amostra)


class Transferencia:
    def __init__(self):
        self.recusa_origem = None

    def baixar(self, linha, pasta):
        if self.recusa_origem is None:
            requisicao = Request(TRANSFERENCIA + linha["id"], headers={
                "Range": "bytes=0-0", "User-Agent": "Mozilla/5.0",
            })
            try:
                with urlopen(requisicao, timeout=30) as resposta:
                    esperado = f"bytes 0-0/{linha['size']}"
                    if resposta.status != 206 or resposta.headers.get("Content-Range") != esperado:
                        self.recusa_origem = f"HTTP {resposta.status}, intervalo indisponível"
            except HTTPError as erro:
                if erro.code not in {403, 429, 503}:
                    raise
                self.recusa_origem = f"HTTP {erro.code}"
            if self.recusa_origem:
                print(f"Origem recusou a transferência ({self.recusa_origem}). Espelho fixado.", flush=True)
        via_espelho = self.recusa_origem is not None
        try:
            return transferir(linha, pasta, via_espelho=via_espelho)
        except ValueError as erro:
            if not via_espelho or "MD5" not in str(erro):
                raise
        nome = linha["path"].rsplit("/", 1)[-1]
        destino = pasta / nome
        destino.with_suffix(destino.suffix + ".part").unlink(missing_ok=True)
        destino.unlink(missing_ok=True)
        print("MD5 divergente no espelho. Tentando o original na ScienceDB.", flush=True)
        return transferir(linha, pasta, via_espelho=False)


@contextmanager
def baixar_noite(raiz, linhas, transferencia):
    pasta = raiz / "brutos"
    pasta.mkdir(exist_ok=True)
    nomes = {linha["path"].rsplit("/", 1)[-1] for linha in linhas}
    if (len(nomes) != len(linhas) or any(Path(n).name != n or ":" in n for n in nomes)
            or pasta.resolve() != raiz.resolve() / "brutos"):
        raise ValueError("Pasta ou nome de EDF inválido")
    autorizados = nomes | {n + ".part" for n in nomes}
    if any(p.name not in autorizados or not p.is_file() or p.is_symlink() for p in pasta.iterdir()):
        raise ValueError("Outra transferência ou arquivo inesperado na pasta de brutos")
    try:
        # O transferidor verifica tamanho e MD5 antes de entregar cada EDF.
        concorrencia = 8 if transferencia.recusa_origem else 4
        with ThreadPoolExecutor(max_workers=concorrencia) as pool:
            arquivos = list(pool.map(lambda linha: transferencia.baixar(linha, pasta), linhas))
        yield arquivos
    finally:
        for nome in autorizados:
            (pasta / nome).unlink(missing_ok=True)


def auditar(raiz, noites, amostra, transferencia):
    arquivo = raiz / "cabecalhos-local.json"
    auditoria = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
    recusas = resumir_cabecalhos(auditoria)["recusas_origem"]
    if recusas:
        transferencia.recusa_origem = recusas[0]
    for posicao, pessoa in enumerate(noites, 1):
        if pessoa in auditoria:
            continue
        linhas = listar_edfs(pessoa)
        if len({Path(linha["path"]).name for linha in linhas}) != len(linhas):
            raise ValueError("Nomes EDF duplicados no manifesto")
        with baixar_noite(raiz, linhas, transferencia) as caminhos:
            cabecalhos = [ler_cabecalho(p) for p in caminhos]
        perfis = []
        for cab in cabecalhos:
            for canal in cab.canais:
                if canal.rotulo.casefold().startswith("effort"):
                    perfis.append({**asdict(canal), "taxa": float(canal.amostras / cab.segundos_registro)})
        try:
            selecao = [cintas(cab) for cab in cabecalhos]
        except ValueError:
            selecao = []
        torax = bool(selecao)
        duas = torax and all(abd is not None for _, abd in selecao)
        auditoria[pessoa] = {
            "linhas": linhas, "perfis": perfis, "torax": torax, "duas": duas,
            "segmentos": [{"inicio": c.inicio.isoformat(), "registros": c.registros,
                          "periodo": str(c.segundos_registro)} for c in cabecalhos],
            "audio": pessoa in amostra, "recusa_origem": transferencia.recusa_origem,
        }
        salvar_json(arquivo, auditoria)
        print(f"Cabeçalhos com MD5 conferido: {posicao}/{len(noites)} noites.", flush=True)
    if set(auditoria) != set(noites):
        raise ValueError("A auditoria de cabeçalhos precisa cobrir as 64 candidatas")
    resumo = resumir_cabecalhos(auditoria)
    salvar_json(raiz / "cabecalhos-agregados.json", resumo)
    print(json.dumps(resumo, ensure_ascii=False, indent=2), flush=True)


def resumir_cabecalhos(auditoria):
    perfis = Counter(json.dumps(p, sort_keys=True, ensure_ascii=False)
                     for noite in auditoria.values() for p in noite["perfis"])
    return {
        "candidatas": len(auditoria), "segmentos": sum(len(n["linhas"]) for n in auditoria.values()),
        "torax": sum(n["torax"] for n in auditoria.values()),
        "duas": sum(n["duas"] for n in auditoria.values()),
        "excluidas_canal": sum(not n["torax"] for n in auditoria.values()),
        "perfis": [{**json.loads(p), "segmentos": total} for p, total in sorted(perfis.items())],
        "recusas_origem": sorted({n["recusa_origem"] for n in auditoria.values() if n["recusa_origem"]}),
    }


def fechar_funil(raiz, noites):
    auditoria = json.loads((raiz / "cabecalhos-local.json").read_text(encoding="utf-8"))
    if set(auditoria) != set(noites) or not (raiz / "cabecalhos-agregados.json").is_file():
        raise ValueError("Conferir todos os cabeçalhos antes de validar o relógio")
    desvios_inicio, desvios_duracao = [], []
    for pessoa, noite in auditoria.items():
        estudo = noites[pessoa]
        cabecalhos = [Cabecalho(datetime.fromisoformat(s["inicio"]), s["registros"],
                                Decimal(s["periodo"]), 0, ()) for s in noite["segmentos"]]
        if len(cabecalhos) == len(estudo.segmentos):
            for cab, segmento in zip(sorted(cabecalhos, key=lambda c: c.inicio), estudo.segmentos):
                desvios_inicio.append(abs((cab.inicio - segmento.inicio).total_seconds()))
                desvios_duracao.append(float(abs(cab.segundos - Decimal(str(segmento.segundos)))))
        try:
            alinhar(estudo, cabecalhos)
            noite["relogio"] = None
        except ValueError as erro:
            noite["relogio"] = str(erro)
    elegiveis = [n for n in auditoria.values() if n["torax"] and n["relogio"] is None]
    resumo = {
        **resumir_cabecalhos(auditoria),
        "excluidas_relogio": dict(Counter(n["relogio"] for n in auditoria.values()
                                         if n["torax"] and n["relogio"] is not None)),
        "elegiveis": len(elegiveis), "audio": sum(n["audio"] for n in elegiveis),
        "maior_desvio_inicio_s": max(desvios_inicio, default=None),
        "maior_desvio_duracao_s": max(desvios_duracao, default=None),
    }
    salvar_json(raiz / "auditoria-local.json", auditoria)
    salvar_json(raiz / "funil-agregado.json", resumo)
    print(json.dumps(resumo, ensure_ascii=False, indent=2), flush=True)


def ler_cinta(caminho, cabecalho, indice):
    canal = cabecalho.canais[indice]
    primeiro = sum(c.amostras for c in cabecalho.canais[:indice])
    largura = sum(c.amostras for c in cabecalho.canais)
    if canal.digital_min >= canal.digital_max:
        raise ValueError("Escala digital da cinta inválida")
    ganho = (canal.fisico_max - canal.fisico_min) / (canal.digital_max - canal.digital_min)
    if not np.isfinite(ganho) or ganho <= 0:
        raise ValueError("Escala física da cinta inválida")
    dados = np.memmap(caminho, dtype="<i2", mode="r", offset=cabecalho.bytes_cabecalho,
                      shape=(cabecalho.registros, largura))
    valores = dados[:, primeiro:primeiro + canal.amostras].astype(float).ravel()
    del dados
    return (valores - canal.digital_min) * ganho + canal.fisico_min


def escala(canal):
    unidade = canal.dimensao.casefold().replace("μ", "u").replace("µ", "u")
    un_volts = {"v": 1.0, "mv": 1e-3, "uv": 1e-6, "nv": 1e-9}
    return ("v", un_volts[unidade]) if unidade in un_volts else (unidade, 1.0)


def alinhar_cintas(estudo, cabecalhos, caminhos, duas):
    from scipy.signal import resample_poly

    ordem = alinhar(estudo, cabecalhos)
    selecoes = [cintas(cabecalhos[i]) for i in ordem]
    dimensoes = {escala(cabecalhos[i].canais[canal])[0]
                 for i, indices in zip(ordem, selecoes) for canal in indices[:2 if duas else 1]}
    if len(dimensoes) != 1:
        raise ValueError("Dimensões físicas das cintas incompatíveis")
    ultimo = cabecalhos[ordem[-1]]
    fim = Decimal(str((ultimo.inicio - estudo.inicio).total_seconds())) + ultimo.segundos
    sinais = np.zeros((2 if duas else 1, int(fim // 30) * 7680))
    for coluna in range(len(sinais)):
        blocos = []
        for i, indices in zip(ordem, selecoes):
            cab = cabecalhos[i]
            canal = cab.canais[indices[coluna]]
            taxa = Fraction(canal.amostras) / Fraction(cab.segundos_registro)
            inicio = int((cab.inicio - estudo.inicio).total_seconds() * 256)
            fim_segmento = inicio + Fraction(cab.segundos) * 256
            if fim_segmento.denominator != 1:
                raise ValueError("Fim do segmento incompatível com a grade de 256 Hz")
            valores = ler_cinta(caminhos[i], cab, indices[coluna]) * escala(canal)[1]
            if blocos and blocos[-1][1] == inicio and blocos[-1][2] == taxa:
                anterior, _, _, partes = blocos[-1]
                blocos[-1] = (anterior, int(fim_segmento), taxa, [*partes, valores])
            else:
                blocos.append((inicio, int(fim_segmento), taxa, [valores]))
        for inicio, fim_segmento, taxa, partes in blocos:
            valores = np.concatenate(partes)
            razao = 256 / taxa
            if razao != 1:
                valores = resample_poly(valores, razao.numerator, razao.denominator,
                                        window=("kaiser", 5), padtype="constant", cval=0)
            if len(valores) != fim_segmento - inicio:
                raise ValueError("Extensão reamostrada incompatível com o segmento")
            a, b = max(inicio, 0), min(fim_segmento, sinais.shape[1])
            if b > a:
                sinais[coluna, a:b] = valores[a - inicio:b - inicio]
    return sinais


def elegiveis(raiz, noites):
    auditoria = json.loads((raiz / "auditoria-local.json").read_text(encoding="utf-8"))
    if set(auditoria) != set(noites) or not (raiz / "funil-agregado.json").is_file():
        raise ValueError("O funil precisa estar completo antes de ler sinais")
    return {p: n for p, n in auditoria.items() if n["torax"] and n["relogio"] is None}


def qualidade(raiz, noites, transferencia):
    from boas_respiracao import medir_epoca
    from ressleepnet_boas import preparar

    selecionadas = elegiveis(raiz, noites)
    if len(selecionadas) < MINIMO_NOITES:
        raise ValueError("Parada do pré-registro: menos de 20 noites elegíveis")
    resumo_cabecalhos = json.loads((raiz / "cabecalhos-agregados.json").read_text(encoding="utf-8"))
    recusas = resumo_cabecalhos["recusas_origem"]
    if recusas:
        transferencia.recusa_origem = recusas[0]
    arquivo = raiz / "qualidade-local.json"
    grupos = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
    entradas = raiz / "entradas"
    entradas.mkdir(exist_ok=True)
    for posicao, (pessoa, noite) in enumerate(selecionadas.items(), 1):
        destino = entradas / f"{pessoa}.npz"
        if pessoa in grupos and (destino.is_file() or grupos[pessoa].get("erro_preparacao")):
            continue
        estudo = noites[pessoa]
        with baixar_noite(raiz, noite["linhas"], transferencia) as caminhos:
            cabecalhos = [ler_cabecalho(p) for p in caminhos]
            sinais = alinhar_cintas(estudo, cabecalhos, caminhos, noite["duas"])
        torax = sinais[0].reshape(-1, 7680)
        falhas = sum(not medir_epoca(torax[t // 30])[0] for t, _ in estudo.epocas)
        pontuadas = len(estudo.epocas)
        grupo = {"falhas": falhas, "pontuadas": pontuadas, "aceita": aceita(falhas, pontuadas)}
        try:
            modelos = {"torax": preparar(sinais[0], len(torax))}
            if noite["duas"]:
                modelos["soma"] = preparar(sinais.sum(axis=0), len(torax))
        except ValueError as erro:
            grupo["erro_preparacao"] = str(erro)
        else:
            with destino.with_suffix(".tmp").open("wb") as tmp:
                np.savez(tmp, **modelos)
            destino.with_suffix(".tmp").replace(destino)
        grupos[pessoa] = grupo
        salvar_json(arquivo, grupos)
        print(f"Regra de qualidade aplicada: {posicao}/{len(selecionadas)} noites.", flush=True)
    if set(grupos) != set(selecionadas):
        raise ValueError("A atribuição dos grupos diverge das noites elegíveis")
    aceitas = sum(g["aceita"] for g in grupos.values())
    resumo = {"aceitas": aceitas, "rejeitadas": len(grupos) - aceitas, "cobertura": aceitas / len(grupos),
              "erros_preparacao": dict(Counter(g["erro_preparacao"] for g in grupos.values()
                                              if "erro_preparacao" in g))}
    salvar_json(raiz / "qualidade-agregada.json", resumo)
    print(json.dumps(resumo), flush=True)


def matrizes(estudo, probabilidades):
    from ressleepnet_boas import MAX_EPOCAS, classes_modelo

    referencias = [(t // 30, ROTULOS[r]) for t, r in estudo.epocas if ROTULOS[r] is not None]
    janela = [(i, r) for i, r in referencias if i < MAX_EPOCAS]
    indices = [i for i, _ in janela]
    saida = {}
    for n in (3, 4):
        verdade = np.array([r[n - 3] for _, r in janela], dtype=int)
        predicao = classes_modelo(probabilidades[indices], n)
        saida[n] = np.bincount(n * verdade + predicao, minlength=n ** 2).reshape(n, n)
    cauda = [r for i, r in referencias if i >= MAX_EPOCAS]
    return saida, (len(cauda), sum(r[0] == 2 for r in cauda))


def numero(valor):
    return float(valor) if np.isfinite(valor) else None


def resumo_grupo(matrizes_noite, grupos, caudas, n):
    from psg_audio_avaliar import resumir

    total = matrizes_noite.sum(axis=0)
    kappa, sensibilidade = resumir(total)
    dispersao, _ = resumir(matrizes_noite)
    definidos = dispersao[np.isfinite(dispersao)]
    falhas = [g["falhas"] / g["pontuadas"] for g in grupos]
    pontuadas = sum(g["pontuadas"] for g in grupos)
    epocas_janela = int(total.sum())
    return {
        "pessoas": len(grupos), "noites": len(grupos), "epocas": epocas_janela,
        "matriz": total.reshape(n, n).tolist(), "kappa": numero(kappa),
        "sensibilidade_rem": numero(sensibilidade[-1]),
        "kappa_pessoa_p0_p25_p50_p75_p100": np.percentile(definidos, [0, 25, 50, 75, 100]).tolist()
        if len(definidos) else [], "kappa_pessoa_indefinido": len(dispersao) - len(definidos),
        "fracoes_sem_frequencia_p0_p25_p50_p75_p100": np.percentile(falhas, [0, 25, 50, 75, 100]).tolist()
        if falhas else [], "fracao_sem_frequencia": sum(g["falhas"] for g in grupos) / pontuadas
        if pontuadas else None, "cobertura_epocas": epocas_janela / pontuadas if pontuadas else None,
        "noites_com_cauda": sum(a > 0 for a, _ in caudas), "epocas_cauda": sum(a for a, _ in caudas),
        "rem_cauda": sum(b for _, b in caudas),
    }


def comparar(matrizes_noite, aceitas, grupos):
    from psg_audio_avaliar import intervalo, resumir

    contagem = len(grupos)
    rng = np.random.default_rng(SEMENTE)
    indices = rng.integers(0, contagem, size=(REPLICAS, contagem))
    matrizes_aceitas = matrizes_noite * aceitas[:, None, None]
    matrizes_rejeitadas = matrizes_noite * (~aceitas)[:, None, None]
    ka, _ = resumir(matrizes_aceitas[indices].sum(axis=1))
    kr, _ = resumir(matrizes_rejeitadas[indices].sum(axis=1))
    diferencas = ka - kr
    ic = intervalo(diferencas)
    return {"ic95": ic, "replicas": REPLICAS, "semente": SEMENTE,
            "replicas_indefinidas": int(np.count_nonzero(~np.isfinite(diferencas)))}


def resultados(noites, grupos, caudas):
    aceitas = np.array([g["aceita"] for g in grupos], dtype=bool)
    recortes = {"aceitas": aceitas, "rejeitadas": ~aceitas, "todas": np.ones(len(grupos), dtype=bool)}
    resultado = {"cobertura": float(aceitas.mean())}
    for n in (3, 4):
        matrizes_noite = np.stack([noite[n] for noite in noites])
        resultado[str(n)] = {
            nome: resumo_grupo(matrizes_noite[mascara], [g for g, incluir in zip(grupos, mascara) if incluir],
                               [c for c, incluir in zip(caudas, mascara) if incluir], n)
            for nome, mascara in recortes.items()
        }
    delta = comparar(np.stack([noite[3] for noite in noites]), aceitas, grupos)
    a = resultado["3"]["aceitas"]
    r = resultado["3"]["rejeitadas"]
    h1_definida = a["kappa"] is not None and a["sensibilidade_rem"] is not None
    h2_definida = a["kappa"] is not None and r["kappa"] is not None
    delta["diferenca"] = a["kappa"] - r["kappa"] if h2_definida else None
    h2_confirmatoria = h2_definida and r["noites"] >= 5 and delta["ic95"][0] is not None
    resultado["h1"] = a["kappa"] >= 0.40 and a["sensibilidade_rem"] >= 0.50 if h1_definida else None
    resultado["h2"] = {**delta, "passou": delta["ic95"][0] > 0 if h2_confirmatoria else None}
    return resultado


def figura(resultado, destino):
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.ticker import FuncFormatter

    grupos = [resultado["3"][nome] for nome in ("aceitas", "rejeitadas", "todas")]
    fig, ax = plt.subplots(figsize=(7.5, 4.2), layout="constrained")
    for pos, (grupo, cor) in enumerate(zip(grupos, ("#24796b", "#bf6024", "#567184"))):
        kappa = grupo["kappa"]
        if kappa is None:
            ax.text(pos, 0.04, "Sem estimativa", ha="center")
        else:
            ax.bar(pos, kappa, width=0.58, color=cor)
            ax.annotate(f"{kappa:.3f}".replace(".", ","), (pos, kappa), xytext=(0, 5),
                        textcoords="offset points", ha="center")
    nomes = ("Aceitas", "Rejeitadas", "Todas")
    rotulos = [f"{nome}\n{g['noites']} noites" for nome, g in zip(nomes, grupos)]
    cobertura = f"{resultado['cobertura']:.1%}".replace(".", ",")
    ax.set(xticks=range(3), xticklabels=rotulos, ylabel="κ agregado de Cohen (3 classes)",
           title=f"Regra de qualidade das cintas na PSG-Audio\nCobertura de {cobertura}")
    ax.axhline(0, color="#59616a", linewidth=0.8)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda valor, _: f"{valor:.1f}".replace(".", ",")))
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    fig.savefig(destino, dpi=180)
    plt.close(fig)


def avaliar(raiz, noites, upstream):
    from ressleepnet_boas import iniciar, prever

    selecionadas = elegiveis(raiz, noites)
    grupos = json.loads((raiz / "qualidade-local.json").read_text(encoding="utf-8"))
    if (len(selecionadas) < MINIMO_NOITES or set(grupos) != set(selecionadas)
            or not (raiz / "qualidade-agregada.json").is_file()):
        raise ValueError("Funil e regra de qualidade devem estar completos antes da inferência")
    if any(g.get("erro_preparacao") or not (raiz / "entradas" / f"{p}.npz").is_file()
           for p, g in grupos.items()):
        raise ValueError("A preparação não produziu uma entrada válida para todas as elegíveis")
    principal, secundaria, caudas = [], [], []
    with TemporaryDirectory(dir=raiz) as tmp:
        pasta = Path(tmp)
        processo = iniciar(upstream.resolve(), pasta)
        try:
            for posicao, pessoa in enumerate(selecionadas, 1):
                with np.load(raiz / "entradas" / f"{pessoa}.npz", allow_pickle=False) as sinais:
                    torax, cauda = matrizes(noites[pessoa], prever(processo, pasta, sinais["torax"]))
                    if "soma" in sinais:
                        soma, _ = matrizes(noites[pessoa], prever(processo, pasta, sinais["soma"]))
                    else:
                        soma = torax
                principal.append(soma)
                secundaria.append(torax)
                caudas.append(cauda)
                print(f"Inferência em {posicao}/{len(selecionadas)} noites.", flush=True)
        finally:
            processo.stdin.close()
            processo.wait(timeout=30)
            processo.stdout.close()
    grupos_ordenados = [grupos[p] for p in selecionadas]
    agregado = resultados(principal, grupos_ordenados, caudas)
    torax = resultados(secundaria, grupos_ordenados, caudas)
    agregado["somente_torax"] = {n: torax[n] for n in ("3", "4")}
    salvar_json(raiz / "resultado-agregado.json", agregado)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origem", type=Path)
    parser.add_argument("raiz", type=Path)
    parser.add_argument("--etapa", choices=("cabecalhos", "relogio", "qualidade", "inferir", "figura"),
                        default="cabecalhos")
    parser.add_argument("--upstream", type=Path)
    parser.add_argument("--figura", type=Path)
    args = parser.parse_args()
    if args.etapa == "figura":
        if args.figura is None:
            parser.error("A geração da figura requer --figura")
        resultado = json.loads((args.raiz / "resultado-agregado.json").read_text(encoding="utf-8"))
        figura(resultado, args.figura)
        return
    if args.etapa == "inferir" and args.upstream is None:
        parser.error("A inferência requer --upstream")
    noites, amostra = candidatos(args.origem)
    args.raiz.mkdir(exist_ok=True)
    transferencia = Transferencia()
    if args.etapa == "cabecalhos":
        auditar(args.raiz, noites, amostra, transferencia)
    elif args.etapa == "relogio":
        fechar_funil(args.raiz, noites)
    elif args.etapa == "qualidade":
        qualidade(args.raiz, noites, transferencia)
    else:
        avaliar(args.raiz, noites, args.upstream)


if __name__ == "__main__":
    main()
