"""Ingestão em lote — `POST /api/data/lote` (API-03, contrato v2.6.0).

O que se trava aqui é a PROMESSA da resposta, porque é dela que o firmware
decide o que apagar da fila e o que reenviar:

  - toda leitura cai em exatamente uma lista (aceitas, rejeitadas, pendentes);
  - "aceita" só com gravação confirmada (FIX-02, item a item);
  - nada gravado e algo pendente → 503, não 200;
  - autenticação antes do envelope, e o dono nunca vem do corpo (SEC-06).

O Supabase é sempre mockado.
"""
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask

import database
import dispositivos
import lote
from device_auth import TOKEN_HEADER
from routes import init_routes

_DEVICE = {"id": "dev-uuid-1", "user_id": "user-uuid-1", "revoked_at": None}
_AUTH = {TOKEN_HEADER: "token-de-teste"}
_LEITURA = {"ax": 0.10, "ay": 0.20, "az": 9.80, "gx": 0.0, "gy": 0.0, "gz": 0.0,
            "t": 32.0, "total": 9.80, "status": "Repouso"}
# Incoerente: total muito longe de √(ax²+ay²+az²). A validação recusa.
_INVALIDA = dict(_LEITURA, total=3.0)


def _client():
    app = Flask(__name__)
    init_routes(app)
    app.testing = True
    return app.test_client()


def _post(corpo, headers=_AUTH):
    return _client().post("/api/data/lote", json=corpo, headers=headers)


def _com_device():
    return patch.object(database.db, "get_device_by_token_hash", return_value=_DEVICE)


def _particao_completa(resposta, n):
    """Cada índice 0..n-1 aparece em exatamente uma lista."""
    rej = [r["indice"] for r in resposta["rejeitadas"]]
    todos = resposta["aceitas"] + rej + resposta["pendentes"]
    return sorted(todos) == list(range(n))


# --- autenticação vem antes do envelope ------------------------------------

def test_sem_credencial_responde_401_e_nao_grava():
    with patch.object(database.db, "registrar_leitura") as gravar:
        resp = _client().post("/api/data/lote", json={"leituras": [_LEITURA]})
    assert resp.status_code == 401
    gravar.assert_not_called()


def test_envelope_invalido_sem_token_ainda_e_401():
    # Quem não se identifica não recebe diagnóstico do corpo, como no /api/data.
    resp = _client().post("/api/data/lote", json={"leituras": "nao-e-lista"})
    assert resp.status_code == 401


def test_token_desconhecido_responde_401():
    with patch.object(database.db, "get_device_by_token_hash", return_value=None), \
         patch.object(database.db, "registrar_leitura") as gravar:
        resp = _post({"leituras": [_LEITURA]})
    assert resp.status_code == 401
    gravar.assert_not_called()


# --- envelope ----------------------------------------------------------------

@pytest.mark.parametrize("corpo", [
    {},
    {"leituras": None},
    {"leituras": "x"},
    {"leituras": {"0": _LEITURA}},
    {"leituras": []},
])
def test_envelope_malformado_e_400(corpo):
    with _com_device(), patch.object(database.db, "registrar_leitura") as gravar:
        resp = _post(corpo)
    assert resp.status_code == 400
    gravar.assert_not_called()


def test_corpo_que_nao_e_json_e_400():
    with _com_device():
        resp = _client().post("/api/data/lote", data="nao-e-json",
                              content_type="application/json", headers=_AUTH)
    assert resp.status_code == 400


def test_lote_acima_do_teto_e_413_e_nada_e_gravado():
    corpo = {"leituras": [_LEITURA] * (lote.MAX_LEITURAS_POR_LOTE + 1)}
    with _com_device(), patch.object(database.db, "registrar_leitura") as gravar:
        resp = _post(corpo)
    assert resp.status_code == 413
    gravar.assert_not_called()


def test_lote_no_teto_e_aceito():
    n = lote.MAX_LEITURAS_POR_LOTE
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value=1):
        resp = _post({"leituras": [_LEITURA] * n})
    assert resp.status_code == 200
    assert resp.get_json()["aceitas"] == list(range(n))


# --- a promessa da resposta -------------------------------------------------

def test_tudo_valido_tudo_aceito_e_uma_gravacao_por_leitura():
    with _com_device(), \
         patch.object(database.db, "registrar_leitura", return_value=1) as gravar:
        resp = _post({"leituras": [_LEITURA] * 3})
    assert resp.status_code == 200
    assert resp.get_json() == {"aceitas": [0, 1, 2], "rejeitadas": [], "pendentes": []}
    assert gravar.call_count == 3


