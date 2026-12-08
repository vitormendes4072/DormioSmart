"""Volumes finitos para o CALC-05. Unidades SI, temperaturas em °C."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, replace
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.interpolate import RegularGridInterpolator
from scipy.sparse.linalg import cg, factorized
from scipy.special import erfc


@dataclass(frozen=True)
class Material:
    k: float | tuple[float, float, float]
    rho: float
    cp: float


@dataclass(frozen=True)
class Caixa:
    inicio: tuple[float, float, float]
    tamanho: tuple[float, float, float]

    @property
    def fim(self):
        return tuple(a + b for a, b in zip(self.inicio, self.tamanho))


@dataclass(frozen=True)
class Pulso:
    watts: float
    segundos: int

    @property
    def media(self):
        return self.watts * self.segundos / 600


REFERENCIA = Pulso(0.33, 2)
PIOR = Pulso(0.79, 8)


class Malha:
    def __init__(self, faces):
        self.faces = tuple(np.asarray(eixo) for eixo in faces)
        self.largura = tuple(np.diff(eixo) for eixo in self.faces)
        self.centros = tuple((eixo[:-1] + eixo[1:]) / 2 for eixo in self.faces)
        self.forma = tuple(map(len, self.centros))
        self.coords = np.meshgrid(*self.centros, indexing="ij", sparse=True)
        self.volume = np.prod(np.meshgrid(*self.largura, indexing="ij"), axis=0)
        self.indices = np.arange(self.volume.size).reshape(self.forma)

    def caixa(self, caixa):
        mascara = np.ones(self.forma, dtype=bool)
        for eixo, minimo, maximo in zip(self.coords, caixa.inicio, caixa.fim):
            mascara &= (eixo >= minimo) & (eixo < maximo)
        return mascara

    def fonte(self, mascara):
        pesos = (self.volume * mascara).ravel()
        if pesos.sum() <= 0:
            raise ValueError("Fonte sem volume na malha")
        return pesos / pesos.sum()


class Modelo:
    """C dT/dt + K T = Q + B, com fluxos simétricos e conservativos."""

    def __init__(self, malha, materiais, rotulos, resistencia, contornos):
        self.malha = malha
        self.rotulos = rotulos
        self.k = np.stack([np.broadcast_to(m.k, (3,)) for m in materiais])[rotulos]
        rho_cp = np.array([m.rho * m.cp for m in materiais])[rotulos]
        self.capacidade = (rho_cp * malha.volume).ravel()
        self.perda = np.zeros(malha.volume.size)
        self.contorno = np.zeros_like(self.perda)
        self.faces = {}
        linhas, colunas, valores = [], [], []
        for eixo in range(3):
            anterior = [slice(None)] * 3
            seguinte = anterior.copy()
            anterior[eixo], seguinte[eixo] = slice(None, -1), slice(1, None)
            a, b = tuple(anterior), tuple(seguinte)
            le = malha.largura[eixo].reshape(tuple(-1 if n == eixo else 1 for n in range(3)))
            meia = le / (2 * self.k[..., eixo])
            area = malha.volume / le
            g = area[a] / (meia[a] + meia[b] + resistencia[rotulos[a], rotulos[b]])
            i, j = malha.indices[a].ravel(), malha.indices[b].ravel()
            linhas.extend([i, j, i, j])
            colunas.extend([i, j, j, i])
            valores.extend([g.ravel(), g.ravel(), -g.ravel(), -g.ravel()])
            for lado in (0, -1):
                face = [slice(None)] * 3
                face[eixo] = lado
                f = tuple(face)
                r, temperatura = contornos[eixo, lado]
                g = area[f] / (meia[f] + r)
                ids = malha.indices[f].ravel()
                self.perda[ids] += g.ravel()
                self.contorno[ids] += np.broadcast_to(g * temperatura, g.shape).ravel()
                self.faces[eixo, lado] = (f, meia[f], r, temperatura)
        ordem = self.perda.size
        self.kmat = sparse.coo_matrix(
            (np.concatenate(valores), (np.concatenate(linhas), np.concatenate(colunas))),
            shape=(ordem, ordem),
        ).tocsr() + sparse.diags(self.perda, format="csr")
        self._passos = {}

    def _resolver(self, matriz, rhs, inicial=None, precond=None):
        diagonal = matriz.diagonal() if precond is None else precond
        operador = sparse.linalg.LinearOperator(matriz.shape, matvec=lambda x: x / diagonal)
        solucao, erro = cg(matriz, rhs, x0=inicial, M=operador, rtol=2e-8)
        if erro:
            raise RuntimeError(f"CG não convergiu (status {erro})")
        return solucao

    def regime(self, rhs):
        return self._resolver(self.kmat, rhs)

    def passo(self, antigo, dt, rhs):
        if dt not in self._passos:
            massa = self.capacidade / dt
            matriz = self.kmat + sparse.diags(massa, format="csr")
            solve = factorized(matriz.tocsc()) if matriz.shape[0] <= 22000 else None
            self._passos[dt] = massa, matriz, matriz.diagonal(), solve
        massa, matriz, diagonal, solve = self._passos[dt]
        carga = massa * antigo + rhs
        return solve(carga) if solve is not None else self._resolver(matriz, carga, antigo, diagonal)

    def superficie(self, estado):
        f, meia, r, _ = self.faces[2, -1]
        celula = estado.reshape(self.malha.forma)[f]
        return celula * r / (r + meia)


def contornos_uniformes(resistencia, temperatura=0):
    return {(eixo, lado): (resistencia, temperatura) for eixo, lado in product(range(3), (0, -1))}


def eixo_refinado(limite, caixas, eixo, passo):
    """Alinha planos das caixas e resolve as vizinhanças com células menores."""
    pontos = {0.0, round(limite, 9)}
    for caixa in caixas:
        inicio, fim = caixa.inicio[eixo], caixa.fim[eixo]
        pontos.update(round(x, 9) for x in (inicio - 0.015, inicio, fim, fim + 0.015)
                      if 0 < x < limite)
    faces = []
    ordenados = sorted(pontos)
    for a, b in zip(ordenados, ordenados[1:]):
        fino = any(c.inicio[eixo] - 0.015 < (a + b) / 2 < c.fim[eixo] + 0.015 for c in caixas)
        n = int(np.ceil((b - a) / (passo if fino else 5 * passo) - 1e-9))
        faces.extend(np.linspace(a, b, n + 1)[:-1])
    return np.array([*faces, limite])


@dataclass(frozen=True)
class Cenario:
    comprimento: float = 0.70
    largura: float = 0.50
    altura: float = 0.10
    temperatura: float = 25
    profundidade: float = 0.012
    separacao: float = 0.035
    borda: bool = False
    coberto: bool = False
    enchimento: Material = Material(0.040, 45, 1400)
    plastico: Material = Material(0.11, 1240, 1590)
    diametro_contato: tuple[float, float] = (0.19, 0.16)
    caixa_bateria: tuple[float, float, float] = (0.083, 0.026, 0.024)
    parede: float = 0.0016
    r_cabelo: float = 0.030
    r_interface: float = 0.020
    r_tecido: float = 0.020
    r_apoio: float = 0.30
    r_edredom: float = 0.45
    h_lateral: float = 2.6
    h_superior: float = 3.5
    massa_celula: float = 0.040
    k_celula: tuple[float, float, float] = (30.4, 0.20, 0.20)
    cp_celula: float = 1720
    controle_fixo: bool = False


def construir(cenario, passo, passo_contato=None):
    c = cenario
    lx, ly, lz = c.comprimento, c.largura, c.altura
    ax, ay = lx / 2 - 0.065, 0.012 if c.borda else ly / 2 - 0.016
    topo = lz - c.profundidade
    placa = Caixa((ax, ay, topo - 0.033), (0.0575, 0.0303, 0.0175))
    sensor = Caixa((ax + 0.0145, ay + 0.003, topo - 0.0155), (0.0285, 0.024, 0.0155))
    bateria = Caixa((placa.fim[0] + c.separacao, ay, topo - c.caixa_bateria[2]), c.caixa_bateria)
    caixas = placa, sensor, bateria
    if any(min(caixa.inicio) < 0 or np.any(np.array(caixa.fim) > (lx, ly, lz))
           for caixa in caixas):
        raise ValueError("Montagem fora do travesseiro")
    eixos = []
    for eixo, limite in enumerate((lx, ly, lz)):
        faces = eixo_refinado(limite, caixas, eixo, passo)
        if eixo < 2 and passo_contato is not None:
            centro = limite / 2
            raio = c.diametro_contato[eixo] / 2 + 0.015
            faixa = np.linspace(max(0, centro - raio), min(limite, centro + raio),
                               int(np.ceil(2 * raio / passo_contato)) + 1)
            novas = [v for v in faixa if np.min(abs(faces - v)) > passo_contato * 0.2]
            faces = np.sort(np.r_[faces, novas])
        eixos.append(faces)
    malha = Malha(eixos)
    rotulos = np.zeros(malha.forma, dtype=np.uint8)
    for indice, caixa in enumerate(caixas, start=1):
        rotulos[malha.caixa(caixa)] = indice
    x, y, z = malha.coords
    centro = tuple((a + b) / 2 for a, b in zip(bateria.inicio, bateria.fim))
    cilindro = ((abs(x - centro[0]) <= 0.0325)
                & (np.hypot(y - centro[1], z - centro[2]) <= 0.009) & (rotulos == 3))
    rotulos[cilindro] = 4
    ar = Material(0.026, 1.18, 1006)
    volume_celula = malha.volume[cilindro].sum()
    if not volume_celula:
        raise ValueError("Célula não resolvida")
    materiais = [c.enchimento]
    for caixa, espessura_pcb in zip(caixas[:2], (0.0016, 0.0016)):
        a, b, h = caixa.tamanho
        parede_fracao = 1 - np.prod(1 - 2 * c.parede / np.array(caixa.tamanho))
        pcb_fracao = espessura_pcb / h
        capacidade = (1900 * 1369 * pcb_fracao + c.plastico.rho * c.plastico.cp * parede_fracao
                      + ar.rho * ar.cp * (1 - pcb_fracao - parede_fracao))
        k_xy = ar.k + (4.5 - ar.k) * pcb_fracao
        # A queda externa inclui explicitamente parede e folga de ar.
        materiais.append(Material((k_xy, k_xy, 0.30), 1, capacidade))
    materiais.extend([ar, Material(c.k_celula, c.massa_celula / volume_celula, c.cp_celula)])
    resistencia = np.zeros((5, 5))
    parede = c.parede / c.plastico.k
    resistencia[0, 1:4] = [parede + 0.001 / ar.k, parede + 0.001 / ar.k, parede]
    resistencia[1, 2] = 2 * parede
    resistencia += resistencia.T
    x, y = np.meshgrid(*malha.centros[:2], indexing="ij")
    wx, wy = np.meshgrid(*malha.largura[:2], indexing="ij")
    fracao_cabeca = np.zeros_like(x)
    amostras = (np.arange(8) + 0.5) / 8 - 0.5
    for i, j in product(amostras, repeat=2):
        fracao_cabeca += elipse(c, x + i * wx, y + j * wy)
    fracao_cabeca /= 64
    conv = contornos_uniformes(1 / c.h_lateral, c.temperatura)
    conv[2, 0] = c.r_apoio, c.temperatura
    r_livre = 1 / c.h_superior + (c.r_edredom if c.coberto else 0)
    g_cabeca = fracao_cabeca / (c.r_tecido + c.r_cabelo + c.r_interface)
    g_livre = (1 - fracao_cabeca) / r_livre
    peso_cabeca = g_cabeca / (g_cabeca + g_livre)
    conv[2, -1] = (1 / (g_cabeca + g_livre), c.temperatura + (37 - c.temperatura) * peso_cabeca)
    modelo = Modelo(malha, materiais, rotulos, resistencia, conv)
    projecoes = []
    for caixa in caixas:
        dx = np.maximum(np.maximum(caixa.inicio[0] - x, x - caixa.fim[0]), 0)
        dy = np.maximum(np.maximum(caixa.inicio[1] - y, y - caixa.fim[1]), 0)
        projecoes.append((dx == 0) & (dy == 0))
    return modelo, peso_cabeca, np.logical_or.reduce(projecoes), caixas


def elipse(cenario, x, y):
    return (((x - cenario.comprimento / 2) / (cenario.diametro_contato[0] / 2)) ** 2
            + ((y - cenario.largura / 2) / (cenario.diametro_contato[1] / 2)) ** 2 <= 1)


def evoluir(modelo, potencia, pulso, segundos=28800, passo_reposo=148, passo_pulso=1):
    if pulso and pulso.media >= potencia:
        raise ValueError("O pulso não cabe na potência média")
    duracao = pulso.segundos if pulso else 0
    placa, sensor, celula = (modelo.malha.fonte(modelo.rotulos == i) for i in (1, 2, 4))
    pico_celula = 0.0045 if pulso == PIOR else (0.0045 * (0.33 / 0.79) ** 2 if pulso else 0)
    pico = (pulso.watts * placa + pico_celula * celula) if pulso else 0
    base = (potencia - (pulso.media if pulso else 0) - pico_celula * duracao / 600
            - 0.00165 - 0.000005) * placa + 0.00165 * sensor + 0.000005 * celula
    estado = np.zeros(placa.size)
    inicio_ciclo_final = estado
    max_face = np.full(modelo.malha.forma[:2], -np.inf)
    min_face = -max_face.copy()
    serie, placa_pico, placa_vale = [], -np.inf, np.inf
    saldo = 0.0
    for ciclo in range(segundos // 600):
        ultimo = ciclo == segundos // 600 - 1
        # O refinamento temporal resolve os seis ciclos finais no detalhe.
        # Durante o aquecimento inicial, usar passos maiores sem cruzar pulsos.
        fino = ciclo >= segundos // 600 - 6
        dt_radio = passo_pulso if fino else 4 * passo_pulso
        dt_reposo = passo_reposo if fino else 4 * passo_reposo
        if ultimo:
            inicio_ciclo_final = estado
            face = modelo.superficie(estado)
            max_face, min_face = face.copy(), face.copy()
            placa_pico = placa_vale = float(placa @ estado)
        for tamanho, limite, carga in ((duracao, dt_radio, base + pico),
                                       (600 - duracao, dt_reposo, base)):
            for passo in range(int(np.ceil(tamanho / limite))):
                dt = min(limite, tamanho - passo * limite)
                estado = modelo.passo(estado, dt, carga)
                if ultimo:
                    face = modelo.superficie(estado)
                    np.maximum(max_face, face, out=max_face)
                    np.minimum(min_face, face, out=min_face)
                    valor = float(placa @ estado)
                    placa_pico, placa_vale = max(placa_pico, valor), min(placa_vale, valor)
                    saldo += dt * (carga.sum() - modelo.perda @ estado)
        serie.append(modelo.superficie(estado).max())
    erro = abs(saldo - modelo.capacidade @ (estado - inicio_ciclo_final)) / (600 * potencia)
    return estado, max_face, min_face, placa_pico - placa_vale, np.array(serie), erro


def controle(cabeca, projecao, distancia, max_face):
    elegivel = cabeca & ~projecao
    seguro = elegivel & (max_face < 0.05)
    if not seguro.any():
        return None, None
    # Um ponto isolado frio não define uma regra geral de distância.
    interferente = elegivel & ~seguro
    limite = distancia[interferente].max() if interferente.any() else 0
    seguro &= distancia > limite
    if not seguro.any():
        return None, None
    indice = np.unravel_index(np.where(seguro, distancia, np.inf).argmin(), seguro.shape)
    return indice, float(distancia[indice])


def constante(modelo, fonte, dt, segundos=28800):
    estado = np.zeros_like(fonte)
    for inicio in range(0, segundos, dt):
        estado = modelo.passo(estado, min(dt, segundos - inicio), fonte)
    return estado


def regime_cabeca(modelo, peso_cabeca):
    """Resposta ao reservatório unitário para reutilizar com qualquer quarto."""
    malha = modelo.malha
    rhs = np.zeros(malha.forma)
    f, meia, resistencia, _ = modelo.faces[2, -1]
    rhs[f] = (malha.volume[f] / malha.largura[2][-1]) * peso_cabeca / (meia + resistencia)
    campo = modelo.regime(rhs.ravel())
    interno = campo.reshape(malha.forma)[f]
    face = interno - (interno - peso_cabeca) * meia / (meia + resistencia)
    return campo, face


def avaliar(cenario, passo, cargas, passo_reposo, passo_pulso):
    modelo, peso_cabeca, projecao, caixas = construir(cenario, passo)
    malha = modelo.malha
    cx, cy = cenario.comprimento / 2, cenario.largura / 2
    rx, ry = np.array(cenario.diametro_contato) / 2 - 0.005
    xs, ys = (np.arange(centro - raio, centro + raio, 0.001)
              for centro, raio in ((cx, rx), (cy, ry)))
    x, y = np.meshgrid(xs, ys, indexing="ij")
    dentro = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1
    distancias = []
    for caixa in caixas:
        dx = np.maximum(np.maximum(caixa.inicio[0] - x, x - caixa.fim[0]), 0)
        dy = np.maximum(np.maximum(caixa.inicio[1] - y, y - caixa.fim[1]), 0)
        distancias.append(np.hypot(dx, dy))
    distancia = np.minimum.reduce(distancias)

    def amostrar(face):
        return RegularGridInterpolator(malha.centros[:2], face)((x, y))

    # Campo de referência já estabilizado com a cabeça. Usar uma referência
    # centrada no ambiente evita perda de precisão na solução linear.
    campo, face_cabeca = regime_cabeca(modelo, peso_cabeca)
    placa = malha.fonte(modelo.rotulos == 1)
    celula = malha.fonte(modelo.rotulos == 4)
    ganho = {
        nome: modelo.superficie(constante(modelo, fonte, 300))
        for nome, fonte in (("placa", placa), ("celula", celula))
    }
    resultados, cortes = [], []
    for potencia, pulso in cargas:
        estado, maximo, minimo, onda, serie, erro = evoluir(
            modelo, potencia, pulso, passo_reposo=passo_reposo, passo_pulso=passo_pulso
        )
        final = modelo.superficie(estado)
        maximo_amostrado = amostrar(maximo)
        controle_id, afastamento = controle(dentro, distancia == 0, distancia, maximo_amostrado)
        if controle_id is not None and cenario.controle_fixo:
            # Usar o mesmo ponto físico nos refinamentos e nos perfis sempre que
            # a separação calculada couber. Evita comparar pontos do fundo distintos.
            alvo_x, alvo_y = (cx, cy) if cenario.borda else (cx - 0.28 * rx, cy - 0.94 * ry)
            preferido = np.abs(xs - alvo_x).argmin(), np.abs(ys - alvo_y).argmin()
            if (dentro[preferido] and distancia[preferido] >= afastamento
                    and maximo_amostrado[preferido] < 0.05):
                controle_id = preferido
        controle_face = amostrar(final)[controle_id] if controle_id else None
        controle_cabeca = amostrar(face_cabeca)[controle_id] if controle_id else None
        media = (potencia - 0.001655) * placa + 0.00165 * malha.fonte(modelo.rotulos == 2) + 0.000005 * celula
        # Manter a partição média de I²R do cenário na referência estacionária.
        pico_celula = 0.0045 if pulso == PIOR else (0.0045 * (0.33 / 0.79) ** 2 if pulso else 0)
        perdas_ciclo = pico_celula * pulso.segundos / 600 if pulso else 0
        regime = modelo.regime(media + perdas_ciclo * (celula - placa))
        alvo = modelo.superficie(regime).max()
        tempo = np.interp(0.632 * alvo, np.r_[0, np.maximum.accumulate(serie)],
                          np.arange(serie.size + 1) * 600) if serie[-1] >= 0.632 * alvo else None
        temperaturas = []
        for quarto in (20, 25, 30):
            absoluto = estado + quarto + (37 - quarto) * campo
            face = final + quarto + (37 - quarto) * face_cabeca
            # O termopar de face segue o pico da fonte, independente do fundo da cabeça.
            quente = np.unravel_index(np.where(projecao, final, -np.inf).argmax(), face.shape)
            fundo = float((37 - quarto) * (face_cabeca[quente] - controle_cabeca)) if controle_id else None
            bruto = float(face[quente] - quarto - (37 - quarto) * controle_cabeca
                          - controle_face) if controle_id else None
            temperaturas.append({
                "quarto": quarto,
                "placa": float(placa @ absoluto),
                "celula": float(celula @ absoluto),
                "placa_max": float(absoluto[modelo.rotulos.ravel() == 1].max()),
                "celula_max": float(absoluto[modelo.rotulos.ravel() == 4].max()),
                "rd12": bruto,
                "fundo_rd12": fundo,
                "delta_dispositivo": bruto - fundo if controle_id else None,
                "quente_xy": [float(malha.centros[i][pos]) for i, pos in enumerate(quente)],
                "quente_sob_cabeca": bool(elipse(cenario, *(malha.centros[i][pos]
                                                            for i, pos in enumerate(quente)))),
            })
        resultados.append({
            "mW": 1000 * potencia,
            "pulso": "pior" if pulso == PIOR else "referência" if pulso else "constante",
            "face": float(final[projecao].max()),
            "face_ciclo": float(maximo[projecao].max()),
            "onda_face": float((maximo - minimo)[projecao].max()),
            "onda_placa": onda,
            "controle_m": afastamento,
            "controle_escolhido_m": float(distancia[controle_id]) if controle_id else None,
            "controle_xy": [float(valores[pos]) for valores, pos in zip((xs, ys), controle_id)]
            if controle_id else None,
            "controle_delta": float(maximo_amostrado[controle_id]) if controle_id else None,
            "distancia_disponivel": float(distancia[dentro].max(initial=0)),
            "melhor_delta_controle": float(maximo_amostrado[dentro & (distancia > 0)].min(initial=np.inf)),
            "delta_corrigido": float(final[projecao].max() - controle_face) if controle_id else None,
            "segundos_63": tempo,
            "fracao_regime": float(serie[-1] / alvo),
            "erro_regime": float(abs(media.sum() - modelo.perda @ regime) / media.sum()),
            "erro_ciclo": float(erro),
            "temperaturas": temperaturas,
            "falha_mW": {nome: float(1000 / (g[projecao].max() - amostrar(g)[controle_id]))
                          if controle_id else None for nome, g in ganho.items()},
        })
        if potencia == 0.0501 and pulso == PIOR:
            iy = np.argmin(abs(malha.centros[1] - cenario.largura / 2))
            campo_total = (25 + 12 * campo + estado).reshape(malha.forma)
            cortes.append((malha.faces[0], malha.faces[2], campo_total[:, iy, :].T, caixas))
    return resultados, cortes, malha.forma


def verificacao_analitica():
    faces = np.linspace(-0.42, 0.42, 44)
    malha = Malha((faces,) * 3)
    mat = Material(1, 1, 1)
    rotulos = np.zeros(malha.forma, dtype=np.uint8)
    x, y, z = malha.coords
    raio = np.sqrt(x*x + y*y + z*z)
    # Em regime, a condição de contorno radial exata remove a truncagem.
    conv = {}
    for eixo, lado in product(range(3), (0, -1)):
        coordenadas = list(malha.centros)
        coordenadas[eixo] = [faces[lado]]
        r = np.sqrt(sum(v*v for v in np.meshgrid(*coordenadas, indexing="ij")))
        conv[eixo, lado] = 0, np.squeeze(1 / (4 * np.pi * r), axis=eixo)
    modelo = Modelo(malha, [mat], rotulos, np.zeros((1, 1)), conv)
    esfera = malha.fonte(raio <= 0.035)
    regime = modelo.regime(modelo.contorno + esfera).reshape(malha.forma)
    amostra = (raio >= 0.075) & (raio <= 0.20)
    exato = 1 / (4 * np.pi * raio[amostra])
    erro_regime = np.max(abs(regime[amostra] / exato - 1))
    trans = Modelo(malha, [mat], rotulos, np.zeros((1, 1)), contornos_uniformes(0))
    dt, t = 0.0002, 0.018
    estado = np.zeros(malha.volume.size)
    ponto = malha.fonte(raio < 1e-8)
    for _ in range(round(t / dt)):
        estado = trans.passo(estado, dt, ponto)
    exato *= erfc(raio[amostra] / (2 * np.sqrt(t)))
    erro_trans = np.max(abs(estado.reshape(malha.forma)[amostra] / exato - 1))
    return float(erro_regime), float(erro_trans)


def verificacoes():
    analitico = verificacao_analitica()
    malha = Malha((np.linspace(-0.1, 0.1, 14),) * 3)
    rotulos = np.zeros(malha.forma, dtype=np.uint8)
    fonte = malha.fonte(malha.indices == malha.indices[6, 6, 6])
    mat = Material(0.04, 45, 1400)
    a, b = [Modelo(malha, [replace(mat, k=k)], rotulos, np.zeros((1, 1)),
                   contornos_uniformes(0)) for k in (0.04, 0.08)]
    regime = a.regime(fonte)
    saldo = abs(a.perda @ regime - fonte.sum())
    razoes = (float(a.regime(2 * fonte).max() / regime.max()),
              float(b.regime(fonte).max() / regime.max()))

    def metrica(n, dt):
        m = Malha((np.linspace(0, 0.1, n + 1),) * 3)
        modelo = Modelo(m, [mat], np.zeros(m.forma, dtype=np.uint8),
                        np.zeros((1, 1)), contornos_uniformes(0.2))
        estado = constante(modelo, m.fonte(np.ones(m.forma)), dt, 3600)
        return modelo.superficie(estado).max()

    base, malha_fina, tempo_fino = metrica(12, 60), metrica(16, 60), metrica(16, 30)
    erros = abs(base / malha_fina - 1), abs(malha_fina / tempo_fino - 1)
    if max(analitico) > 0.05:
        raise AssertionError(f"Solução analítica fora da tolerância: {analitico}")
    if saldo >= 0.01:
        raise AssertionError(f"Balanço em regime fora da tolerância: {saldo}")
    if max(erros) >= 0.02:
        raise AssertionError(f"Convergência fora da tolerância: {erros}")
    if not np.allclose(razoes, (2, 0.5), rtol=0.05):
        raise AssertionError(f"Sabotagem de potência ou k: razões {razoes}")
    if controle(np.array([True, False]), np.array([False, False]), np.array([0.03, 0.08]),
                np.array([0.07, 0.01])) != (None, None):
        raise AssertionError("Controle fora da cabeça foi aceito")

    # A solução com fonte é comum às três temperaturas do quarto. A tolerância
    # de 1 n°C admite arredondamento ao subtrair a linha de base.
    resultados, _, _ = avaliar(Cenario(coberto=True), 0.008, [(0.0501, PIOR)], 148, 1)
    referencia = resultados[0]
    leituras = referencia["temperaturas"]
    deltas = [t["delta_dispositivo"] for t in leituras]
    tolerancia_rd12 = 1e-9
    if any(delta is None for delta in deltas):
        raise AssertionError("Cenário de referência do RD-12 sem controle")
    variacao = max(deltas) - min(deltas)
    if variacao > tolerancia_rd12:
        raise AssertionError(f"RD-12 depende da temperatura do quarto: variação de {variacao:.9g} °C")
    if (len({tuple(t["quente_xy"]) for t in leituras}) != 1
            or max(abs(d - referencia["delta_corrigido"]) for d in deltas) > tolerancia_rd12):
        raise AssertionError("RD-12 deve usar o máximo da fonte e o mesmo ponto nos três quartos")
    print(f"RD-12 (20, 25 e 30 °C): variação de {variacao:.3g} °C.")
    print(f"Analítica (regime, transiente): {analitico}. Balanço: {saldo:.2e}.")
    print(f"Convergência (malha, tempo): {erros}. Razões (2P, 2k): {razoes}.")


def executar_lote(tarefa):
    nome, cenario, cargas, dx, dt, dt_radio = tarefa
    resultado, cortes, forma = avaliar(cenario, dx, cargas, dt, dt_radio)
    print(f"{nome}: {forma}, {len(resultado)} séries", flush=True)
    return nome, resultado, cortes, forma


def refinar_fundo(cenario, passo, resultados):
    """Refina apenas o campo estacionário da cabeça, nos mesmos pontos físicos."""
    for nome, series in resultados.items():
        c = replace(cenario, borda=nome.startswith("borda"), coberto="cobert" in nome)
        campos = []
        for tamanho in (0.005, 0.0035):
            modelo, peso, _, _ = construir(c, passo, passo_contato=tamanho)
            _, face = regime_cabeca(modelo, peso)
            campos.append(RegularGridInterpolator(modelo.malha.centros[:2], face))
        for serie in series:
            if serie["controle_xy"] is None:
                continue
            for t in serie["temperaturas"]:
                x = [t["quente_xy"], serie["controle_xy"]]
                diffs = [np.diff(campo(x))[0] * (t["quarto"] - 37) for campo in campos]
                t["rd12_malha_fonte"] = t["rd12"]
                t["fundo_rd12"] = float(diffs[-1])
                t["rd12"] = t["delta_dispositivo"] + t["fundo_rd12"]
                t["variacao_refino_fundo"] = float(abs(diffs[-1] - diffs[0]))
        print(f"Campo de fundo refinado: {nome}", flush=True)
    return resultados


def figuras(destino, cortes, sensibilidades, referencia):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle
    from matplotlib.ticker import FuncFormatter

    def pt_br(valor, _):
        return f"{valor:g}".replace(".", ",")

    formato = FuncFormatter(pt_br)
    x, z, temperatura, caixas = cortes[0]
    fig, ax = plt.subplots(figsize=(8, 3.4), layout="constrained")
    imagem = ax.pcolormesh(x * 100, z * 100, temperatura, cmap="inferno")
    for caixa in caixas:
        ax.add_patch(Rectangle((100 * caixa.inicio[0], 100 * caixa.inicio[2]),
                               100 * caixa.tamanho[0], 100 * caixa.tamanho[2],
                               fill=False, edgecolor="white", linewidth=0.85))
    for texto, caixa in zip(("Placa", "Sensor", "Bateria"), caixas):
        xc, zc = (100 * (caixa.inicio[i] + caixa.tamanho[i] / 2) for i in (0, 2))
        ax.text(xc, zc, texto, ha="center", va="center", fontsize=7, color="white",
                bbox={"facecolor": "#171323", "alpha": 0.76, "linewidth": 0, "pad": 1.8})
    fig.colorbar(imagem, ax=ax, label="Temperatura (°C)", format=formato)
    ax.set(xlabel="Posição longitudinal (cm)", ylabel="Altura (cm)", title="Corte vertical em 8 h")
    ax.xaxis.set_major_formatter(formato)
    ax.yaxis.set_major_formatter(formato)
    fig.savefig(destino / "calc05-corte.png", dpi=180)
    plt.close(fig)

    dados = sorted(sensibilidades.items(), key=lambda item: abs(item[1][1] - item[1][0]))
    fig, ax = plt.subplots(figsize=(8, max(3, len(dados) * 0.34)), layout="constrained")
    for i, (nome, extremos) in enumerate(dados):
        for extremo, cor in zip(extremos, ("#245b86", "#b74c32")):
            ax.barh(i, extremo - referencia, left=referencia, height=0.54, color=cor, alpha=0.8)
    ax.axvline(referencia, color="0.2", lw=0.8)
    ax.legend(handles=[Patch(color="#245b86", label="Primeiro extremo"),
                       Patch(color="#b74c32", label="Segundo extremo")],
              loc="lower right", frameon=False)
    ax.set(yticks=np.arange(len(dados)), yticklabels=[nome for nome, _ in dados],
           xlabel="Elevação pela fonte na face em 8 h (°C)")
    ax.xaxis.set_major_formatter(formato)
    fig.savefig(destino / "calc05-tornado.png", dpi=180)
    plt.close(fig)


def principal():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--conferir", action="store_true", help="executa as verificações pequenas do CI")
    cli.add_argument("--saida", type=Path, default=Path("resultados-calc05"))
    cli.add_argument("--config", type=Path, help="JSON com parâmetros medidos nos campos de Cenario")
    cli.add_argument("--controle-fixo", action="store_true", help="repete um ponto físico quando elegível")
    cli.add_argument("--dx", type=float, default=0.004)
    cli.add_argument("--dt", type=int, default=148)
    cli.add_argument("--dt-radio", type=int, default=1)
    cli.add_argument("--processos", type=int, default=1)
    cli.add_argument("--somente", choices=("convergencia", "cenarios", "sensibilidade", "fundo"))
    args = cli.parse_args()
    if args.conferir:
        verificacoes()
        return
    params = json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
    if args.controle_fixo:
        params["controle_fixo"] = True
    for material in ("enchimento", "plastico"):
        if material in params:
            params[material] = Material(**params[material])
    c = Cenario(**params)
    if args.somente == "fundo":
        caminho = args.saida / "cenarios.json"
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        dados["resultados"] = refinar_fundo(c, args.dx, dados["resultados"])
        (args.saida / "cenarios-fundo.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
        return
    cargas = [(p / 1000, pulso) for p in (9, 31, 45, 50.1)
              for pulso in ((None, REFERENCIA) if p == 9 else (None, REFERENCIA, PIOR))]
    critico = [(0.0501, PIOR)]
    tarefas = []
    dt = args.dt
    if args.somente in (None, "cenarios"):
        tarefas.extend((nome, replace(c, borda=borda, coberto=coberto), cargas, args.dx, dt, args.dt_radio)
                       for borda, coberto, nome in ((False, False, "centro"),
                                                    (False, True, "centro coberto"),
                                                    (True, False, "borda"),
                                                    (True, True, "borda coberta")))
    if args.somente in (None, "convergencia"):
        for borda, coberto, nome in ((False, False, "referência"), (False, True, "coberto"),
                                     (True, True, "borda coberta")):
            for grau, dx, repouso, radio in (
                ("malha anterior", args.dx * 1.25, dt, args.dt_radio),
                ("malha final", args.dx, dt, args.dt_radio),
                ("tempo refinado", args.dx, dt // 2, args.dt_radio / 2),
            ):
                tarefas.append((f"{nome} {grau}", replace(c, borda=borda, coberto=coberto), critico,
                                dx, repouso, radio))
    if args.somente in (None, "sensibilidade"):
        faixas = {
            "Profundidade": (("profundidade", 0.004, 0.025),),
            "Dimensões do bloco": (("altura", 0.060, 0.140), ("comprimento", 0.55, 0.75),
                                   ("largura", 0.40, 0.55)),
            "Separação das caixas": (("separacao", 0.015, 0.060),),
            "Contato da cabeça": (("diametro_contato", (0.14, 0.11), (0.23, 0.20)),),
            "Cabelo": (("r_cabelo", 0.002, 0.18),),
            "Interface": (("r_interface", 0.002, 0.18),),
            "Convecção": (("h_superior", 1.0, 6.0), ("h_lateral", 1.0, 5.0)),
            "Enchimento": (("enchimento", Material(0.030, 27, 1100), Material(0.060, 75, 1720)),),
            "Case": (("plastico", Material(0.11, 1240, 1590), Material(0.21, 1270, 1300)),),
            "Propriedades LFP": (("k_celula", (15, 0.10, 0.10), (45, 0.35, 0.35)),
                                 ("cp_celula", 1400, 2000), ("massa_celula", 0.035, 0.045)),
        }
        tarefas.append(("sensibilidade nominal", c, critico, args.dx, dt, args.dt_radio))
        for nome, campos in faixas.items():
            for extremo in (0, 1):
                alteracoes = {campo: valores[extremo] for campo, *valores in campos}
                tarefas.append((f"sensibilidade {nome} {extremo}", replace(c, **alteracoes),
                                critico, args.dx, dt, args.dt_radio))
    args.saida.mkdir(parents=True, exist_ok=True)
    resultados, cortes, formas = {}, {}, {}
    caminho = args.saida / f"{args.somente or 'completo'}.json"

    def registrar(lote):
        nome, resultado, corte, forma = lote
        resultados[nome], cortes[nome], formas[nome] = resultado, corte, forma
        caminho.write_text(json.dumps({"resultados": resultados, "malhas": formas},
                                     indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")

    if args.processos == 1:
        for tarefa in tarefas:
            registrar(executar_lote(tarefa))
    else:
        with ProcessPoolExecutor(max_workers=args.processos) as executor:
            # Escrever as malhas de verificação assim que saírem, inclusive em uma rodada longa.
            fila = sorted(tarefas, key=lambda t: len(t[2]))
            for pronto in as_completed([executor.submit(executar_lote, tarefa) for tarefa in fila]):
                registrar(pronto.result())
    if args.somente in (None, "sensibilidade"):
        extremos = {nome: [resultados[f"sensibilidade {nome} {lado}"][0]["face"] for lado in (0, 1)]
                    for nome in faixas}
        figuras(args.saida, cortes["sensibilidade nominal"], extremos,
                resultados["sensibilidade nominal"][0]["face"])


if __name__ == "__main__":
    principal()

