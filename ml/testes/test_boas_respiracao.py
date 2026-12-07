import math

import numpy as np
import pytest

from boas_respiracao import SEGUNDOS_EPOCA, TAXA, medir_epoca


def seno(rpm, fase=0):
    t = np.arange(SEGUNDOS_EPOCA * TAXA) / TAXA
    return 1000 + 5 * np.sin(2 * np.pi * rpm / 60 * t + fase)


@pytest.mark.parametrize("rpm", [9, 12, 15, 24])
@pytest.mark.parametrize("fase", [0, 1.6, 3.2, 4.8])
def test_frequencia_sintetica_dentro_da_faixa(rpm, fase):
    detectada, frequencia, cv_intervalo, _, *potencias = medir_epoca(seno(rpm, fase))
    assert detectada
    assert frequencia == pytest.approx(rpm, abs=1)
    assert cv_intervalo < 0.15
    assert sum(potencias) == pytest.approx(1)


@pytest.mark.parametrize("rpm", [6, 30])
def test_frequencia_fora_do_contrato(rpm):
    detectada, frequencia, *_ = medir_epoca(seno(rpm))
    assert not detectada
    assert math.isnan(frequencia)


def test_plano_e_lacuna_ficam_sem_estimativa():
    plano = np.ones(SEGUNDOS_EPOCA * TAXA)
    com_lacuna = seno(15)
    com_lacuna[100:130] = np.nan
    for sinal in (plano, com_lacuna):
        detectada, *medidas = medir_epoca(sinal)
        assert not detectada
        assert all(map(math.isnan, medidas))
