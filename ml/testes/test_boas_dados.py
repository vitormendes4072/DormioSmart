import numpy as np
import pytest

from boas_dados import ler_cinta, ler_hipnograma
from boas_extrair import extrair
from boas_respiracao import TAXA


def test_hipnograma_usa_consenso_humano_e_indices_de_amostra():
    texto = ("onset\tduration\tbegsample\tendsample\tstage_hum\tstage_ai\n"
             "0\t30\t1\t7680\t4\t0\n"
             "30\t30\t7681\t15360\t8\t4\n")
    assert ler_hipnograma(texto) == ("REM", None)
    deslocado = texto.replace("7681\t15360", "7682\t15361")
    with pytest.raises(ValueError, match="índices do hipnograma"):
        ler_hipnograma(deslocado)


def criar_edf(caminho, canal=b"PSG_THOR"):
    def campo(x, n):
        return (x if isinstance(x, bytes) else str(x).encode("ascii")).ljust(n)

    campos = (0, "", "", "01.01.20", "21.00.00", 768, "", 30, 1, 2)
    larguras = (8, 80, 80, 8, 8, 8, 44, 8, 8, 4)
    fixo = b"".join(campo(x, n) for x, n in zip(campos, larguras))
    descricoes = ((16, (b"PSG_ABD", canal)), (80, ("", "")), (8, ("uV", "uV")),
                  (8, (-100, -100)), (8, (100, 100)), (8, (-32768, -32768)),
                  (8, (32767, 32767)), (80, ("", "")), (8, (256, 256)), (32, ("", "")))
    sinais = b"".join(campo(x, n) for n, valores in descricoes for x in valores)
    dados = np.tile(np.r_[np.full(256, 11), np.arange(256)], 30).astype("<i2")
    caminho.write_bytes(fixo + sinais + dados.tobytes())


def test_edf_usa_apenas_torax_e_confere_duracao(tmp_path):
    caminho = tmp_path / "sintetico.edf"
    criar_edf(caminho)
    cab, cinta = ler_cinta(caminho, ("REM",), 30)
    assert cab.total_thor == 7680
    np.testing.assert_array_equal(cinta, np.tile(np.arange(256), 30))
    with pytest.raises(ValueError, match="RecordingDuration"):
        ler_cinta(caminho, ("REM",), 31)
    with pytest.raises(ValueError, match="Quantidade de épocas"):
        ler_cinta(caminho, ("REM", "REM"), 30)

    criar_edf(caminho, canal=b"PSG_CAN")
    with pytest.raises(ValueError, match="PSG_THOR"):
        ler_cinta(caminho, ("REM",), 30)


def test_epoca_rotulada_com_cinta_plana_permanece_na_tabela():
    t = np.arange(TAXA * 30) / TAXA
    ciclo = np.sin(2 * np.pi * 0.25 * t)
    bruto = np.concatenate((ciclo, np.zeros_like(ciclo), ciclo))
    tabela = extrair(bruto, ("Wake", "REM", "NonREM2"))
    assert tabela["estagio"].tolist() == ["Wake", "REM", "NonREM2"]
    assert tabela["detectada"].tolist() == [True, False, True]
    assert tabela["delta_rpm"].isna().all()
