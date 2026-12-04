"""Reproduz a pontuação arquivada do EXP-04 e exporta as figuras do EXP-06."""

import argparse
import csv
from dataclasses import dataclass
from fractions import Fraction
from io import StringIO
import json
from pathlib import Path

import numpy as np


CLASSES = {
    3: ("Vigília", "NREM", "REM"),
    4: ("Vigília", "Leve", "Profundo", "REM"),
}
MAPA_4 = {"Wake": 0, "NonREM1": 1, "NonREM2": 1, "NonREM3": 2, "REM": 3}
ENTRADAS = ("soma", "torax")
QUANTIS = (0, 25, 50, 75, 100)
PUBLICADO = {3: ("0.5863", "0.5318"), 4: ("0.4719", "0.4121")}
COMERCIAIS = (
    ("SleepRoutine", 0.5565, 67), ("Amazon Halo Rise", 0.4807, 28),
    ("Fitbit Sense 2", 0.4185, 26), ("Galaxy Watch 5", 0.4177, 22),
    ("Google Pixel Watch", 0.4044, 30), ("Oura Ring 3", 0.3492, 53),
    ("Apple Watch 8", 0.2976, 26), ("Withings Sleep Tracking Mat", 0.2455, 75),
    ("SleepScore", 0.2065, 38), ("Pillow", 0.0741, 74), ("Google Nest Hub 2", 0.0644, 33),
)
INK = "#16283a"
MUTED = "#486174"
BLUE = "#0072b2"
ORANGE = "#c45100"
GRAY = "#c6cdd4"
GRID = "#e4edf3"
PALETA = {
    3: ("#e69f00", "#0072b2", "#cc79a7"),
    4: ("#e69f00", "#56b4e9", "#0072b2", "#cc79a7"),
}
TITULO = "ResSleepNet congelado com cintas respiratórias"
BOAS = "BOAS v1.1.3 (base pública) · PSG pontuada por consenso de especialistas"
FORMATOS = {"slide": (13.3333, 7.5), "a4": (11.6929, 8.2677)}


@dataclass
class Noite:
    identificador: int
    epocas: int
    indices: np.ndarray
    referencia: dict
    previsao: dict
    matrizes: dict


def ler_json(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))


def matriz(y, pred, n):
    return np.bincount(n * y + pred, minlength=n * n).reshape(n, n)


def kappa(m):
    total = int(m.sum())
    esperado = int(m.sum(axis=0) @ m.sum(axis=1))
    return Fraction(total * int(m.trace()) - esperado, total**2 - esperado)


def quantil(ordenados, percentil):
    pos = Fraction((len(ordenados) - 1) * percentil, 100)
    i = int(pos)
    resto = pos - i
    return ordenados[i] if resto == 0 else ordenados[i] + resto * (ordenados[i + 1] - ordenados[i])


def selecionar(pontuacoes):
    ordenados = sorted(pontuacoes.values())
    return {
        nome: min(pontuacoes, key=lambda i: (abs(pontuacoes[i] - quantil(ordenados, p)), i))
        for nome, p in (("P25", 25), ("Mediana", 50), ("P75", 75))
    }