def test_invalida_e_rejeitada_com_indice_e_motivo_e_as_outras_entram():
    with _com_device(), \
         patch.object(database.db, "registrar_leitura", return_value=1) as gravar:
        resp = _post({"leituras": [_LEITURA, _INVALIDA, "nem-objeto", _LEITURA]})
    corpo = resp.get_json()
    assert resp.status_code == 200
    assert corpo["aceitas"] == [0, 3]
    assert [r["indice"] for r in corpo["rejeitadas"]] == [1, 2]
    assert all(r["erro"] for r in corpo["rejeitadas"])
    assert "incoerente" in corpo["rejeitadas"][0]["erro"]
    assert corpo["pendentes"] == []
    assert gravar.call_count == 2          # a inválida nunca chega ao banco
    assert _particao_completa(corpo, 4)


def test_tudo_rejeitado_e_200_porque_reenviar_nao_adianta():
    with _com_device(), patch.object(database.db, "registrar_leitura") as gravar:
        resp = _post({"leituras": [_INVALIDA, _INVALIDA]})
    assert resp.status_code == 200
    assert resp.get_json()["aceitas"] == []
    assert len(resp.get_json()["rejeitadas"]) == 2
    gravar.assert_not_called()


def test_banco_falha_no_meio_o_resto_fica_pendente_e_ele_para_de_tentar():
    # Grava as duas primeiras, falha na terceira: 2..4 pendentes, e a 4ª e a 5ª
    # nem são tentadas.
    with _com_device(), \
         patch.object(database.db, "registrar_leitura",
                      side_effect=[1, 1, None, 1, 1]) as gravar:
        resp = _post({"leituras": [_LEITURA] * 5})
    corpo = resp.get_json()
    assert resp.status_code == 200
    assert corpo["aceitas"] == [0, 1]
    assert corpo["pendentes"] == [2, 3, 4]
    assert gravar.call_count == 3
    assert _particao_completa(corpo, 5)


def test_banco_fora_desde_a_primeira_e_503_nao_200():
    # FIX-02 no lote inteiro: um 200 com tudo pendente pareceria sucesso.
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value=None):
        resp = _post({"leituras": [_LEITURA] * 3})
    assert resp.status_code == 503
    assert resp.get_json()["pendentes"] == [0, 1, 2]
    assert resp.get_json()["aceitas"] == []


def test_estouro_do_orcamento_de_tempo_devolve_o_resto_como_pendente(capsys):
    # O relógio pula além do orçamento depois da segunda leitura.
    instantes = iter([0.0, 0.0, 1.0, lote.ORCAMENTO_DE_TEMPO_S + 1.0, 8.0])
    with _com_device(), \
         patch.object(database.db, "registrar_leitura", return_value=1) as gravar, \
         patch("routes.time.monotonic", side_effect=lambda: next(instantes)):
        resp = _post({"leituras": [_LEITURA] * 5})
    corpo = resp.get_json()
    assert resp.status_code == 200
    assert corpo["aceitas"] == [0, 1]
    assert corpo["pendentes"] == [2, 3, 4]
    assert gravar.call_count == 2

    assert "entradas=5 aceitas=2 rejeitadas=0 pendentes=3 orcamento_atingido=1" in capsys.readouterr().out


def test_excecao_numa_leitura_deixa_ela_e_as_seguintes_pendentes():
    # Uma exceção inesperada não pode derrubar o lote: as já gravadas sumiriam
    # da resposta e o dispositivo as reenviaria em duplicata.
    #
    # ✏️ API-04 (01/11): até aqui este teste exigia a leitura com exceção em
    # `rejeitadas` -- e rejeitada o firmware DESCARTA. Exceção é bug do
    # servidor, não leitura ruim: ela e as seguintes ficam pendentes, como no
    # 503, e o dispositivo reenvia depois da correção. O que o teste protegia
    # continua: o lote não cai e a gravada antes aparece em `aceitas`.
    with _com_device(), \
         patch.object(database.db, "registrar_leitura",
                      side_effect=[1, RuntimeError("boom"), 1]):
        resp = _post({"leituras": [_LEITURA] * 3})
    corpo = resp.get_json()
    assert resp.status_code == 200
    assert corpo["aceitas"] == [0]
    assert corpo["pendentes"] == [1, 2]
    assert corpo["rejeitadas"] == []
    assert "boom" not in resp.get_data(as_text=True)


