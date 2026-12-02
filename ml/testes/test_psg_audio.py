from datetime import datetime

import numpy as np
import pytest

from psg_audio import Estudo, Segmento, blocos_microfone, casar_segmentos, ler_rml
import psg_audio_download
from psg_audio_features import ZERO_CONTINUO, lacuna_digital


def test_rml_so_pontuacao_humana_epocas_completas_e_lacuna(tmp_path):
    caminho = tmp_path / "artificial.rml"
    caminho.write_text("""
<PatientStudy xmlns="urn:synthetic">
  <Acquisition><Sessions><Session>
    <RecordingStart>2020-01-01T23:59:00</RecordingStart>
    <Duration>125</Duration>
    <Segments>
      <Segment><StartTime>2020-01-01T23:59:00</StartTime><Duration>60</Duration></Segment>
      <Segment><StartTime>2020-01-02T00:00:30</StartTime><Duration>35</Duration></Segment>
    </Segments>
  </Session></Sessions></Acquisition>
  <ScoringData><StagingData>
    <MachineStaging><NeuroAdultAASMStaging>
      <Stage Type="NonREM3" Start="0"/>
    </NeuroAdultAASMStaging></MachineStaging>
    <UserStaging><NeuroAdultAASMStaging>
      <Stage Type="Wake" Start="0"/>
      <Stage Type="NotScored" Start="30"/>
      <Stage Type="REM" Start="60"/>
    </NeuroAdultAASMStaging></UserStaging>
  </StagingData></ScoringData>
</PatientStudy>
""", encoding="utf-8")
    estudo = ler_rml(caminho)
    assert estudo.epocas == ((0, "Wake"), (90, "REM"))
    assert estudo.segmentos[1].inicio.day == 2


def criar_edf(caminho, rotulos=("EEG A1-A2", "Tracheal", "Mic"), hora="23.59.00"):
    def pad(texto, largura):
        return str(texto).encode("ascii").ljust(largura)

    n = len(rotulos)
    fixos = ("0", "", "", "01.01.20", hora, 256 * (1 + n), "EDF", 1, 1, n)
    larguras = (8, 80, 80, 8, 8, 8, 44, 8, 8, 4)
    fixo = b"".join(pad(v, w) for v, w in zip(fixos, larguras))
    campos = [
        (16, rotulos), (80, [""] * n), (8, ["uV"] * n),
        (8, [-100] * n), (8, [100] * n), (8, [-32768] * n), (8, [32767] * n),
        (80, [""] * n), (8, [1] + [48000] * (n - 1)), (32, [""] * n),
    ]
    sinais = b"".join(pad(v, w) for w, valores in campos for v in valores)
    dados = np.r_[np.array([27]), np.full(48000, 13), np.full(48000, -2)].astype("<i2")
    caminho.write_bytes(fixo + sinais + dados.tobytes())


def test_edf_extrai_so_canal_ambiente_e_rejeita_hora_deslocada(tmp_path):
    caminho = tmp_path / "artificial.edf"
    criar_edf(caminho)
    inicio = datetime(2020, 1, 1, 23, 59)
    estudo = Estudo(inicio, (Segmento(inicio, 1),), ())
    [(cab, arquivo)] = casar_segmentos(estudo, [caminho])
    assert cab.microfone == 2
    np.testing.assert_array_equal(next(blocos_microfone(cab, arquivo)), np.full(48000, -2))

    criar_edf(caminho, hora="23.59.01")
    with pytest.raises(ValueError, match="relógio"):
        casar_segmentos(estudo, [caminho])

    criar_edf(caminho, rotulos=("EEG A1-A2", "Tracheal", "Outra entrada"))
    with pytest.raises(ValueError, match="canal ambiente"):
        casar_segmentos(estudo, [caminho])


def test_lacuna_usa_zeros_exatos_e_conta_fronteira():
    pcm = np.ones(3 * ZERO_CONTINUO, dtype="<i2")
    pcm[::2] = 0  # Nível baixo com muitos zeros não indica preenchimento.
    assert not lacuna_digital(pcm, ZERO_CONTINUO, ZERO_CONTINUO)
    pcm[1:ZERO_CONTINUO + 1] = 0
    assert lacuna_digital(pcm, ZERO_CONTINUO, ZERO_CONTINUO)
    assert not lacuna_digital(pcm, 2 * ZERO_CONTINUO, ZERO_CONTINUO)


def test_catalogo_ignora_pasta_vazia_preserva_edf_assinado(monkeypatch):
    prefixo = "/V3/APNEA_EDF/123/"
    edf = {"path": prefixo + "123[001].edf", "size": 1024, "signature": "a" * 32}
    pasta = {"path": prefixo + "BYE", "size": 0, "signature": None}
    monkeypatch.setattr(psg_audio_download, "listar_catalogo", lambda *args, **kw: [pasta, edf])
    assert psg_audio_download.listar_edfs("123") == [edf]
