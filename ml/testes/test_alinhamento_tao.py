"""Controles da busca sem rótulos de estágio."""

import json

import numpy as np

from alinhamento_tao import avaliar, ler_eventos


def test_eventos_usam_grafia_do_arquivo_e_passagem_de_dia(tmp_path):
    caminho = tmp_path / "annotation.json"
    caminho.write_text(json.dumps({
        "record_start": 86390,
        "events": [
            {"evnet_start": i, "event_duration": 10, "event_type": "hypo"}
            for i in range(30)
        ],
    }), encoding="utf-8")
    inicios, duracoes = ler_eventos(caminho)
    np.testing.assert_array_equal(inicios, np.arange(10, 40))
    np.testing.assert_array_equal(duracoes, np.full(30, 10))


def test_recupera_deslocamento_e_recusa_envelope_sem_eventos():
    rng = np.random.default_rng(19070)
    inicios = np.arange(250, 6050, 120) + rng.integers(0, 30, size=49)
    duracoes = np.full(len(inicios), 10)
    deslocamento = 41
    envelope = rng.normal(-60, 1, 6500)
    janelas = np.arange(-90, 91)
    negativo = avaliar(envelope, inicios, duracoes, janelas, n=99)
    assert not negativo["alinhado"]

    for fim in inicios - deslocamento + duracoes:
        envelope[fim - 5:fim] -= 15
    positivo = avaliar(envelope, inicios, duracoes, janelas, n=99)
    assert positivo["alinhado"]
    assert positivo["deslocamento_s"] == deslocamento