def test_a_mesma_regra_do_api_data_vale_no_lote():
    # Uma leitura não pode ser válida num caminho e inválida no outro: as duas
    # rotas usam o mesmo `_gravar_leitura`.
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value=1):
        unica = _client().post("/api/data", json=_INVALIDA, headers=_AUTH)
        emlote = _post({"leituras": [_INVALIDA]})
    assert unica.status_code == 400
    assert emlote.get_json()["rejeitadas"][0]["erro"] == unica.get_json()["error"]


def test_o_token_vai_ao_banco_e_nenhum_user_id_no_payload():
    with _com_device(), \
         patch.object(database.db, "registrar_leitura", return_value=1) as gravar:
        _post({"leituras": [dict(_LEITURA, user_id="de-outra-pessoa")]})
    token_hash, payload = gravar.call_args[0]
    assert token_hash
    assert "user_id" not in payload


@pytest.mark.parametrize("sensor", ["MPU6050", "MPU6500", "desconhecido"])
def test_o_chip_do_envelope_e_gravado_em_cada_leitura(sensor):
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value=7) as gravar:
        resp = _post({"sensor": sensor, "leituras": [dict(_LEITURA, sensor="outro"), _LEITURA]})
    assert resp.status_code == 200
    assert resp.get_json()["aceitas"] == [0, 1]
    assert [chamada.args[1].get("sensor") for chamada in gravar.call_args_list] == [sensor, sensor]


@pytest.mark.parametrize("sensor", ["mpu6050", "", None, [], {}, 6050, True])
def test_chip_invalido_recusa_o_lote_inteiro_sem_gravar(sensor):
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value=7) as gravar:
        resp = _post({"sensor": sensor, "leituras": [_LEITURA, _LEITURA]})
    assert resp.status_code == 400
    assert "sensor" in resp.get_json()["error"]
    gravar.assert_not_called()


# --- caminho por sessão (celular) ------------------------------------------

def _com_sessao(device):
    return (
        patch.object(database.db, "validar_token_de_usuario", return_value="user-ana"),
        patch.object(database.db, "cliente_do_usuario", return_value=MagicMock()),
        patch.object(dispositivos, "buscar_do_dono", return_value=device),
    )


_SESSAO = {"Authorization": "Bearer jwt-da-ana"}


@pytest.mark.parametrize("vigente, extra, erro", [
    (False, {}, "consentimento_microfone_pendente"),
    (True, {"niveis_20ms": [-60, -65]}, "respiracao_acustica_invalida"),
    (True, {}, None),
])
def test_ingestao_acustica_so_aceita_resumo_com_consentimento_vigente(vigente, extra, erro):
    aceite = "51dbeb90-571f-4485-a838-a9fdb925036d"
    som = {"aceite": aceite, "estado": "detectada", "rpm": 12, "fonte": "VOICE_RECOGNITION", **extra}
    a, b, c = _com_sessao({"id": "dev-ana", "tipo": "celular"})
    movimento = dict(_LEITURA, ts="2026-01-01T01:00:00Z", epoca_s=30, metodo="pico-da-magnitude", amostras=600)
    with a, b, c, patch("microfone.recibo_vigente", return_value={"aceite": aceite} if vigente else None), patch.object(
        database.db, "registrar_leitura_da_sessao", return_value=7,
    ) as gravar:
        resp = _post({"device_id": "dev-ana", "leituras": [dict(movimento, respiracao_acustica=som)]},
                     headers=_SESSAO)
    assert resp.status_code == 200
    if erro:
        assert resp.get_json()["rejeitadas"] == [{"indice": 0, "erro": erro}]
        gravar.assert_not_called()
    else:
        assert resp.get_json()["aceitas"] == [0]
        assert gravar.call_args.args[2]["respiracao_acustica"] == som


def test_sessao_com_dispositivo_proprio_grava_o_lote():
    a, b, c = _com_sessao({"id": "dev-ana"})
    with a, b, c, patch.object(database.db, "registrar_leitura_da_sessao",
                               return_value=7) as gravar:
        resp = _post({"device_id": "dev-ana", "leituras": [_LEITURA] * 2},
                     headers=_SESSAO)
    assert resp.status_code == 200
    assert resp.get_json()["aceitas"] == [0, 1]
    jwt, device_id, _ = gravar.call_args[0]
    assert (jwt, device_id) == ("jwt-da-ana", "dev-ana")
    assert all(chamada.args[2].get("sensor") is None for chamada in gravar.call_args_list)


