import numpy as np
import pandas as pd
import pytest

from boas_dados import ler_cinta
from ressleepnet_boas import AMOSTRAS_MODELO, MAX_EPOCAS, classes_modelo, preparar, validar_referencia
from test_boas_dados import criar_edf


def test_carregador_duas_cintas_em_escala_fisica(tmp_path):
    edf = tmp_path / "sintetico.edf"
    criar_edf(edf)
    _, thor = ler_cinta(edf, ("REM",), 30, fisico=True)
    _, abd = ler_cinta(edf, ("REM",), 30, fisico=True, canal=b"PSG_ABD")

    def fisico(adc):
        return -100 + (adc + 32768) * 200 / 65535

    assert thor.shape == abd.shape == (7680,)
    np.testing.assert_allclose(thor[:256], fisico(np.arange(256)))
    np.testing.assert_allclose(abd, fisico(11))
    with pytest.raises(ValueError, match="PSG_NAO"):
        ler_cinta(edf, ("REM",), 30, canal=b"PSG_NAO")


def test_reamostragem_e_preenchimento_preservam_frequencia():
    t = np.arange(60 * 256) / 256
    x = preparar(np.sin(2 * np.pi * 0.25 * t), 2)
    assert x.shape == (MAX_EPOCAS * AMOSTRAS_MODELO,)
    assert x.mean() == pytest.approx(0, abs=1e-6)
    assert x.std() == pytest.approx(1, abs=1e-6)
    validas = x[:2 * AMOSTRAS_MODELO]
    assert np.abs(np.fft.rfft(validas)).argmax() == 15
    assert np.ptp(x[2 * AMOSTRAS_MODELO:]) == 0


def test_grade_e_classes_sao_verificadas_antes_de_parear():
    tabela = pd.DataFrame({"segundos": [0, 60], "estagio": ["Wake", "REM"]})
    assert validar_referencia(("Wake", None, "REM"), tabela) == [0, 2]
    with pytest.raises(ValueError, match="divergem"):
        validar_referencia(("Wake", "REM", None), tabela)
    probs = np.array([[0.1, 0.3, 0.2, 0.4]])
    assert classes_modelo(probs, 4).tolist() == [3]
    assert classes_modelo(probs, 3).tolist() == [1]