def ler_noite(caminho, pasta):
    auditoria = ler_json(caminho.with_suffix(".json"))
    epocas = auditoria["epocas_stage_hum"]
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        registros = list(csv.DictReader(arquivo))
    segundos = np.array([int(r["segundos"]) for r in registros])
    if (not 1 <= epocas <= 1200 or len(segundos) == 0 or segundos[0] < 0
            or segundos[-1] >= 30 * epocas or (np.diff(segundos) <= 0).any()
            or (segundos % 30).any() or auditoria["onset_primeira_epoca_s"] != 0
            or auditoria["primeira_amostra_bids"] != 1 or epocas != auditoria["epocas_completas_edf"]
            or epocas - len(registros) != auditoria["epocas_sem_estagio"]):
        raise ValueError(f"Grade incompatível com o EXP-04: {caminho.stem}")
    y4 = np.array([MAPA_4[r["estagio"]] for r in registros])
    y = {3: np.array([0, 1, 1, 2])[y4], 4: y4}
    previsao, matrizes = {}, {}
    with np.load(pasta / (caminho.stem + ".npz"), allow_pickle=False) as cache:
        for nome in ENTRADAS:
            p = cache[nome]
            if (p.shape != (len(y4), 4) or not np.isfinite(p).all() or (p < 0).any()
                    or not np.allclose(p.sum(axis=1), 1, atol=1e-5)):
                raise ValueError(f"Probabilidades incompatíveis com o EXP-04: {caminho.stem}")
            previsao[nome] = {
                3: np.column_stack((p[:, 0], p[:, 1] + p[:, 2], p[:, 3])).argmax(axis=1),
                4: p.argmax(axis=1),
            }
            matrizes[nome] = {n: matriz(y[n], previsao[nome][n], n) for n in CLASSES}
    return Noite(int(caminho.stem[4:]), epocas, segundos // 30, y, previsao["soma"], matrizes)


def verificar(noites, fase1):
    pessoas, epocas = len(noites), sum(len(noite.indices) for noite in noites)
    if (pessoas, epocas, sum(noite.epocas for noite in noites) - epocas) != (39, 36541, 64):
        raise ValueError("Coorte ou quantidade de épocas diverge do EXP-04")
    if (fase1["pessoas"], fase1["epocas"]) != (pessoas, epocas):
        raise ValueError("Agregado arquivado incompatível com a coorte")
    for n, publicados in PUBLICADO.items():
        for entrada, publicado in zip(ENTRADAS, publicados):
            matrices = [noite.matrizes[entrada][n] for noite in noites]
            total = np.sum(matrices, axis=0)
            individuais = sorted(kappa(m) for m in matrices)
            original = fase1[str(n)][entrada]
            if (f"{float(kappa(total)):.4f}" != publicado
                    or not np.array_equal(total, original["matriz"])
                    or not np.isclose(float(kappa(total)), original["kappa"], rtol=0, atol=1e-12)
                    or not np.allclose([float(quantil(individuais, q)) for q in QUANTIS],
                                       original["kappa_por_pessoa_quantis"], rtol=0, atol=1e-12)
                    or not np.allclose(total.diagonal() / total.sum(axis=1),
                                       original["sensibilidade"], rtol=0, atol=1e-12)):
                raise ValueError(f"Reprodução do EXP-04 divergente em {n} classes, {entrada}")
    original = fase1["3"]
    soma = kappa(np.asarray(original["soma"]["matriz"]))
    r_mais = kappa(np.asarray(original["R+"]["matriz"]))
    delta = float(soma - r_mais)
    if (f"{delta:.4f}" != "0.3342" or f"{original['R+']['kappa']:.4f}" != "0.2521"
            or not np.isclose(delta, original["soma"]["delta"], rtol=0, atol=1e-12)
            or tuple(f"{v:.4f}" for v in original["soma"]["delta_ic95"]) != ("0.2734", "0.3931")):
        raise ValueError("Comparação pareada arquivada diverge do EXP-04")


def reconstruir(boas, ressleepnet):
    arquivos = sorted((boas / "epocas").glob("sub-*.csv"))
    pasta = ressleepnet / "previsoes"
    if {a.stem for a in arquivos} != {a.stem for a in pasta.glob("*.npz")}:
        raise ValueError("Conjuntos de gravações das previsões e da PSG divergem")
    noites = [ler_noite(a, pasta) for a in arquivos]
    fase1 = ler_json(ressleepnet / "resultado-agregado.json")
    verificar(noites, fase1)
    return noites, fase1


def decimal(valor, casas=4):
    return f"{float(valor):.{casas}f}".replace(".", ",")


def eixo_kappa(ax):
    from matplotlib.ticker import FuncFormatter

    ax.xaxis.set_major_formatter(FuncFormatter(lambda valor, _: decimal(valor, 1)))


def grade(noite, valores):
    serie = np.full(noite.epocas, -1, dtype=int)
    serie[noite.indices] = valores
    return serie


def criar(plt, tamanho, titulo, subtitulo):
    fig = plt.figure(figsize=tamanho, facecolor="white")
    fig.text(.065, .945, titulo, fontsize=19, weight="bold", color=INK, va="top")
    fig.text(.065, .884, subtitulo, fontsize=10.5, color=MUTED, va="top")
    return fig


def rodape(fig, texto, y=.045):
    fig.text(.065, y, texto, fontsize=9, color=MUTED, va="bottom", linespacing=1.4)


def exportar(plt, fig, pasta, nome, formato):
    caminho = pasta / f"{nome}-{formato}"
    fig.savefig(caminho.with_suffix(".png"), dpi=300, metadata={"Software": "Matplotlib"})
    svg = StringIO()
    fig.savefig(svg, format="svg", metadata={"Date": None})
    texto = "\n".join(linha.rstrip() for linha in svg.getvalue().splitlines())
    caminho.with_suffix(".svg").write_text(texto + "\n", encoding="utf-8")
    plt.close(fig)


def hipnograma(plt, noite, n, nome, tamanho):
    from matplotlib.collections import LineCollection

    k = decimal(kappa(noite.matrizes["soma"][n]))
    fig = criar(plt, tamanho, TITULO, f"{BOAS}  |  {nome} · {n} classes")
    fig.text(.935, .884, f"κ da noite  {k}", ha="right", va="top",
             fontsize=11, color=BLUE, weight="bold")
    eixos = fig.subplots(2, 1, sharex=True)
    fig.subplots_adjust(left=.135, right=.945, top=.79, bottom=.17, hspace=.5)
    horas = np.arange(noite.epocas + 1) / 120
    for ax, valores, titulo in zip(eixos, (noite.referencia[n], noite.previsao[n]),
                                  ("PSG · stage_hum", "ResSleepNet · soma torácica e abdominal")):
        serie = grade(noite, valores)
        visivel = serie >= 0
        linhas = [[(horas[i], serie[i]), (horas[i + 1], serie[i])]
                  for i in np.flatnonzero(visivel)]
        ax.add_collection(LineCollection(linhas, colors=[PALETA[n][i] for i in serie[visivel]],
                                         linewidths=2.4, zorder=3))
        ax.stairs(np.where(visivel, serie, np.nan), horas, baseline=None,
                  color=MUTED, linewidth=.7, zorder=2)
        for i in np.flatnonzero(~visivel):
            ax.axvspan(horas[i], horas[i + 1], color=GRAY, linewidth=0, zorder=1)
        ax.set(yticks=range(n), yticklabels=CLASSES[n], ylim=(n - .53, -.47),
               xlim=(0, horas[-1]), title=titulo)
        ax.title.set_ha("left")
        ax.title.set_x(0)
        ax.grid(axis="y", color=GRID)
    eixos[-1].set_xlabel("Horas desde o início do registro")
    rodape(fig, "Cinza · época sem estágio humano, excluída da pontuação em ambos os painéis.")
    return fig


def prancha(plt, noites, pagina, tamanho, formato):
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    if formato == "a4":
        tamanho = tamanho[::-1]
    fig = criar(plt, tamanho, "PSG e ResSleepNet nas 39 noites",
                f"Soma das cintas · três classes · ordem crescente de κ  |  {pagina} de 3")
    eixos = fig.subplots(13, 1, sharex=True)
    fig.subplots_adjust(left=.14, right=.84, top=.83, bottom=.14, hspace=.22)
    cores = (GRAY,) + PALETA[3]
    for ax, noite in zip(eixos, noites):
        dados = np.vstack((grade(noite, noite.referencia[3]), grade(noite, noite.previsao[3])))
        ax.imshow(dados, extent=(0, noite.epocas / 120, 0, 2), aspect="auto",
                  interpolation="nearest", vmin=-1.5, vmax=2.5, cmap=ListedColormap(cores))
        ax.axhline(1, color="white", linewidth=.8)
        ax.set(xlim=(0, 10), xticks=np.arange(0, 11, 2), yticks=(1.5, .5))
        ax.set_yticklabels(("PSG", "Modelo"), fontsize=6)
        ax.tick_params(axis="both", length=0)
        ax.text(1.018, .5, f"κ {decimal(kappa(noite.matrizes['soma'][3]))}", transform=ax.transAxes,
                fontsize=8.5, va="center", color=INK)
        ax.spines["bottom"].set_visible(False)
    eixos[-1].set_xlabel("Horas desde o início do registro", labelpad=3)
    fig.legend([Patch(color=c) for c in cores], ("Sem estágio", *CLASSES[3]),
               loc="lower center", bbox_to_anchor=(.5, .038), frameon=False, ncol=4)
    return fig


def confusao(plt, fase1, tamanho):
    fig = criar(plt, tamanho, "Onde a classificação acerta e erra",
                f"{BOAS}  |  Soma das cintas · 39 pessoas · 36.541 épocas")
    gs = fig.add_gridspec(1, 3, left=.115, right=.94, bottom=.22, top=.765,
                          width_ratios=(1, 1, .043), wspace=.59)
    for coluna, n in enumerate(CLASSES):
        ax = fig.add_subplot(gs[coluna])
        r = fase1[str(n)]["soma"]
        m = np.array(r["matriz"])
        proporcao = m / m.sum(axis=1, keepdims=True)
        im = ax.imshow(proporcao, cmap="Blues", vmin=0, vmax=1)
        ax.set(xticks=range(n), yticks=range(n), xticklabels=CLASSES[n], yticklabels=CLASSES[n],
               xlabel="ResSleepNet", ylabel="PSG humana" if coluna == 0 else "")
        ax.tick_params(axis="both", labelsize=8, length=0, pad=4)
        ax.set_title(f"{n} classes · κ {decimal(r['kappa'])}", loc="left", pad=11, weight="bold")
        for i, j in np.ndindex(m.shape):
            cor = "white" if proporcao[i, j] >= .62 else INK
            ax.text(j, i, f"{decimal(100 * proporcao[i, j], 1)}%", ha="center",
                    va="center", fontsize=10, color=cor, weight="bold" if i == j else "normal")
    escala = fig.colorbar(im, cax=fig.add_subplot(gs[2]), ticks=[0, .25, .5, .75, 1])
    escala.ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    rodape(fig, "Cada linha é normalizada pela classe da PSG. Em três classes, 54,4% do REM foi"
                " reconhecido e 40,3% foi chamado de NREM.")
    return fig


def distribuicao(plt, pontuacoes, tamanho):
    fig = criar(plt, tamanho, "Concordância por pessoa na BOAS",
                "Três classes · ResSleepNet congelado · soma das cintas · 39 pessoas")
    ax = fig.add_axes((.085, .25, .84, .50))
    ks = sorted(pontuacoes.values())
    mediana = float(quantil(ks, 50))
    ys = np.resize([0, .10, -.10, .20, -.20], len(ks))
    ax.scatter(list(map(float, ks)), ys, color=BLUE, edgecolor="white", linewidth=.7, s=66, zorder=3)
    ax.axvline(.40, color=MUTED, linestyle="--", linewidth=1.5)
    ax.axvline(mediana, color=ORANGE, linewidth=1.8)
    ax.annotate("Critério do κ agregado: 0,40", (.40, .29), xytext=(-7, 0),
                textcoords="offset points", ha="right", va="bottom", color=MUTED)
    ax.annotate(f"Mediana: {decimal(mediana)}", (mediana, .29), xytext=(7, 0),
                textcoords="offset points", ha="left", va="bottom", color=ORANGE)
    ax.set(xlim=(0, 1), ylim=(-.32, .42), yticks=[], xlabel="κ de Cohen contra PSG humana")
    eixo_kappa(ax)
    ax.grid(axis="x", color=GRID)
    rodape(fig, "Cada ponto representa uma pessoa. O deslocamento vertical serve à leitura.\n"
                "O critério de 0,40 vale para o κ agregado da coorte. A fase 1 exigia também sensibilidade REM ≥ 50%.")
    return fig


def comparacao(plt, fase1, tamanho):
    r = fase1["3"]
    fig = criar(plt, tamanho, "Ganho sobre a referência R+",
                f"{BOAS}  |  Três classes · mesmas 36.541 épocas")
    ax = fig.add_axes((.335, .50, .55, .245))
    nomes = ("R+ do EXP-03", "ResSleepNet · só tórax", "ResSleepNet · soma")
    valores = [r[nome]["kappa"] for nome in ("R+", "torax", "soma")]
    ax.barh(nomes, valores, color=(MUTED, "#56b4e9", BLUE), height=.58)
    for i, valor in enumerate(valores):
        ax.text(valor + .019, i, decimal(valor), va="center", color=INK, weight="bold")
    ax.set(xlim=(0, .77), xlabel="κ agregado contra PSG")
    eixo_kappa(ax)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    efeito = fig.add_axes((.335, .225, .55, .10))
    lo, hi = r["soma"]["delta_ic95"]
    delta = r["soma"]["delta"]
    efeito.axvline(0, color=MUTED, linewidth=1)
    efeito.errorbar(delta, 0, xerr=[[delta - lo], [hi - delta]], fmt="o",
                    color=ORANGE, capsize=5, linewidth=2.2)
    efeito.set(xlim=(-.025, .47), yticks=[], xlabel="Δκ · soma das cintas comparada a R+")
    eixo_kappa(efeito)
    efeito.text(delta, .95, f"+{decimal(delta)} · IC95% {decimal(lo)} a {decimal(hi)}",
                transform=efeito.get_xaxis_transform(), ha="center", va="bottom", color=ORANGE)
    rodape(fig, "IC95% da fase 1 do EXP-04, com bootstrap pareado por pessoa.")
    return fig


def comercial(plt, fase1, tamanho):
    fig = criar(plt, tamanho, "Contexto comercial em quatro classes",
                "Lee et al. (2023), aparelhos comerciais contra PSG. Em laranja, o ResSleepNet na BOAS (EXP-04).")
    ax = fig.add_axes((.29, .245, .63, .56))
    nomes = (*COMERCIAIS, ("ResSleepNet · cintas / BOAS", fase1["4"]["soma"]["kappa"], 39))
    y = list(range(len(nomes)))
    ax.barh(y, [v for _, v, _ in nomes], color=[MUTED] * len(COMERCIAIS) + [ORANGE], height=.68)
    ax.set(yticks=y, yticklabels=[nome for nome, _, _ in nomes], ylim=(11.7, -.65),
           xlim=(0, .74), xlabel="κ em quatro classes")
    eixo_kappa(ax)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for i, (_, v, n) in enumerate(nomes):
        ax.text(v + .012, i, f"{decimal(v)}  ·  n={n}", va="center", color=INK, fontsize=9)
    rodape(fig, "outras pessoas, outros sinais e outro protocolo; comparação de contexto, não de desempenho\n"
                "Lee et al. (2023), Tabela 2, doi:10.2196/50983 · BOAS: EXP-04.\n"
                "Conflito declarado: coautores com ações ou opções da Asleep, fabricante do SleepRoutine.")
    return fig


def gerar(noites, fase1, pontuacoes, escolhidas, locais, agregados):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none",
        "svg.hashsalt": "exp06-boas", "text.color": INK, "axes.labelcolor": INK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.edgecolor": GRAY, "xtick.color": MUTED, "ytick.color": MUTED,
    })
    if locais:
        locais.mkdir(parents=True, exist_ok=True)
        ordenadas = sorted(noites, key=lambda a: (pontuacoes[a.identificador], a.identificador))
        por_id = {a.identificador: a for a in noites}
        for formato, tamanho in FORMATOS.items():
            for nome, i in escolhidas.items():
                for n in CLASSES:
                    fig = hipnograma(plt, por_id[i], n, nome, tamanho)
                    exportar(plt, fig, locais, f"a-{nome.lower()}-{n}classes", formato)
            for pagina in range(3):
                fig = prancha(plt, ordenadas[pagina * 13:(pagina + 1) * 13], pagina + 1, tamanho, formato)
                exportar(plt, fig, locais, f"a2-prancha-{pagina + 1}", formato)
    if agregados:
        agregados.mkdir(parents=True, exist_ok=True)
        for formato, tamanho in FORMATOS.items():
            for nome, figura, dados in (
                ("b1-matrizes", confusao, fase1),
                ("b2-distribuicao", distribuicao, pontuacoes),
                ("b3-ganho-rmais", comparacao, fase1),
                ("c-contexto-comercial", comercial, fase1),
            ):
                exportar(plt, figura(plt, dados, tamanho), agregados, nome, formato)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boas", type=Path)
    parser.add_argument("ressleepnet", type=Path)
    parser.add_argument("--figuras-locais", type=Path)
    parser.add_argument("--agregados", type=Path)
    args = parser.parse_args()
    if args.figuras_locais:
        locais = args.figuras_locais.resolve()
        base = Path(__file__).resolve().parents[1]
        if locais == base or base in locais.parents:
            parser.error("Hipnogramas exigem um destino fora do repositório")
        if args.agregados:
            agregados = args.agregados.resolve()
            if agregados == locais or agregados in locais.parents or locais in agregados.parents:
                parser.error("Use destinos independentes para hipnogramas e agregados")
    noites, fase1 = reconstruir(args.boas, args.ressleepnet)
    pontuacoes = {a.identificador: kappa(a.matrizes["soma"][3]) for a in noites}
    escolhidas = selecionar(pontuacoes)
    print("EXP-04 reproduzido: 39 pessoas, 36.541 épocas, 64 sem rótulo.")
    for n in CLASSES:
        r = fase1[str(n)]
        print(f"{n} classes: soma kappa {decimal(r['soma']['kappa'])}, tórax kappa {decimal(r['torax']['kappa'])}")
    for nome, i in escolhidas.items():
        print(f"{nome}: sub-{i}, kappa {decimal(pontuacoes[i])}")
    if args.figuras_locais or args.agregados:
        gerar(noites, fase1, pontuacoes, escolhidas, args.figuras_locais, args.agregados)


if __name__ == "__main__":
    main()