def test_sessao_ignora_o_chip_mesmo_quando_informado():
    a, b, c = _com_sessao({"id": "dev-ana"})
    with a, b, c, patch.object(database.db, "registrar_leitura_da_sessao",
                               return_value=7) as gravar:
        resp = _post({"device_id": "dev-ana", "sensor": "MPU6500", "leituras": [_LEITURA]},
                     headers=_SESSAO)
    assert resp.status_code == 200
    assert gravar.call_args.args[2].get("sensor") is None


def test_sessao_nao_grava_no_dispositivo_de_outro():
    a, b, c = _com_sessao(None)
    with a, b, c, patch.object(database.db, "registrar_leitura_da_sessao") as gravar:
        resp = _post({"device_id": "dev-bruno", "leituras": [_LEITURA]},
                     headers=_SESSAO)
    assert resp.status_code == 404
    gravar.assert_not_called()


# --- o módulo puro -----------------------------------------------------------

def test_status_da_resposta():
    assert lote.status_da_resposta({"aceitas": [], "rejeitadas": [], "pendentes": [0]}) == 503
    assert lote.status_da_resposta({"aceitas": [0], "rejeitadas": [], "pendentes": [1]}) == 200
    assert lote.status_da_resposta({"aceitas": [], "rejeitadas": [{"indice": 0}],
                                    "pendentes": []}) == 200


# --- APP-10: um cliente por requisição, não por leitura ----------------------
#
# Até 10/11 `registrar_leitura_da_sessao` montava um cliente Supabase a cada
# leitura: uma conexão nova por leitura, ~0,5 s cada na produção, e de um lote
# de 60 só 13 cabiam nos 6 s. Aqui o `create_client` é o falso; nada abaixo dele
# é mockado, para que a contagem seja a de verdade.

def _com_supabase_falso():
    """`create_client` falso que devolve um cliente novo a cada chamada."""
    def fabrica(url, chave):
        cliente = MagicMock(name="cliente")
        cliente.rpc.return_value.execute.return_value.data = "id-da-linha"
        return cliente
    return (
        patch.object(database, "create_client", side_effect=fabrica),
        patch.object(database.db, "url", "https://exemplo.supabase.co"),
        patch.object(database.db, "anon_key", "anon"),
        patch.object(database.db, "validar_token_de_usuario", return_value="user-ana"),
    )


def test_lote_de_60_pela_sessao_monta_o_cliente_uma_vez():
    criar, url, anon, validar = _com_supabase_falso()
    with criar as create_client, url, anon, validar,          patch.object(dispositivos, "buscar_do_dono", return_value={"id": "dev-ana"}) as buscar:
        resp = _post({"device_id": "dev-ana", "leituras": [_LEITURA] * 60}, headers=_SESSAO)
    assert resp.status_code == 200
    assert resp.get_json()["aceitas"] == list(range(60))
    assert create_client.call_count == 1, (
        f"{create_client.call_count} clientes montados para um lote de 60: "
        "a gravacao voltou a abrir uma conexao por leitura (APP-10)")
    # E é o MESMO cliente que conferiu o dispositivo: as 60 gravações foram nele.
    cliente = buscar.call_args[0][0]
    assert cliente.rpc.call_count == 60


def test_leitura_unica_pela_sessao_tambem_monta_um_cliente_so():
    criar, url, anon, validar = _com_supabase_falso()
    with criar as create_client, url, anon, validar,          patch.object(dispositivos, "buscar_do_dono", return_value={"id": "dev-ana"}):
        resp = _client().post("/api/data", json=dict(_LEITURA, device_id="dev-ana"),
                              headers=_SESSAO)
    assert resp.status_code == 201
    assert create_client.call_count == 1


def test_sem_cliente_da_rota_o_metodo_monta_o_proprio():
    """Quem chama `registrar_leitura_da_sessao` sem cliente continua servido."""
    criar, url, anon, _ = _com_supabase_falso()
    with criar as create_client, url, anon:
        assert database.db.registrar_leitura_da_sessao("jwt", "dev", {"a": 1}) == "id-da-linha"
    assert create_client.call_count == 1


def test_o_cliente_de_uma_requisicao_nao_passa_para_a_seguinte():
    """Dois pedidos, dois clientes: nenhum fica guardado com o jwt de alguém."""
    criar, url, anon, validar = _com_supabase_falso()
    with criar as create_client, url, anon, validar,          patch.object(dispositivos, "buscar_do_dono", return_value={"id": "dev-ana"}):
        _post({"device_id": "dev-ana", "leituras": [_LEITURA] * 3}, headers=_SESSAO)
        _post({"device_id": "dev-ana", "leituras": [_LEITURA] * 3}, headers=_SESSAO)
    assert create_client.call_count == 2

