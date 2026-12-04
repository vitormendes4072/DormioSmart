"""Triagem pré-registrada da CAP, sem ler amostras de sinal ou predições."""

from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
import re
from time import sleep
from urllib.request import Request, urlopen


CATALOGO = "https://physionet.org/content/capslpdb/1.0.0/"
ARQUIVOS = "https://physionet.org/files/capslpdb/1.0.0/"
TORAX = {"thorax", "thoracic", "torace", "toracico"}
ABDOMEN = {"abdomen", "abdominal", "addome", "abdo", "abd", "adddome"}
ROTULOS = {
    "W": (0, 0), "S1": (1, 1), "S2": (1, 1), "S3": (1, 2), "S4": (1, 2),
    "R": (2, 3), "REM": (2, 3), "MT": None, "": None,
}
EPOCA = 30
DIA = 86400


@dataclass(frozen=True)
class Cabecalho:
    inicio: datetime
    duracao: Decimal
    torax: tuple
    abdomen: tuple
    edf_descontinuo: bool
    extensao_incompativel: bool = False


@dataclass(frozen=True)
class Evento:
    hora: int
    duracao: Decimal
    rotulo: str


def estagio(rotulo):
    return ROTULOS[rotulo.strip().upper()]


def aceita(falhas, pontuadas):
    if not 0 <= falhas <= pontuadas or pontuadas == 0:
        raise ValueError("Contagens de épocas inválidas")
    return 4 * falhas <= pontuadas


def solicitar(url, intervalo=None):
    headers = {"Accept-Encoding": "identity"}
    if intervalo is not None:
        a, b = intervalo
        headers["Range"] = f"bytes={a}-{b}"
    for tentativa in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=30) as resposta:
                if intervalo is None:
                    return resposta.read()
                alcance = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",
                                       resposta.headers.get("Content-Range", ""))
                if resposta.status != 206 or not alcance or tuple(map(int, alcance.groups()[:2])) != intervalo:
                    raise ValueError("O servidor não entregou somente o cabeçalho solicitado")
                dados = resposta.read(b - a + 1)
                if len(dados) != b - a + 1:
                    raise ValueError("Cabeçalho incompleto")
                return dados, int(alcance[3])
        except OSError:
            if tentativa == 2:
                raise
            sleep(tentativa + 1)


def ler_cabecalho(noite):
    url = f"{ARQUIVOS}{noite}.edf"
    guia, tamanho = solicitar(url, (0, 255))
    n = int(guia[252:256])
    n_bytes = int(guia[184:192])
    if not 0 < n <= 200 or n_bytes != 256 * (n + 1):
        raise ValueError("Estrutura de cabeçalho EDF incompatível")
    canais, tamanho_confirmado = solicitar(url, (256, n_bytes - 1))
    s = Decimal(guia[244:252].decode().strip())
    if s <= 0 or tamanho != tamanho_confirmado:
        raise ValueError("Duração de registro ou tamanho EDF inconsistente")
    amostras = [int(canais[216*n + 8*i:216*n + 8*(i+1)]) for i in range(n)]
    if min(amostras) <= 0:
        raise ValueError("Quantidade de amostras inválida")
    registros, sobra = divmod(tamanho - n_bytes, 2 * sum(amostras))
    n_declarado = int(guia[236:244])
    fora_do_tamanho = bool(sobra or registros <= 0 or n_declarado not in (-1, registros))
    nomes = [re.sub(r"[^a-z0-9]", "", canais[i*16:(i+1)*16].decode("latin1").lower())
             for i in range(n)]
    torax = tuple(Decimal(a) / s for nome, a in zip(nomes, amostras) if nome in TORAX)
    abd = tuple(Decimal(a) / s for nome, a in zip(nomes, amostras) if nome in ABDOMEN)
    inicio = datetime.strptime(guia[168:184].decode(), "%d.%m.%y%H.%M.%S")
    duracao = s * (n_declarado if n_declarado > 0 else registros)
    return Cabecalho(inicio, duracao, torax, abd, guia[192:236].startswith(b"EDF+D"),
                     fora_do_tamanho)


def segundos(hora):
    campos = re.fullmatch(r"(\d{1,2})([.:])(\d{2})\2(\d{2})", hora.strip())
    if not campos:
        raise ValueError("Formato do relógio REMlogic inválido")
    h, m, s = map(int, (campos[1], campos[3], campos[4]))
    if not (0 <= h < 24 and 0 <= m < 60 and 0 <= s < 60):
        raise ValueError("Hora de evento inválida")
    return h * 3600 + m * 60 + s


def ler_relatorio(texto):
    dados = list(csv.reader(StringIO(texto), delimiter="\t"))
    for i, linha in enumerate(dados):
        cab = [c.strip().lower() for c in linha]
        if cab and cab[0] == "sleep stage":
            break
    else:
        raise ValueError("Tabela de eventos REMlogic ausente")
    rotulo, hora = cab.index("sleep stage"), cab.index("time [hh:mm:ss]")
    evento, duracao = cab.index("event"), cab.index("duration[s]")
    eventos = []
    for linha in dados[i + 1:]:
        if len(linha) <= max(rotulo, hora, evento, duracao):
            if any(c.strip() for c in linha):
                raise ValueError("Linha REMlogic incompleta")
            continue
        tipo = linha[evento].strip().upper()
        if tipo.startswith("SLEEP-") or tipo == "MT":
            eventos.append(Evento(segundos(linha[hora]), Decimal(linha[duracao]),
                                  linha[rotulo]))
    metadados = {linha[0].strip().lower().rstrip(":"): linha[1].strip()
                 for linha in dados[:i] if len(linha) >= 2 and linha[1].strip()}
    return eventos, metadados


