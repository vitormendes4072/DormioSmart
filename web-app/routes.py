import logging
import time
from datetime import datetime, timezone

from flask import g, jsonify, request
from werkzeug.exceptions import HTTPException

import consentimento
import dispositivos
import features_noite
import inferencia
import lista_de_espera
import lote
import perfil
import trecho
from auth import extrair_bearer, require_auth
from database import INDISPONIVEL, TrechoDivergente, db
from consulta import ler_parametros, validar_instante, validar_uuid
import microfone
from ingestao import CAMINHO_SESSAO, CAMINHO_TOKEN, extrair_device_id, identificar_caminho
from device_auth import extrair_token, gerar_token, hash_token
from validacao import colunas_de_features, validar_captacao, validar_leitura, validar_sensor_do_lote

logger = logging.getLogger(__name__)


def _resposta_de_falha(e, rota):
    """Exceção que escapou de uma rota de ingestão (API-04).

    Erro HTTP do próprio Flask (JSON malformado, `Content-Type` errado) é
    culpa do pedido e mantém o código dele (400, 415). Qualquer outra é bug
    do servidor: 500, com o detalhe só no log. Até 01/11 as duas viravam
    400 com `str(e)` no corpo, e o firmware descartava uma leitura válida
    por causa de um defeito nosso -- além de expor o texto interno.
    """
    if isinstance(e, HTTPException):
        return jsonify({"error": e.name.lower()}), e.code
    logger.exception("erro interno em %s", rota)
    return jsonify({"error": "erro interno"}), 500

# Versao do contrato que este backend implementa (docs/DATA-CONTRACT.md).
#
# 2.5.0 acrescentou `f`/`g`/`fs` -- o vetor de caracteristicas por epoca
# (DATA-07a) -- e esta declaracao subiu junto. Isso NAO significa que a
# ingestao processe esses campos: significa que ela e conforme a 2.5.0, e ela
# e, porque os tres sao OPCIONAIS e nada obrigatorio mudou. Um payload sem eles
# continua sendo o payload correto, e e o unico que existe hoje.
#
# O que ainda falta e o DATA-07b: aceitar, validar e persistir o vetor. Ate la
# `f` cai na validacao como campo desconhecido, que e o comportamento desejado
# -- aceita-lo sem ter coluna para grava-lo descartaria o dado em silencio.
#
# 2.5.1 (30/09, DATA-07c) e PATCH e nao mexeu em formato nenhum: acrescentou a
# secao 2.6 dois fatos medidos -- epoca incompleta nao tem paridade entre
# implementacoes, e o `‖g‖ = 1 ± 1e−3` e coerencia de um lado, nao orcamento de
# discordancia. Nada de campo, faixa ou obrigatoriedade muda, entao a ingestao
# continua conforme sem alterar uma linha de codigo.
#
# A declaracao, porem, FICOU ATRAS por duas semanas: o documento subiu em
# 2026-09-30 e esta constante nao. O `test_informa_a_versao_do_contrato_de_dados`
# acusou na primeira vez que a suite do backend rodou depois disso (16/10) --
# a suite nao era executada desde 10/09. A deteccao funcionou; o intervalo entre
# o bug e a deteccao e que foi de duas semanas, e e por isso que o backend
# tambem precisa rodar em cada push, nao so quando alguem lembra.
#
# 2.6.0 (30/10, API-03) e MINOR: `POST /api/data/lote`, rota nova e opcional.
# Nada do `/api/data` mudou; um firmware que nunca use o lote continua conforme.
#
# 2.7.0 (30/10, DATA-07b) e MINOR: `f`/`g`/`fs` validados e gravados, e
# `GET /api/features`. Payload sem `f` continua sendo o payload correto.
#
# 2.8.0 (08/11, ML-INF) e MINOR: `GET /api/inferencia`, rota nova de leitura.
# Nada da ingestao mudou.
#
# 2.9.0 (11/11, CAL-03) e MINOR: `gn` e `cal`, opcionais, junto do vetor -- a
# norma da gravidade media e a marca de calibracao. Payload sem eles continua
# sendo o payload correto (app antigo, travesseiro).
#
# 2.10.0 (13/11, DATA-14) e MINOR: `t` declarado por tipo de aparelho (chip no
# travesseiro, bateria no celular) e ausente quando nao lido. Nada da ingestao
# mudou: o `t` ja era opcional e a faixa e a mesma.
#
# 2.12.0 (23/11, CAL-03 etapa 3) e MINOR: `GET /api/features` devolve, por
# epoca, `g`, `g_norma`, `calibrada` e `temp`, que ja estavam gravados. Campos
# novos na resposta; a ingestao nao muda.
# 2.13.0 (DATA-18): o lote aceita o chip do travesseiro e o histórico o devolve por leitura.
CONTRATO_DE_DADOS = "2.14.0"

# Frase exigida no corpo de `DELETE /api/me` (SEC-07). Em portugues e em
# maiusculas de proposito: tem de ser digitada, e nao pode ser o resultado de
# um retry automatico ou de um clique duplo.
CONFIRMACAO_EXCLUSAO = "APAGAR MINHA CONTA"