@pytest.mark.parametrize("prefixo", [0, 1], ids=["pausado", "pausa-no-meio"])
def test_pausa_rejeita_o_sufixo_e_retomada_grava_so_as_proximas(prefixo):
    gravadas = []
    tentativas = []
    epocas = [dict(_LEITURA, t=t) for t in (30, 31, 32, 33)]
    pausado = True

    def gravar(_token, leitura):
        tentativas.append(leitura["temp"])
        if pausado and len(gravadas) == prefixo:
            return "aparelho_pausado"
        gravadas.append(leitura["temp"])
        return "id"

    with _com_device(), patch.object(database.db, "registrar_leitura", side_effect=gravar):
        resp = _post({"leituras": epocas[:3]})
        assert resp.status_code == 200
        assert resp.get_json() == {
            "aceitas": list(range(prefixo)),
            "rejeitadas": [
                {"indice": i, "erro": "aparelho_pausado"} for i in range(prefixo, 3)
            ],
            "pendentes": [],
        }
        assert tentativas == [30, 31, 32][:prefixo + 1]
        pausado = False
        retomada = _post({"leituras": epocas[3:]})
        assert retomada.status_code == 200
        assert retomada.get_json() == {"aceitas": [0], "rejeitadas": [], "pendentes": []}

    assert gravadas == [30, 31, 32][:prefixo] + [33]


def test_avulso_pausado_responde_409_com_codigo():
    with _com_device(), patch.object(database.db, "registrar_leitura", return_value="aparelho_pausado"):
        resp = _client().post("/api/data", json=_LEITURA, headers=_AUTH)
    assert resp.status_code == 409
    assert resp.get_json() == {"error": "aparelho_pausado"}


def test_revogado_continua_401_sem_chegar_ao_descarte():
    with patch.object(database.db, "get_device_by_token_hash", return_value=None), \
         patch.object(database.db, "registrar_leitura", return_value="aparelho_pausado") as registrar:
        resp = _post({"leituras": [_LEITURA]})
    assert resp.status_code == 401
    registrar.assert_not_called()

@pytest.mark.parametrize("por_token", [False, True])
def test_rpc_traduz_apenas_o_erro_de_pausa(por_token):
    from postgrest.exceptions import APIError

    cliente = MagicMock()
    chamada = cliente.rpc.return_value.execute
    def gravar():
        if por_token:
            with patch.object(database.db, "cliente_de_ingestao", return_value=cliente):
                return database.db.registrar_leitura("hash", {})
        return database.db.registrar_leitura_da_sessao("jwt", "id", {}, cliente=cliente)

    chamada.side_effect = APIError({"code": "PT409", "message": "aparelho_pausado"})
    assert gravar() == "aparelho_pausado"
    chamada.side_effect = APIError({"code": "PT409", "message": "outro_erro"})
    assert gravar() is None

@pytest.mark.parametrize("caminho", ["token", "sessao"])
def test_log_do_lote_contem_somente_metricas_agregadas(caminho, capsys):
    from contextlib import ExitStack

    device = dict(_DEVICE, id="id-privado", user_id="dono-privado")
    with ExitStack() as stack:
        if caminho == "token":
            stack.enter_context(patch.object(database.db, "get_device_by_token_hash", return_value=device))
            metodo, headers = "registrar_leitura", _AUTH
        else:
            for contexto in _com_sessao(device):
                stack.enter_context(contexto)
            metodo, headers = "registrar_leitura_da_sessao", _SESSAO
        stack.enter_context(patch.object(database.db, metodo, return_value=1))
        stack.enter_context(patch("routes.time.monotonic", side_effect=[10, 10, 10.2, 10.3, 10.4]))
        stack.enter_context(patch("routes.time.perf_counter", side_effect=[20, 20.1, 20.2, 20.4]))
        resp = _post({"device_id": device["id"], "leituras": [_LEITURA, _INVALIDA, _LEITURA]}, headers)

    assert resp.status_code == 200
    assert capsys.readouterr().out.splitlines() == [
        f"api06_lote caminho={caminho} duracao_ms=400.000 rpc_ms=300.000 chamadas_rpc=2 "
        "entradas=3 aceitas=2 rejeitadas=1 pendentes=0 orcamento_atingido=0"
    ]