def alinhar(cab, eventos, metadados):
    """Confere horários, extensão e grade antes de interpretar os rótulos."""
    if not eventos:
        return {"macroestrutura_ausente"}, None
    origem = cab.inicio.hour * 3600 + cab.inicio.minute * 60 + cab.inicio.second
    erros = set()
    if cab.extensao_incompativel:
        erros.add("tamanho_do_edf")
    if cab.edf_descontinuo:
        erros.add("edf_descontinuo")
    if "recording date" in metadados:
        datas = set()
        for formato in ("%d/%m/%Y", "%m/%d/%Y"):
            try:
                datas.add(datetime.strptime(metadados["recording date"], formato).date())
            except ValueError:
                continue
        if cab.inicio.date() not in datas:
            erros.add("data_de_aquisicao")
    for chave in ("recording start", "recording start time", "start time"):
        if chave in metadados:
            desvio = (segundos(metadados[chave]) - origem + DIA // 2) % DIA - DIA // 2
            if abs(desvio) > 1:
                erros.add("inicio_de_aquisicao")
    offsets = []
    deslocamento = 0
    anterior = eventos[0].hora
    if anterior - origem < -DIA // 2:
        deslocamento = DIA
    elif anterior - origem > DIA // 2:
        deslocamento = -DIA
    for evento in eventos:
        if evento.hora < anterior - DIA // 2:
            deslocamento += DIA
        offsets.append(evento.hora + deslocamento - origem)
        anterior = evento.hora
    indices = [round(t / EPOCA) for t in offsets]
    if abs(offsets[0]) > 30:
        erros.add("borda_inicial")
    fim = offsets[-1] + eventos[-1].duracao
    if abs(fim - cab.duracao) > 30:
        erros.add("borda_final")
    if abs(fim - offsets[0] - cab.duracao) > 30:
        erros.add("extensao")
    if any(abs(t - i * EPOCA) > 1 for t, i in zip(offsets, indices)):
        erros.add("grade")
    if any(b <= a for a, b in zip(indices, indices[1:])):
        erros.add("duplicata_ou_inversao")
    if any(e.duracao != EPOCA for e in eventos):
        erros.add("duracao_da_epoca")
    if any(not 0 <= i < cab.duracao // EPOCA for i in indices):
        erros.add("epoca_fora_do_edf")
    return erros, (offsets[0], fim - cab.duracao, fim - offsets[0] - cab.duracao)


def avaliar_noite(noite):
    cab = ler_cabecalho(noite)
    if len(cab.torax) != 1:
        return None
    texto = solicitar(f"{ARQUIVOS}{noite}.txt").decode("cp1252")
    eventos, metadados = ler_relatorio(texto)
    erros, desvios = alinhar(cab, eventos, metadados)
    if len(cab.abdomen) > 1:
        erros.add("abdomen_ambiguo")
    com_rem = None if erros else sum(estagio(e.rotulo) == (2, 3) for e in eventos)
    return {
        "taxa": str(cab.torax[0]), "par": bool(cab.abdomen),
        "controle": bool(re.fullmatch(r"n\d+", noite)),
        "campos_relatorio": sorted(metadados),
        "erros": sorted(erros),
        "desvios": None if desvios is None else [float(x) for x in desvios],
        "rem": com_rem,
    }


def executar():
    html = solicitar(CATALOGO).decode()
    edfs = set(re.findall(r'<td><a href="([a-z]+\d+)\.edf">', html))
    textos = set(re.findall(r'<td><a href="([a-z]+\d+)\.txt">', html))
    if len(edfs) != 108 or not edfs <= textos:
        raise ValueError("O catálogo diverge dos 108 pares pré-registrados")
    with ThreadPoolExecutor(max_workers=8) as pool:
        candidatos = [r for r in pool.map(avaliar_noite, sorted(edfs)) if r is not None]
    alinhados = [r for r in candidatos if not r["erros"]]
    elegiveis = [r for r in alinhados if r["rem"] >= 20]
    desconformes = [e for r in candidatos for e in r["erros"]]
    return {
        "catalogados": len(edfs), "sem_canal_inequivoco": len(edfs) - len(candidatos),
        "candidatos": len(candidatos), "pares": sum(r["par"] for r in candidatos),
        "alinhados": len(alinhados), "alinhamento_inconclusivo": len(candidatos) - len(alinhados),
        "motivos_sobrepostos": dict(Counter(desconformes)),
        "rem_abaixo_de_20": len(alinhados) - len(elegiveis),
        "campos_relatorio": dict(Counter(c for r in candidatos for c in r["campos_relatorio"])),
        "passaram_relogio_e_rem": len(elegiveis),
        "pares_entre_confirmados": sum(r["par"] for r in elegiveis),
        "controles_entre_confirmados": sum(r["controle"] for r in elegiveis),
        "maiores_desvios_absolutos_segundos": [
            max((abs(r["desvios"][i]) for r in candidatos if r["desvios"] is not None),
                default=None) for i in range(3)
        ],
        "por_taxa": {
            taxa: {
                "candidatos": sum(r["taxa"] == taxa for r in candidatos),
                "alinhados": sum(r["taxa"] == taxa for r in alinhados),
                "passaram_relogio_e_rem": sum(r["taxa"] == taxa for r in elegiveis),
            }
            for taxa in sorted({r["taxa"] for r in candidatos}, key=Decimal)
        },
        "parou_relogio": bool(desconformes),
        "atingiu_piso_confirmado": len(elegiveis) >= 20,
    }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("saida", type=Path, help="Destino do JSON com contagens agregadas")
    args = parser.parse_args()
    resultado = json.dumps(executar(), ensure_ascii=False, indent=2)
    args.saida.write_text(resultado + "\n", encoding="utf-8")
    print(resultado)
