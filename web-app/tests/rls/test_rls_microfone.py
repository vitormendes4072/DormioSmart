"""A autorização de movimento não concede autorização acústica."""
import json

def _gravar(sessao, device, leitura):
    return sessao.executar("select public.registrar_leitura_da_sessao(%s, %s::jsonb)",
                           (device, json.dumps(leitura)))[0][0]

def _celular(sessao):
    return sessao.executar(
        "select id from public.parear_dispositivo('Celular', 'celular', %s)",
        ("fa" * 32,),
    )[0][0]


def _dados():
    return {"movimento_total": 9.8, "status": "Repouso", "epoca_segundos": 30,
            "captured_at": "2026-01-01T01:00:00Z"}

def test_banco_recusa_audio_sem_aceite(como, cenario):
    with como(cenario["ana"]) as ana:
        celular = _celular(ana)
        leitura = _dados()
        leitura["respiracao_acustica"] = {"aceite": str(cenario["ana"]), "estado": "detectada",
                                           "rpm": 12, "fonte": "VOICE_RECOGNITION"}
        erro = ana.negado("select public.registrar_leitura_da_sessao(%s, %s::jsonb)",
                          (celular, json.dumps(leitura)))
        assert erro.pgcode == "PT403", erro

def test_retirar_so_o_som_e_proteger_a_revogacao(como, cenario):
    with como(cenario["ana"]) as ana:
        celular = _celular(ana)
        aceite = ana.executar("select public.consentir_microfone('microfone-v1')")[0][0]["aceite"]
        leitura = _dados()
        leitura["respiracao_acustica"] = {"aceite": aceite, "estado": "detectada",
                                           "rpm": 12, "fonte": "VOICE_RECOGNITION"}
        registro = _gravar(ana, celular, leitura)
        assert ana.executar("select respiracao_rpm from public.sleep_data where id=%s", (registro,)) == [(12,)]
        assert ana.executar("select public.revogar_microfone(true)") == [(1,)]
        assert ana.executar(
            "select movimento_total, respiracao_estado, respiracao_rpm, respiracao_fonte "
            "from public.sleep_data where id=%s", (registro,)
        ) == [(9.8, None, None, None)]
        assert ana.executar("select public.revogar_microfone(true)") == [(0,)]
        erro = ana.negado("select public.registrar_leitura_da_sessao(%s, %s::jsonb)",
                          (celular, json.dumps(leitura)))
        assert erro.pgcode == "PT403", erro
    with como(cenario["bruno"]) as bruno:
        assert bruno.executar("select * from public.consentimentos_microfone where user_id=%s",
                              (cenario["ana"],)) == []
        assert bruno.negado("update public.consentimentos_microfone set revogado_em=null").pgcode == "42501"
