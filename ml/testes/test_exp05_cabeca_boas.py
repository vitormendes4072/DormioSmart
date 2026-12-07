"""Controles sintéticos para o portão temporal da BOAS."""

from datetime import datetime

import numpy as np
import pytest
from scipy.ndimage import gaussian_filter1d

from boas_dados import ler_hipnograma
from exp05_alinhamento import (Registro, Sinal, alinhar_eeg, atrasos_por_terco,
                               ler_edf, medir_atrasos)
from exp05_cabeca_boas import EIXOS, conferir_grade_psg


def test_recupera_atraso_e_deriva_sem_conhecer_estagios():
    rng = np.random.default_rng(42)
    tempo = np.arange(4 * 3600 * 8) / 8
    faixa = rng.exponential(size=len(tempo))
    psg = np.interp(tempo, tempo + 0.375 + 0.125 * tempo / 3600, faixa)

    alinhamento = atrasos_por_terco(psg, faixa, 0)

    assert alinhamento["passou"]
    assert alinhamento["atraso_inicial_s"] == pytest.approx(0.375, abs=0.125)
    assert alinhamento["deriva_s_h"] == pytest.approx(0.125, abs=0.125)


def test_reprova_atraso_de_dois_segundos():
    faixa = np.random.default_rng(42).exponential(size=9600)
    psg = np.r_[np.zeros(16), faixa[:-16]]
    alinhamento = atrasos_por_terco(psg, faixa, 0)

    assert alinhamento["atraso_inicial_s"] == pytest.approx(2)
    assert not alinhamento["passou"]


def test_reprova_deriva_acima_da_tolerancia():
    rng = np.random.default_rng(42)
    tempo = np.arange(2 * 3600 * 8) / 8
    faixa = gaussian_filter1d(rng.exponential(size=len(tempo)), 6)
    psg = np.interp(tempo, tempo + 0.25 + 1.5 * tempo / 3600, faixa)

    alinhamento = atrasos_por_terco(psg, faixa, 0)

    assert alinhamento["deriva_s_h"] == pytest.approx(1.5, abs=0.15)
    assert not alinhamento["passou"]


def test_reprova_envelope_periodico_com_picos_ambiguos():
    faixa = np.tile([0.0] * 15 + [1.0], 600)

    with pytest.raises(ValueError, match="margem 0.000"):
        atrasos_por_terco(faixa, faixa, 0)


def test_epoca_sem_rotulo_permanece_na_grade():
    tsv = ("onset\tduration\tbegsample\tendsample\tstage_hum\n"
           "0\t30\t1\t7680\t0\n"
           "30\t30\t7681\t15360\t8\n"
           "60\t30\t15361\t23040\t4\n")
    epocas = ler_hipnograma(tsv)
    psg = Registro(datetime(2000, 1, 1), 90, {"PSG_THOR": Sinal(np.zeros(23040), 256, "uV")})

    assert epocas == ("Wake", None, "REM")
    conferir_grade_psg(psg, epocas)
    with pytest.raises(ValueError, match="Grade do hipnograma"):
        conferir_grade_psg(psg, ("Wake", "REM"))


def test_leitor_rejeita_edf_sem_terceiro_eixo(tmp_path):
    arquivo = tmp_path / "faixa.edf"
    fixo = bytearray(b" " * 256)
    fixo[:8] = b"0       "
    fixo[168:184] = b"01.01.0000.00.00"
    fixo[184:192] = b"768     "
    fixo[236:244] = b"1       "
    fixo[244:252] = b"1       "
    fixo[252:256] = b"2   "
    canais = b"".join(eixo.encode("ascii").ljust(16) for eixo in EIXOS[:2]).ljust(512)
    arquivo.write_bytes(fixo + canais)

    with pytest.raises(ValueError, match="Canal obrigatório ausente"):
        ler_edf(arquivo, EIXOS)

def test_ancora_eeg_sincroniza_polaridades_e_escalas_diferentes():
    rng = np.random.default_rng(42)
    taxa = 32
    ganho = np.repeat(rng.uniform(0.3, 3, size=9600), taxa // 8)
    tempo = np.arange(len(ganho)) / taxa
    faixa = ganho * np.sin(2 * np.pi * 4 * tempo)
    psg = np.r_[np.zeros(taxa // 2), faixa[:-taxa // 2]]
    inicio = datetime(2000, 1, 1)

    def registro(sinais):
        return Registro(inicio, len(ganho) / taxa,
                        {nome: Sinal(x, taxa, "uV") for nome, x in sinais.items()})

    resultado = alinhar_eeg(
        registro({"HB_1": faixa, "HB_2": -2 * faixa}),
        registro({"PSG_F3": psg, "PSG_F4": -psg, "PSG_EOGL": 0.1 * psg, "PSG_EOGR": -3 * psg}),
    )

    assert resultado["passou"]
    assert resultado["atraso_inicial_s"] == pytest.approx(0.5, abs=0.125)
    assert resultado["canais_eog"] == ["PSG_EOGL", "PSG_EOGR"]


def test_rejeita_psg_sem_eog_completo():
    vazio = Registro(datetime(2000, 1, 1), 0, {})
    with pytest.raises(ValueError, match="Configuração de EOG"):
        alinhar_eeg(vazio, vazio)


def test_registra_todos_os_tercos_quando_o_primeiro_e_ambiguo():
    faixa = np.tile([0.0] * 15 + [1.0], 600)
    resultado = medir_atrasos(faixa, faixa, 0)

    assert not resultado["passou"]
    assert [terco["terco"] for terco in resultado["tercos"]] == [1, 2, 3]
    assert "deriva_s_h" not in resultado
