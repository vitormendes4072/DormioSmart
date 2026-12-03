import numpy as np
import pandas as pd
import pytest

from exp04_acelerometro import GRADE, MODOS, RITMOS, analisar, examinar_janelas, ler_csv


def escrever(pasta, modo, z, remover=None):
    tempo = np.rint(GRADE * 1e6).astype(int)
    dados = pd.DataFrame({
        "sessao": modo, "fim": "limite", "resolucao_m_s2": 0.01, "t_us": tempo,
        "sensor_ns": tempo * 1000, "z_m_s2": z,
    })
    if remover is not None:
        dados = dados.loc[~remover]
    dados.to_csv(pasta / f"{modo}.csv", index=False)


def test_portao_processa_ritmos_e_controle_e_guarda_curvas_locais(tmp_path):
    rng = np.random.default_rng(13)
    for modo in MODOS:
        rpm = RITMOS.get(modo, 18)
        amplitude = 0.12 if modo != "vazio" else 0
        sinal = 9.8 + amplitude * np.sin(2 * np.pi * rpm / 60 * GRADE)
        escrever(tmp_path, modo, sinal + rng.normal(0, 0.001, len(GRADE)))
    ruidoso = analisar(tmp_path, 17)
    assert ruidoso["sessoes"]["vazio"]["aceitas"] > 1
    assert not ruidoso["passou"]
    # Piso periódico estacionário de baixa amplitude, igual em cada janela.
    escrever(tmp_path, "vazio", 9.8 + 0.001 * np.sin(2 * np.pi * 0.4 * GRADE))
    resultado = analisar(tmp_path, 17)
    assert resultado["passou"]
    assert resultado["sessoes"]["vazio"]["aceitas"] <= 1
    assert resultado["sessoes"]["repouso"]["diferenca_rpm"] == pytest.approx(1, abs=0.3)
    assert len(list((tmp_path / "curvas-filtradas").glob("*.npz"))) == 6
    # Um controle com a mesma potência no ritmo elimina as detecções correspondentes.
    escrever(tmp_path, "vazio", 9.8 + 0.12 * np.sin(2 * np.pi * 12 / 60 * GRADE))
    assert not analisar(tmp_path, 17)["passou"]


def test_ausencia_e_carimbo_regressivo_invalidam_as_janelas(tmp_path):
    sinal = np.sin(2 * np.pi * 0.2 * GRADE)
    escrever(tmp_path, "12a", sinal, (GRADE > 32) & (GRADE < 33))
    caminho = tmp_path / "12a.csv"
    dados = pd.read_csv(caminho)
    dados.loc[3, ["t_us", "sensor_ns"]] = dados.loc[2, ["t_us", "sensor_ns"]]
    dados.to_csv(caminho, index=False)
    tempo, _, _, _, invalidas = ler_csv(caminho, "12a")
    janelas = examinar_janelas(tempo, sinal, invalidas)
    assert janelas[0]["espectro"] is None
    assert janelas[1]["espectro"] is None
    assert janelas[1]["maior_lacuna_s"] >= 1
    assert janelas[2]["espectro"] is not None