def init_routes(app):
    """Rotas da API.

    O Flask serve APENAS `/api/*` e `/health` (UI-09). As páginas são do SPA
    React, entregues como arquivos estáticos — ver `vercel.json` e
    `docs/DEPLOY.md`. As antigas rotas Jinja `/` e `/dashboard` foram
    removidas: desde o UI-08 elas eram inalcançáveis em produção, mas ainda
    respondiam em execução local, mostrando uma interface obsoleta que não
    existe mais no produto.
    """
    @app.route('/health')
    def health():
        """Health check (WEB-04).

        200 quando o app responde E o banco esta alcancavel; 503 quando o app
        esta de pe mas o banco nao — a distincao importa para um monitor de
        uptime saber se o problema e a aplicacao ou a fonte de dados.

        Sem autenticacao de proposito: um health check que exige credencial e
        inutil para monitoramento externo. Por isso a resposta nao revela nada
        alem de "ok"/"indisponivel" — nunca URL, chave ou erro de driver.

        `modelo` (ML-INF) diz se o JSON do modelo foi empacotado e passou no
        contrato. Nao muda o codigo de status: a ingestao nao depende dele, e
        um 503 por causa do modelo esconderia que o banco esta bem.
        """
        banco_ok, motivo = db.verificar_conexao()
        modelo = inferencia.modelo_carregado()
        corpo = {
            "status": "ok" if banco_ok else "degradado",
            "banco": "ok" if banco_ok else (motivo or "indisponivel"),
            "contrato_de_dados": CONTRATO_DE_DADOS,
            "modelo": modelo["versao"] if modelo else "indisponivel",
        }
        return jsonify(corpo), (200 if banco_ok else 503)

    @app.route('/api/sleep-history')
    @require_auth
    def get_history():
        """Leituras do usuário autenticado (AUTH-03, DASH-05, DASH-06).

        A consulta usa o JWT de quem pediu, então o RLS aplica a política por
        dono no banco. Uma consulta vazia devolve []; falha de infraestrutura
        devolve 503 (API-08).

        Aceita recorte opcional por `device`, janela `desde`/`ate` e `limite`.
        Sem parâmetro nenhum o comportamento é o de antes: as 20 leituras mais
        recentes de todos os dispositivos do usuário. A exportação percorre
        o histórico com o par `cursor_tempo` e `cursor_id` da última leitura.

        Parâmetro malformado responde **400**, e não lista vazia: um uuid
        digitado errado que devolvesse `[]` faria o usuário concluir que o
        dispositivo não mandou nada. Ver a nota em `consulta.py`.
        """
        parametros, erro = ler_parametros(request.args)
        if erro:
            return jsonify({"error": erro}), 400

        instante = request.args.get("cursor_tempo")
        identificador = request.args.get("cursor_id")
        extras = {}
        if instante is not None or identificador is not None:
            tempo_valido = validar_instante(instante)
            id_valido = validar_uuid(identificador)
            if not tempo_valido or not id_valido or datetime.fromisoformat(tempo_valido).utcoffset() is None:
                return jsonify({"error": "cursor invalido"}), 400
            extras["cursor"] = (tempo_valido, id_valido)
        leituras = db.get_leituras_do_usuario(
            g.jwt, g.usuario_id, device_id=parametros["device_id"],
            desde=parametros["desde"], ate=parametros["ate"],
            limite=parametros["limite"], **extras,
        )
        if leituras is None:
            return jsonify({"error": "Não foi possível carregar as leituras."}), 503
        return jsonify(leituras)

    #: A janela de `/api/features`. Uma noite cabe com folga; acima disso, a
    #: `inclinacao_rel` passaria a ser contra a postura típica de dias.
    JANELA_MAXIMA_DE_FEATURES_H = 24

    def _janela_de_features():
        """`(device_id, desde, ate, None)` ou `(None, None, None, resposta 400)`.

        Comum a `/api/features` e `/api/inferencia`: as duas calculam sobre a
        janela pedida, então as duas exigem a janela inteira e com fuso.
        """
        parametros, erro = ler_parametros(request.args)
        if erro:
            return None, None, None, (jsonify({"error": erro}), 400)
        faltando = [n for n, k in (("device", "device_id"), ("desde", "desde"), ("ate", "ate"))
                    if not parametros[k]]
        if faltando:
            return None, None, None, (
                jsonify({"error": "parametros obrigatorios: " + ", ".join(faltando)}), 400)
        desde = features_noite.instante_do_banco(parametros["desde"])
        ate = features_noite.instante_do_banco(parametros["ate"])
        if desde.tzinfo is None or ate.tzinfo is None:
            return None, None, None, (
                jsonify({"error": "'desde' e 'ate' precisam de fuso horario"}), 400)
        if (ate - desde).total_seconds() > JANELA_MAXIMA_DE_FEATURES_H * 3600:
            return None, None, None, (
                jsonify({"error": f"janela acima de {JANELA_MAXIMA_DE_FEATURES_H} h"}), 400)
        return parametros["device_id"], desde, ate, None

    @app.route('/api/features')
    @require_auth
    def get_features():
        """As oito features por época de uma janela (DATA-07b (e)).

        `device`, `desde` e `ate` são obrigatórios: `inclinacao_rel` é medida
        contra a postura típica DA JANELA (`g_ref`), então a janela faz parte
        do resultado e não pode ficar implícita. O "conceito de noite" é do
        `ESC-01`; até lá, quem pede escolhe, e a resposta devolve o `g_ref` e a
        janela usados.
        """
        device_id, desde, ate, falha = _janela_de_features()
        if falha:
            return falha

        linhas = db.get_features_do_usuario(
            g.jwt, g.usuario_id, device_id, desde.isoformat(), ate.isoformat())
        if linhas is None:
            return jsonify({"error": "consulta indisponivel"}), 503

        epocas = [e for e in map(features_noite.epoca_da_linha, linhas) if e is not None]
        saida, g_ref = features_noite.derivar_noite(epocas)
        features_noite.com_orientacao(saida, epocas)
        return jsonify({
            "device_id": device_id,
            "desde": desde.isoformat(),
            "ate": ate.isoformat(),
            "ordem_features": list(features_noite.ORDEM_FEATURES),
            "g_ref": g_ref,
            "lacuna_maxima_s": features_noite.LACUNA_MAXIMA_S,
            "epocas": saida,
        })

    #: Vai na resposta, junto do número: o alcance do que foi validado.
    AVISO_DA_INFERENCIA = (
        "Estimativa de sono e vigilia a partir do movimento, por um modelo validado "
        "em coortes com sensor de punho e de cabeca, nao no travesseiro. "
        "Normalizada sobre a janela pedida: outra janela pode classificar a mesma "
        "epoca de outro jeito.")

    @app.route('/api/inferencia')
    @require_auth
    def get_inferencia():
        """Sono/vigília por época de uma janela (ML-INF), sem gravar nada.

        Mesma janela e mesma consulta de `/api/features`; o modelo e as regras
        estão em `inferencia.py`. `422` quando a janela não tem as épocas que a
        normalização por noite exige: a conta não é feita, e a resposta diz
        quantas havia e quantas são precisas.
        """
        device_id, desde, ate, falha = _janela_de_features()
        if falha:
            return falha
        modelo = inferencia.modelo_carregado()
        if modelo is None:
            return jsonify({"error": "modelo indisponivel"}), 503
        # LGPD-12: a estimativa de sono é o dado de saúde mais sensível do sistema.
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        recusa = _falta_consentimento(client, g.usuario_id)
        if recusa:
            return recusa

        linhas = db.get_features_do_usuario(
            g.jwt, g.usuario_id, device_id, desde.isoformat(), ate.isoformat())
        if linhas is None:
            return jsonify({"error": "consulta indisponivel"}), 503

        try:
            resultado = inferencia.inferir_janela(linhas, modelo)
        except inferencia.AbaixoDoPiso as e:
            return jsonify({
                "error": "epocas insuficientes na janela",
                "epocas_validas": e.validas,
                "minimo": e.minimo,
            }), 422
        return jsonify({
            "device_id": device_id,
            "desde": desde.isoformat(),
            "ate": ate.isoformat(),
            "modelo": {
                "versao": modelo["versao"],
                "configuracao": modelo["configuracao"],
                "limiar": modelo["limiar"],
                "treino": {k: modelo["treino"][k] for k in ("dataset", "braco", "n_participantes")},
            },
            "normalizacao": "janela pedida",
            "classes": {"0": "vigilia", "1": "sono"},
            "aviso": AVISO_DA_INFERENCIA,
            **resultado,
        })

    # --- Dispositivos do usuário (AUTH-05) ---
    #
    # Todas usam o cliente montado com o JWT de quem pediu: o RLS decide a
    # posse. O `user_id` vem sempre de `g.usuario_id`, nunca do corpo ou da URL.

    def _cliente_do_usuario():
        """Cliente com o JWT da requisição, ou None se indisponível."""
        return db.cliente_do_usuario(g.jwt)

    def _falta_consentimento(client, usuario_id):
        """A resposta de recusa quando falta o consentimento vigente (LGPD-12), ou None.

        O banco já recusa a gravação e o pareamento sem ele (migração 017); responder
        403 aqui, com o motivo, é o que faz o app pedir o consentimento em vez de
        tratar a recusa como servidor fora do ar e reenviar para sempre.
        """
        situacao = consentimento.estado(client, usuario_id)
        if situacao is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        if not situacao:
            return jsonify({"error": consentimento.PENDENTE,
                            "versao_vigente": consentimento.VERSAO}), 403
        return None

    @app.route('/api/me/consentimento', methods=['POST'])
    @require_auth
    def consentir():
        """O consentimento específico e destacado para dado de saúde (LGPD-12).

        O corpo diz QUAL versão do texto o titular leu. Versão diferente da vigente
        responde 409, com a vigente: a tela que mostrou um texto antigo não pode
        registrar consentimento para o texto novo. A data é a do banco.
        """
        versao = (request.get_json(silent=True) or {}).get("versao")
        if versao != consentimento.VERSAO:
            return jsonify({"error": "versao do texto desatualizada",
                            "versao_vigente": consentimento.VERSAO}), 409
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        recibo = consentimento.registrar(client, versao)
        if not recibo:
            return jsonify({"error": "consentimento nao registrado (fonte indisponivel)"}), 503
        return jsonify(recibo), 200

    @app.route('/api/me/consentimento-microfone', methods=['GET', 'POST', 'DELETE'])
    @require_auth
    def consentimento_microfone():
        client = _cliente_do_usuario()
        indisponivel = {"error": "fonte de dados indisponivel"}
        if client is None:
            return jsonify(indisponivel), 503
        try:
            if request.method == "GET":
                falta = _falta_consentimento(client, g.usuario_id)
                if falta:
                    return falta
                recibo = microfone.recibo_vigente(client, g.usuario_id)
                resposta = jsonify({"consentimento": recibo, "titular": g.usuario_id})
                resposta.headers["Cache-Control"] = "no-store"
                return resposta
            corpo = request.get_json(silent=True)
            if not isinstance(corpo, dict):
                return jsonify({"error": "envie JSON"}), 400
            if request.method == "POST":
                falta = _falta_consentimento(client, g.usuario_id)
                if falta:
                    return falta
                if corpo.get("versao") != microfone.VERSAO:
                    return jsonify({"versao_vigente": microfone.VERSAO}), 409
                client.rpc("consentir_microfone", {"p_versao": microfone.VERSAO}).execute()
                return jsonify({"consentimento": microfone.recibo_vigente(client, g.usuario_id)})
            if type(corpo.get("apagar")) is not bool:
                return jsonify({"error": "informe se quer apagar as medidas"}), 400
            resposta = client.rpc("revogar_microfone", {"p_apagar": corpo["apagar"]}).execute()
            return jsonify({"apagadas": resposta.data})
        except Exception:
            logger.warning("Falha na operacao de consentimento do microfone.")
            return jsonify(indisponivel), 503

    @app.route('/api/lista-de-espera', methods=['POST'])
    def inscrever_na_lista_de_espera():
        """A lista de espera do lançamento (UI-14). Pública: quem se inscreve não tem conta.

        A resposta de sucesso é a MESMA para e-mail novo, e-mail repetido e pedido que caiu no
        campo-isca: nenhuma delas pode servir para descobrir quem está na lista, nem para o
        robô saber que foi barrado. O teto por hora é do banco (022) e volta como 429.
        """
        if (request.content_length or 0) > lista_de_espera.CORPO_MAX:
            return jsonify({"error": "pedido grande demais"}), 413
        if not request.is_json:
            return jsonify({"error": "envie JSON"}), 415
        corpo = request.get_json(silent=True)
        recebido = {"status": "inscrito"}
        if lista_de_espera.eh_isca(corpo):
            logger.info("lista de espera: pedido com o campo-isca preenchido, descartado")
            return jsonify(recebido), 200
        try:
            email, nome = lista_de_espera.validar(corpo)
        except lista_de_espera.VersaoDesatualizada:
            return jsonify({"error": "versao do texto desatualizada",
                            "versao_vigente": lista_de_espera.VERSAO}), 409
        except lista_de_espera.PedidoInvalido as e:
            return jsonify({"error": str(e), "campo": e.campo}), 400
        resultado = db.inscrever_na_lista_de_espera(email, nome, lista_de_espera.VERSAO)
        if resultado == "lista_cheia":
            resposta = jsonify({"error": "muitas inscricoes agora; tente de novo daqui a pouco"})
            resposta.headers["Retry-After"] = "600"
            return resposta, 429
        if resultado != "inscrito":
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        return jsonify(recebido), 200

    @app.route('/api/devices')
    @require_auth
    def listar_devices():
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        lista = dispositivos.listar(client, g.usuario_id)
        if lista is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        return jsonify(lista)

    @app.route('/api/devices', methods=['POST'])
    @require_auth
    def criar_device():
        corpo = request.get_json(silent=True) or {}
        nome, erro = dispositivos.validar_nome(corpo.get("nome"))
        if erro:
            return jsonify({"error": erro}), 400

        # Ausente vira 'travesseiro': todo dispositivo que existia antes do
        # DATA-05 e um ESP32, e cliente antigo continua funcionando.
        tipo, erro = dispositivos.validar_tipo(corpo.get("tipo"))
        if erro:
            return jsonify({"error": erro}), 400

        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        recusa = _falta_consentimento(client, g.usuario_id)
        if recusa:
            return recusa

        token = gerar_token()
        device = dispositivos.criar(client, nome, hash_token(token), tipo)
        if device is None:
            return jsonify({"error": "nao foi possivel parear o dispositivo"}), 503

        # ÚNICA vez que o token em claro sai daqui. Não é recuperável depois:
        # o banco só tem o hash.
        return jsonify({"device": device, "token": token}), 201

    @app.route('/api/devices/celular', methods=['POST'])
    @require_auth
    def device_do_celular():
        """Devolve o dispositivo `celular` do usuário, criando se não houver.

        É o pareamento automático do APP-08. Sem isto, quem quer usar o
        próprio aparelho precisa parear à mão e colar um token de 43
        caracteres — fluxo de desenvolvedor, não de usuário.

        **Reaproveita em vez de criar.** Uma chamada por sessão de coleta,
        criando toda vez, encheria a conta de dispositivos órfãos e tornaria
        o painel inútil. Create-or-get.

        **Não devolve token, e isso é o ponto.** O aparelho vai enviar
        autenticado por sessão (ver `ingestao.py`), então nenhuma credencial
        de escrita precisa existir no navegador.

        O `token_hash` da linha é gerado e o valor em claro é **descartado**:
        a credencial é obrigatória e única no esquema (agora em
        `device_tokens`, SEC-08), e um segredo que ninguém conhece é mais
        seguro do que abrir exceção de nulo para esta classe de dispositivo. O
        caminho por token simplesmente não é utilizável neste registro — o que
        é exatamente o desejado.
        """
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        recusa = _falta_consentimento(client, g.usuario_id)
        if recusa:
            return recusa

        # APP-19: o app (desde a 1.1.4) manda a propria versao; o site, nao.
        # Fora do formato, e ignorada: a versao nao pode travar o envio da noite.
        corpo = request.get_json(silent=True)
        versao = dispositivos.validar_versao_app(
            corpo.get("versao_app") if isinstance(corpo, dict) else None)

        modelo = dispositivos.validar_modelo(corpo.get("modelo") if isinstance(corpo, dict) else None)
        device = dispositivos.primeiro_do_tipo(client, g.usuario_id, "celular")
        status = 200
        if device is None:
            device = dispositivos.criar(
                client, modelo or dispositivos.NOME_CELULAR, hash_token(gerar_token()), "celular",
            )
            if device is None:
                return jsonify({"error": "nao foi possivel preparar o dispositivo"}), 503
            status = 201
        elif modelo and device.get("nome") == dispositivos.NOME_CELULAR:
            atualizado = dispositivos.registrar_modelo(client, g.usuario_id, device["id"], modelo)
            if atualizado:
                device = atualizado
        if versao:
            dispositivos.registrar_versao(
                client, g.usuario_id, device["id"], versao, datetime.now(timezone.utc).isoformat())
        return jsonify(device), status

    @app.route('/api/devices/<device_id>', methods=['PATCH'])
    @require_auth
    def renomear_device(device_id):
        corpo = request.get_json(silent=True) or {}
        if "nome" not in corpo:
            return jsonify({"error": "campo nome ausente"}), 400

        nome, erro = dispositivos.validar_nome(corpo.get("nome"))
        if erro:
            return jsonify({"error": erro}), 400

        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        device = dispositivos.renomear(client, g.usuario_id, device_id, nome)
        if device is None:
            # Inexistente e "de outra pessoa" respondem igual: distinguir
            # permitiria descobrir ids de dispositivos alheios.
            return jsonify({"error": "dispositivo nao encontrado"}), 404
        return jsonify(device)

    @app.route('/api/devices/<device_id>/recebimento', methods=['PUT'])
    @require_auth
    def alterar_recebimento(device_id):
        corpo = request.get_json(silent=True)
        if not isinstance(corpo, dict) or type(corpo.get("receber_leituras")) is not bool:
            return jsonify({"error": "receber_leituras deve ser booleano"}), 400
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        try:
            device = dispositivos.alterar_recebimento(client, g.usuario_id, device_id, corpo["receber_leituras"])
        except Exception as e:
            return _resposta_de_falha(e, "/api/devices/recebimento")
        if device is None:
            return jsonify({"error": "dispositivo nao encontrado"}), 404
        return jsonify(device)

    @app.route('/api/devices/<device_id>/revogar', methods=['POST'])
    @require_auth
    def revogar_device(device_id):
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        agora = datetime.now(timezone.utc).isoformat()
        device = dispositivos.revogar(client, g.usuario_id, device_id, agora)
        if device is None:
            return jsonify({"error": "dispositivo nao encontrado"}), 404
        return jsonify(device)

    # --- Perfil do titular (PERFIL-01, LGPD art. 18, III) ---
    #
    # `public.profiles` é a FONTE DE VERDADE do nome e da idade desde o
    # `PERFIL-01`. Antes dele a tabela era escrita uma vez pelo gatilho do
    # signup e lida por nada, e o nome exibido vinha de
    # `auth.users.raw_user_meta_data` — duas cópias, nenhuma declarada
    # canônica. A decisão inteira, inclusive a parte que não é código, está em
    # `docs/DECISAO-FONTE-DO-PERFIL.md`.
    #
    # As duas rotas vão pelo CLIENTE DO USUÁRIO, nunca por papel privilegiado:
    # o RLS decide a posse no banco, e `tests/test_privilegio_minimo.py`
    # reprova se alguém trocar isso por `cliente_de_ingestao`. O e-mail NÃO
    # passa por aqui — é credencial de acesso, trocada pelo Supabase Auth com
    # confirmação por link (ver `frontend/src/lib/perfil.ts`).

    @app.route('/api/me/perfil')
    @require_auth
    def ler_meu_perfil():
        """Nome e idade do titular, de `public.profiles`.

        ⚠️ **ESTE `GET` ESCREVE, e é deliberado.** Quando não há linha para o
        usuário, a rota a cria — semeada pelo nome do metadado do cadastro — e
        devolve `perfil_criado_agora: true`.

        O motivo não é hipótese: `migrations/DIAGNOSTICO-perfil-nao-criado.sql`
        existe porque já houve usuário criado com `profiles` vazio (o gatilho
        `handle_new_user` não existia no projeto), com reparo manual por SQL.
        Enquanto a tabela era inerte, linha ausente era detalhe de esquema;
        com ela canônica, linha ausente é **nome em branco na tela de quem
        digitou o nome no cadastro**.

        A alternativa — deixar a tela cair para o metadado quando a linha falta
        — foi recusada: criaria um segundo leitor do metadado sob condição, e
        invariante com cláusula de exceção é o que apodrece primeiro. Reparar
        mantém "só `profiles` é lida" verdadeiro sem exceção.

        A operação é **idempotente**, que é a propriedade que de fato importa
        num `GET`: chamar dez vezes deixa o mesmo estado que chamar uma.
        """
        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        dados = perfil.ler(client, g.usuario_id)
        if dados is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        if dados:
            return jsonify({**dados, "perfil_criado_agora": False})

        # Linha ausente: reparo. A semente pode vir vazia (metadado sem nome,
        # ou Auth fora do ar) — e aí o perfil nasce com nome nulo. Nulo é
        # estado que a tela sabe mostrar; perfil inexistente, não.
        semente = db.nome_do_metadado(g.jwt)
        criado = perfil.gravar(client, g.usuario_id, {"nome": semente})
        if criado is None:
            # Não inventa sucesso nem devolve perfil vazio como se fosse lido:
            # o titular precisa saber que a leitura não aconteceu (FIX-02).
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        logger.warning(
            "Perfil ausente reparado na leitura. O gatilho handle_new_user "
            "pode nao existir no projeto -- ver "
            "migrations/DIAGNOSTICO-perfil-nao-criado.sql."
        )
        return jsonify({**criado, "perfil_criado_agora": True})

    @app.route('/api/me/perfil', methods=['PATCH'])
    @require_auth
    def corrigir_meu_perfil():
        """Correção de nome, idade e meta (LGPD art. 18, III).

        `PATCH` parcial: só o que vem no corpo é alterado. Campo ausente e
        campo `null` são coisas diferentes — ausente é "não mexa", `null` é
        "apague", e é assim que o titular retira a idade sem apagar o nome.

        Campo desconhecido responde **400**, e isso inclui `id` e `user_id`: o
        dono sai do JWT e não existe por onde informá-lo. Aceitar e descartar
        em silêncio responderia sucesso a um pedido que não foi atendido.

        Devolve a linha **como ficou no banco**, não como foi pedida: é a
        diferença entre confirmar a escrita e confirmar a intenção (FIX-02).
        """
        campos, erro = perfil.ler_alteracao(request.get_json(silent=True))
        if erro:
            return jsonify({"error": erro}), 400

        client = _cliente_do_usuario()
        if client is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        gravado = perfil.gravar(client, g.usuario_id, campos)
        if gravado is None:
            return jsonify({"error": "perfil nao atualizado (fonte indisponivel)"}), 503

        return jsonify(gravado), 200

    # --- Direito de eliminação (SEC-07, LGPD art. 18, VI) ---

    # --- Uma sessão: excluir e marcar como bancada (DATA-16) ---
    #
    # O cliente manda o aparelho e os instantes da sessão que desenhou; o banco
    # age sobre as épocas DO TITULAR nesse trecho (`auth.uid()`, migração 023).

    @app.route('/api/sessoes/apagar', methods=['POST'])
    @require_auth
    def apagar_sessao():
        """Apaga as épocas de uma sessão. Irreversível.

        Pede a frase de confirmação no corpo, como a exclusão da conta: um
        pedido repetido por engano não a escreve.
        """
        corpo = request.get_json(silent=True)
        if not isinstance(corpo, dict) or corpo.get("confirmacao") != trecho.CONFIRMACAO_APAGAR:
            return jsonify({
                "error": "confirmacao necessaria",
                "envie": {"confirmacao": trecho.CONFIRMACAO_APAGAR},
            }), 400
        lido, erro = trecho.ler_trecho(corpo)
        if erro:
            return jsonify({"error": erro}), 400
        try:
            apagadas = db.apagar_trecho(g.jwt, *lido)
        except TrechoDivergente:
            return jsonify({"error": "A sessão mudou desde que a tela carregou. Recarregue e confira antes de tentar de novo."}), 409
        if apagadas is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        return jsonify({"epocas_apagadas": apagadas}), 200

    @app.route('/api/sessoes/marcar', methods=['POST'])
    @require_auth
    def marcar_sessao():
        """Marca (`bancada: true`) ou desmarca uma sessão como bancada/teste.

        A sessão marcada continua guardada, mas sai do Histórico principal, do
        painel, do CSV, das features e da inferência.
        """
        corpo = request.get_json(silent=True)
        lido, erro = trecho.ler_trecho(corpo)
        if erro:
            return jsonify({"error": erro}), 400
        bancada = corpo.get("bancada")
        if not isinstance(bancada, bool):
            return jsonify({"error": "'bancada' obrigatorio, true ou false"}), 400
        try:
            marcadas = db.marcar_trecho(g.jwt, *lido, bancada)
        except TrechoDivergente:
            return jsonify({"error": "A sessão mudou desde que a tela carregou. Recarregue e confira antes de tentar de novo."}), 409
        if marcadas is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503
        return jsonify({"epocas_marcadas": marcadas, "bancada": bancada}), 200

    @app.route('/api/me', methods=['DELETE'])
    @require_auth
    def apagar_minha_conta():
        """Elimina todo o dado pessoal do titular. Irreversível.

        A confirmação explícita no corpo não é cerimônia: é a única barreira
        entre um `DELETE` disparado por engano — um fetch repetido, um botão
        clicado duas vezes, um cliente HTTP com retry automático — e a perda
        definitiva de todo o histórico de sono. A frase tem de ser digitada,
        então não sai de retry nenhum.

        O dono NUNCA vem daqui: a função no banco usa `auth.uid()` e não aceita
        parâmetro de usuário. Ver migrations/006.
        """
        corpo = request.get_json(silent=True) or {}
        if corpo.get("confirmacao") != CONFIRMACAO_EXCLUSAO:
            return jsonify({
                "error": "confirmacao necessaria",
                "envie": {"confirmacao": CONFIRMACAO_EXCLUSAO},
            }), 400

        recibo = db.apagar_minha_conta(g.jwt)
        if recibo is None:
            return jsonify({"error": "fonte de dados indisponivel"}), 503

        # A eliminação pode ser parcial: o dado de `public` sai, mas a linha de
        # `auth.users` (que guarda o e-mail) depende de privilégio que não
        # existe em todo projeto. Dizer isso ao titular é obrigação — uma
        # resposta de sucesso limpa esconderia dado pessoal remanescente.
        if not recibo.get("conta_de_acesso_removida"):
            recibo["aviso"] = (
                "Seus dados de sono, dispositivos e perfil foram apagados. "
                "O cadastro de acesso (e-mail) ainda existe e precisa ser "
                "removido pelo administrador."
            )
            # WARNING, nao INFO: e uma pendencia de conformidade, nao um evento
            # de rotina. Sem id de usuario no log — seria guardar justamente o
            # dado que se acabou de apagar.
            logger.warning(
                "Exclusao de conta incompleta: auth.users nao removida. "
                "Ver migrations/006 e o README."
            )

        return jsonify(recibo), 200

    def _device_por_token():
        """Caminho do dispositivo em campo (SEC-02).

        Devolve o dispositivo já com o hash do token: a gravação o repassa ao
        banco para que o DONO seja resolvido lá dentro, e não aqui (SEC-06).
        """
        token = extrair_token(request.headers)
        if token is None:
            return None, "X-Device-Token ausente", 401

        token_hash = hash_token(token)
        device = db.get_device_by_token_hash(token_hash)
        if device is INDISPONIVEL:
            # O banco falhou ao resolver o token (AUTH-08): 503, para o
            # firmware recuar e reenviar, e não 401 "nao autorizado".
            return None, "fonte de dados indisponivel", 503
        if device is None:
            # Ausente, revogado ou desconhecido: a mesma resposta para os
            # três. Não informamos qual é o caso — isso só ajudaria quem
            # estivesse sondando tokens.
            return None, "device nao autorizado", 401
        return dict(device, token_hash=token_hash), None, 200

    def _device_por_sessao():
        """Caminho do celular (APP-08): a sessão já identifica o dono.

        O `user_id` sai do JWT validado, nunca do corpo. O cliente informa
        apenas QUAL dos seus dispositivos está enviando, e isso é conferido
        contra o dono antes de qualquer escrita.
        """
        jwt = extrair_bearer(request.headers)
        usuario_id = db.validar_token_de_usuario(jwt) if jwt else None
        if usuario_id is INDISPONIVEL:
            return None, "servico de autenticacao indisponivel", 503
        if usuario_id is None:
            return None, "sessao invalida ou expirada", 401

        device_id, erro = extrair_device_id(request.get_json(silent=True))
        if erro:
            return None, erro, 400

        client = db.cliente_do_usuario(jwt)
        if client is None:
            return None, "fonte de dados indisponivel", 503

        # LGPD-12: sem o consentimento vigente, nada é gravado (o banco recusa
        # também). 403 e não 503: reenviar não adianta enquanto ele faltar.
        situacao = consentimento.estado(client, usuario_id)
        if situacao is None:
            return None, "fonte de dados indisponivel", 503
        if not situacao:
            return None, consentimento.PENDENTE, 403

        device = dispositivos.buscar_do_dono(client, usuario_id, device_id)
        if device is None:
            # Inexistente, revogado e "de outra pessoa" respondem igual:
            # distinguir permitiria descobrir ids de dispositivos alheios.
            return None, "dispositivo nao encontrado", 404

        # `buscar_do_dono` não devolve `user_id` (não está em CAMPOS). O `jwt`
        # segue junto porque a gravação deste caminho vai pelo cliente do
        # USUÁRIO, não por chave privilegiada: a função no banco deriva o dono
        # de `auth.uid()` (SEC-06). O `cliente` segue também (APP-10): é o
        # mesmo que acabou de conferir o dispositivo, e a gravação o reusa em
        # vez de abrir uma conexão por leitura.
        return dict(device, user_id=usuario_id, jwt=jwt, cliente=client), None, 200

    def _persistir_leitura(caminho, device, payload):
        if caminho == CAMINHO_TOKEN:
            return db.registrar_leitura(device["token_hash"], payload)
        return db.registrar_leitura_da_sessao(
            device["jwt"], device["id"], payload, cliente=device.get("cliente")
        )

    def _aceite_do_dispositivo(device):
        if "aceite_microfone" not in device:
            recibo = microfone.recibo_vigente(device["cliente"], device["user_id"])
            device["aceite_microfone"] = recibo["aceite"] if recibo else None
        return device["aceite_microfone"]

    def _gravar_leitura(caminho, device, content, persistir=_persistir_leitura, *, sensor=None):
        """Valida, traduz e grava UMA leitura (FIX-02, SEC-03, SEC-06).

        Devolve `(True, None, 201)` quando a gravação foi confirmada, e
        `(False, motivo, status)` quando não: 400 para leitura inválida (não
        adianta reenviar) e 503 para banco que não persistiu (adianta).

        Extraído de `receive_data` para o lote (API-03) usar exatamente a
        mesma regra: uma leitura não pode ser válida num caminho e inválida
        no outro.
        """

        # --- VALIDAÇÃO DE ENTRADA (SEC-03) ---
        # Autenticado não é o mesmo que confiável: token roubado, sensor
        # solto ou firmware antigo não podem contaminar a base.
        tem_som = isinstance(content, dict) and "respiracao_acustica" in content
        som = content.get("respiracao_acustica") if tem_som else None
        content, erro = validar_leitura(content)
        if erro:
            return False, erro, 400

        # Instante da MEDIÇÃO, quando o dispositivo souber informá-lo
        # (contrato v2.0.0). O `created_at` do banco continua sendo o do
        # recebimento — este é um campo novo, não uma substituição.
        captado_em, erro = validar_captacao(content.get("ts"))
        if erro:
            return False, erro, 400

        # --- O TRADUTOR ---
        # Aqui convertemos o "dialeto" do ESP32 (chaves curtas)
        # para o "idioma" do Supabase (nomes das colunas)
        payload = {
            "accel_x": content.get("ax"),
            "accel_y": content.get("ay"),
            "accel_z": content.get("az"),
            "gyro_x":  content.get("gx"),
            "gyro_y":  content.get("gy"),
            "gyro_z":  content.get("gz"),
            "temp":    content.get("t"),
            "movimento_total": content.get("total"),
            "status":  content.get("status"),
            # Agregação por época (v2.0.0). Nulos para o ESP32, que envia
            # amostra instantânea.
            "captured_at":      captado_em,
            "epoca_segundos":   content.get("epoca_s"),
            "metodo_agregacao": content.get("metodo"),
            "amostras":         content.get("amostras"),
            # Vetor da época (DATA-07b, contrato §2.6). Uma coluna por feature,
            # com o NOME dela, e não um array: um array na ordem errada passaria
            # em toda faixa. Nulos quando a leitura não traz `f`.
            **colunas_de_features(content),
            # `user_id` e `device_id` NÃO entram aqui (SEC-06). Quem carimba
            # o dono é a função no banco, a partir do token ou do
            # `auth.uid()` do JWT. Antes eram estas duas linhas de Python
            # que separavam uma chave vazada da posse de dado alheio; agora
            # não existe parâmetro por onde escolher o dono.
        }

        if tem_som:
            if (caminho != CAMINHO_SESSAO or device.get("tipo") != "celular"
                    or content.get("epoca_s") != 30 or not captado_em or not microfone.validar(som)):
                return False, "respiracao_acustica_invalida", 400
            try:
                aceite = _aceite_do_dispositivo(device)
            except Exception:
                return False, None, 503
            if som["aceite"] != aceite:
                return False, microfone.PENDENTE, 403
            payload["respiracao_acustica"] = som

        if sensor is not None and caminho == CAMINHO_TOKEN:
            payload["sensor"] = sensor

        # Persiste e confirma: só responde 201 se o dado foi realmente
        # gravado. Se nada persistiu (fonte indisponível), responde 503 em
        # vez de mentir sucesso e enganar o firmware (FIX-02).
        #
        # Dois caminhos, duas credenciais — e nenhum dos dois manda o dono:
        #
        #   token   -> chave de ingestão (privilégio mínimo), dono do token
        #   sessão  -> JWT do usuário,    dono de `auth.uid()`
        #
        # O `last_seen_at` do dispositivo é atualizado dentro da própria
        # função, na mesma chamada — ver migrations/005.
        gravado = persistir(caminho, device, payload)

        if gravado == microfone.PENDENTE:
            return False, microfone.PENDENTE, 403
        if gravado == "aparelho_pausado":
            return False, "aparelho_pausado", 409
        if not gravado:
            return False, "dados nao persistidos (fonte indisponivel)", 503

        return True, None, 201

    @app.route('/api/data', methods=['POST'])
    def receive_data():
        try:
            # --- AUTENTICAÇÃO DO DISPOSITIVO (SEC-02) ---
            # Antes de olhar o corpo: quem não se identifica não gasta nosso
            # tempo de parsing nem entra no banco.
            # Dois caminhos, um por classe de origem. Ver `ingestao.py` para
            # o porquê. O `user_id` nunca vem do corpo em nenhum dos dois.
            caminho = identificar_caminho(request.headers)

            if caminho == CAMINHO_TOKEN:
                device, erro, status = _device_por_token()
            elif caminho == CAMINHO_SESSAO:
                device, erro, status = _device_por_sessao()
            else:
                return jsonify({"error": "credencial ausente"}), 401

            if device is None:
                return jsonify({"error": erro}), status

            content = request.json

            gravado, erro, status = _gravar_leitura(caminho, device, content)
            if not gravado:
                return jsonify({"error": erro}), status

            return jsonify({"status": "success"}), 201
        except Exception as e:
            return _resposta_de_falha(e, "/api/data")

    @app.route('/api/data/lote', methods=['POST'])
    def receive_lote():
        """Várias leituras numa requisição só (API-03). Ver `lote.py`."""
        try:
            # Autenticação antes do envelope, como no `/api/data`: quem não se
            # identifica não recebe diagnóstico do próprio corpo.
            caminho = identificar_caminho(request.headers)
            if caminho == CAMINHO_TOKEN:
                device, erro, status = _device_por_token()
            elif caminho == CAMINHO_SESSAO:
                device, erro, status = _device_por_sessao()
            else:
                return jsonify({"error": "credencial ausente"}), 401
            if device is None:
                return jsonify({"error": erro}), status

            corpo = request.get_json(silent=True)
            leituras, erro, status = lote.extrair_leituras(corpo)
            if erro:
                return jsonify({"error": erro}), status
            sensor, erro = validar_sensor_do_lote(corpo)
            if erro:
                return jsonify({"error": erro}), 400

            resposta = lote.nova_resposta()
            inicio = time.monotonic()
            tempo_rpc = 0.0
            chamadas_rpc = 0
            interrompido_por_orcamento = False

            def persistir_medido(caminho, device, payload):
                nonlocal tempo_rpc, chamadas_rpc
                chamadas_rpc += 1
                inicio_rpc = time.perf_counter()
                try:
                    return _persistir_leitura(caminho, device, payload)
                finally:
                    tempo_rpc += time.perf_counter() - inicio_rpc

            for indice, content in enumerate(leituras):
                # Passou do orçamento: o resto volta como pendente, inteiro,
                # em vez de a função serverless morrer no meio do lote.
                if time.monotonic() - inicio > lote.ORCAMENTO_DE_TEMPO_S:
                    interrompido_por_orcamento = True
                    resposta["pendentes"].extend(range(indice, len(leituras)))
                    break

                try:
                    gravado, erro, status = _gravar_leitura(
                        caminho, device, content, persistir=persistir_medido, sensor=sensor,
                    )
                except Exception:
                    # Leitura inválida não levanta: `_gravar_leitura` devolve 400.
                    # Exceção aqui é bug do servidor (API-04), e a leitura pode ser
                    # boa: vira PENDENTE, como no 503, e não rejeitada -- rejeitada
                    # o dispositivo descarta para sempre. As anteriores continuam
                    # em `aceitas`, em vez de a exceção derrubar o lote inteiro.
                    # Custo: um item que derrube o servidor sempre trava a fila
                    # até a correção; a flash guarda 11 dias, e o log mostra.
                    logger.exception("erro interno no item %d do lote", indice)
                    gravado, erro, status = False, None, 503
                if gravado:
                    resposta["aceitas"].append(indice)
                elif status == 409 and erro == "aparelho_pausado":
                    resposta["rejeitadas"].extend(
                        {"indice": i, "erro": erro} for i in range(indice, len(leituras))
                    )
                    break
                elif status == 503:
                    # O banco não persistiu. Insistir nas próximas só acumula
                    # falha e tempo: param aqui, e o dispositivo reenvia.
                    resposta["pendentes"].extend(range(indice, len(leituras)))
                    break
                else:
                    resposta["rejeitadas"].append({"indice": indice, "erro": erro})

            duracao = time.monotonic() - inicio
            # stdout chega aos logs da função. Só contagens, tempos e caminho fixo.
            print(
                f"api06_lote caminho={caminho} duracao_ms={duracao * 1000:.3f} "
                f"rpc_ms={tempo_rpc * 1000:.3f} chamadas_rpc={chamadas_rpc} "
                f"entradas={len(leituras)} aceitas={len(resposta['aceitas'])} "
                f"rejeitadas={len(resposta['rejeitadas'])} pendentes={len(resposta['pendentes'])} "
                f"orcamento_atingido={int(interrompido_por_orcamento or duracao >= lote.ORCAMENTO_DE_TEMPO_S)}",
                flush=True,
            )
            return jsonify(resposta), lote.status_da_resposta(resposta)
        except Exception as e:
            return _resposta_de_falha(e, "/api/data/lote")
