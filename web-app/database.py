from postgrest.exceptions import APIError

import logging
import os

from supabase import create_client
from consulta import LIMITE_PADRAO


class _Indisponivel:
    """Valor-sentinela: o serviço FALHOU, ao contrário de RECUSAR (AUTH-08).

    `validar_token_de_usuario` e `get_device_by_token_hash` devolviam `None`
    nos dois casos, e a rota respondia 401 — que o frontend trata como sessão
    morta e desloga. Uma falha momentânea do Supabase Auth, ou do banco,
    deslogava o usuário. Achado A3/A7 da auditoria de 31/10.

    Sentinela, e não exceção, porque o FIX-08 firmou que nenhum método desta
    camada levanta: todos os chamadores dependem disso. Compare com `is`.
    """

    def __repr__(self):
        return "INDISPONIVEL"

    def __bool__(self):
        # Falso como `None`, para um chamador antigo que só testasse a
        # veracidade continuar negando acesso em vez de concedê-lo.
        return False


INDISPONIVEL = _Indisponivel()


# Log de servidor via `logging`, não `print` (FIX-08).
#
# O `print` com emoji quebrava a requisição inteira em consoles cp1252 (padrão
# no Windows pt-BR): a tentativa de AVISAR sobre credencial ausente levantava
# UnicodeEncodeError e virava 500 — exatamente o que o FIX-01 existe para
# impedir. Mensagens de log agora são ASCII e passam pelo logging, que trata
# encoding e permite configurar nível e destino.
logger = logging.getLogger(__name__)


class TrechoDivergente(Exception):
    """A sessão carregada não coincide com a janela no banco."""


class Database:
    def __init__(self):
        # Apenas salva as credenciais, NÃO conecta ainda.
        #
        # A ingestão exige o JWT do papel dormio_ingestao (SEC-19).
        self.url = os.environ.get("SUPABASE_URL", "")
        self.ingestao_key = os.environ.get("SUPABASE_INGESTAO_KEY", "")
        # Chave anon: usada para validar o JWT do usuario e para montar o
        # cliente por requisicao que carrega esse JWT (AUTH-03). E publica por
        # design — o isolamento vem do RLS, nao do sigilo dela.
        self.anon_key = os.environ.get("SUPABASE_ANON_KEY", "")
        self._client = None
        self._client_anon = None

    def cliente_de_ingestao(self):
        """Cliente do caminho de ingestão (SEC-06). Criado sob demanda.

        ESTE CLIENTE NÃO CONSEGUE LER DADO DE USUÁRIO. Com a chave correta
        (`SUPABASE_INGESTAO_KEY`) ele carrega o papel `dormio_ingestao`, que
        tem EXECUTE em `sanidade`, `resolver_dispositivo` e `registrar_leitura`
        e nenhum privilégio de tabela. Qualquer `.table(...)` por aqui falha
        por permissão — e é proposital: é o que faz o pior caso de um
        vazamento desta chave ser "insere lixo" em vez de "lê o banco todo".

        Só o caminho de ingestão e o `/health` devem usá-lo. Toda rota de
        usuário usa `cliente_do_usuario`, para que o RLS decida a posse.
        `tests/test_privilegio_minimo.py` falha se isso deixar de valer.

        Devolve None em vez de levantar quando não dá para conectar. Todos os
        chamadores dependem disso — ver a nota do FIX-08 no topo do arquivo.
        """
        if self._client is None:
            if not self.url or not self.ingestao_key:
                logger.error("Configure SUPABASE_URL e SUPABASE_INGESTAO_KEY para a ingestao.")
                return None
            if not self.anon_key:
                # Sem a anon não há como montar o cliente da chave de ingestão
                # (ver abaixo). Recusar, e não cair para a service_role: a
                # configuração pediu privilégio mínimo, e trocá-lo em silêncio
                # por privilégio total seria o contrário do pedido.
                logger.error(
                    "SUPABASE_INGESTAO_KEY definida sem SUPABASE_ANON_KEY: a chave de "
                    "ingestao vai no Authorization e a anon no apikey (SEC-14)."
                )
                return None
            try:
                # A chave de ingestão vai SÓ no `Authorization`; o `apikey`
                # leva a anon (SEC-14, 31/10). O gateway do Supabase só
                # aceita no `apikey` as chaves que ele emitiu (anon ou
                # service_role) e recusa um JWT de papel próprio com
                # `401 Invalid API key` antes de o pedido chegar ao banco.
                # Medido contra a produção: apikey = ingestão -> 401; apikey
                # = anon e Bearer = ingestão -> 200, papel dormio_ingestao.
                # É o mesmo arranjo de `cliente_do_usuario`, com o JWT do
                # papel no lugar do JWT do usuário.
                cliente = create_client(self.url, self.anon_key)
                cliente.postgrest.auth(self.ingestao_key)
                self._client = cliente
            except Exception:
                # exc_info leva o traceback ao log sem interpolar a mensagem do
                # driver, que pode conter host e credencial.
                logger.exception("Falha ao conectar no Supabase.")
                return None
        return self._client

    def _get_client_anon(self):
        """Cliente com a chave anon, sem sessao. Usado para validar tokens."""
        if self._client_anon is None:
            if not self.url or not self.anon_key:
                logger.error("SUPABASE_URL ou SUPABASE_ANON_KEY ausentes (necessarias no AUTH-03).")
                return None
            try:
                self._client_anon = create_client(self.url, self.anon_key)
            except Exception:
                logger.exception("Falha ao criar cliente anon do Supabase.")
                return None
        return self._client_anon

    def validar_token_de_usuario(self, jwt):
        """Valida o JWT do usuario (AUTH-09), preservando o contrato AUTH-08."""
        from auth import validar_jwt_de_usuario

        return validar_jwt_de_usuario(jwt, self.url)

    def nome_do_metadado(self, jwt):
        """Nome gravado em `raw_user_meta_data` no cadastro. None se não houver.

        ── A ÚNICA LEITURA LEGÍTIMA DESTE METADADO NO SERVIDOR ──────────────

        Desde o `PERFIL-01`, `public.profiles` é a fonte de verdade do nome, e
        `user_metadata.nome` é **insumo de criação**: existe para semear a
        linha de `profiles`, uma vez. O gatilho `handle_new_user` faz isso no
        signup; este método existe para o caso em que o gatilho NÃO rodou —
        que não é hipótese, é o que
        `migrations/DIAGNOSTICO-perfil-nao-criado.sql` documenta.

        Chamado SÓ pelo reparo de `GET /api/me/perfil`, e só quando a linha
        falta. Usar isto para exibir nome seria reintroduzir o segundo leitor
        que a decisão eliminou — ver `docs/DECISAO-FONTE-DO-PERFIL.md`, Regra 1.

        Devolve None (e não levanta) em qualquer falha: o reparo sem semente
        cria o perfil com nome nulo, que é pior que o nome certo e melhor que
        não ter perfil.
        """
        try:
            client = self._get_client_anon()
            if client is None:
                return None
            resposta = client.auth.get_user(jwt)
            usuario = getattr(resposta, "user", None)
            metadado = getattr(usuario, "user_metadata", None) or {}
            nome = metadado.get("nome")
            return nome if isinstance(nome, str) and nome.strip() else None
        except Exception:
            logger.info("Nao foi possivel ler o metadado do usuario.")
            return None

    def cliente_do_usuario(self, jwt):
        """Cliente que carrega o JWT do usuario — o RLS enxerga `auth.uid()`.

        Um cliente novo por requisicao, e nao um compartilhado com sessao
        trocada: dois pedidos simultaneos de usuarios diferentes num servidor
        com threads poderiam ler o dado um do outro.
        """
        try:
            if not self.url or not self.anon_key:
                logger.error("SUPABASE_ANON_KEY ausente: leitura por usuario indisponivel.")
                return None
            client = create_client(self.url, self.anon_key)
            client.postgrest.auth(jwt)
            return client
        except Exception:
            logger.exception("Falha ao montar cliente do usuario.")
            return None

    def get_leituras_do_usuario(
        self, jwt, usuario_id, device_id=None, desde=None, ate=None, limite=LIMITE_PADRAO, cursor=None
    ):
        """Leituras do usuario autenticado, mais recentes primeiro.

        Dupla proteção deliberada: o RLS filtra no banco E o `.eq(user_id)`
        filtra na consulta. Redundante de proposito — se o RLS for desligado
        por engano numa migracao, o filtro segura; se o filtro tiver bug, o
        RLS segura. Nenhum dos dois sozinho merece confianca total.

        `device_id` recorta por instrumento (DASH-05). Ate aqui a consulta
        filtrava so por dono, entao quem pareasse dois dispositivos recebia os
        dois **misturados na mesma serie e nas mesmas metricas**, com o limite
        repartido por ordem de chegada. Ninguem esbarrou nisso porque so existe
        um dispositivo — o do autor.

        `device_id` sai da consulta tambem no SELECT: sem ele o cliente nao tem
        como rotular de qual instrumento veio cada ponto quando exibe todos.
        """
        try:
            client = self.cliente_do_usuario(jwt)
            if client is None:
                return None
            linhas = []
            while len(linhas) < limite:
                consulta = (client.table("sleep_data")
                    .select(
                        "id, created_at, movimento_total, temp, sensor, status, device_id, "
                        "respiracao_estado, respiracao_rpm, respiracao_fonte, "
                        # `epoca_segundos` diz QUANTO TEMPO a linha resume. Sem
                        # ele, o painel nao consegue distinguir "duas horas de
                        # repouso" de "duas horas sem leitura nenhuma" — e passava
                        # a reportar buraco de coleta como pausa (DASH-09).
                        "epoca_segundos, "
                        # `captured_at` diz QUANDO a linha foi medida (DASH-12).
                        # `created_at` e a hora de CHEGADA, gerada pelo banco. Sem
                        # este campo, o painel aceitava a DURACAO declarada pelo
                        # dispositivo e ignorava o INSTANTE declarado pelo mesmo
                        # dispositivo — incoerencia que fazia latencia de rede
                        # parecer irregularidade de cadencia, e que faria o buffer
                        # offline do HW-05 chegar todo empilhado em poucos
                        # segundos de `created_at`.
                        #
                        # A ORDENACAO segue por `created_at`: ele nunca e nulo
                        # (`default now()`), e ordenar por uma coluna que pode ser
                        # nula deixaria as linhas antigas em posicao arbitraria.
                        # O id desempata chegadas no mesmo instante.
                        # O cliente reordena pelo instante de medicao com fallback
                        # — ver `instanteDaLeitura` em `types/sleep.ts`.
                        "captured_at, "
                        # `bancada` (DATA-16): o titular marcou o trecho como
                        # bancada/teste. A linha vem, porque o Historico mostra
                        # as marcadas numa secao propria, com "Desmarcar"; o
                        # painel e o CSV as tiram no cliente.
                        "bancada"
                    )
                    .eq("user_id", usuario_id))
                if device_id:
                    consulta = consulta.eq("device_id", device_id)
                if desde:
                    consulta = consulta.gte("created_at", desde)
                if ate:
                    consulta = consulta.lte("created_at", ate)
                if cursor:
                    instante, identificador = cursor
                    consulta = consulta.or_(
                        f"created_at.lt.{instante},and(created_at.eq.{instante},id.lt.{identificador})"
                    )
                tamanho = min(1000, limite - len(linhas))
                resposta = (consulta.order("created_at", desc=True)
                            .order("id", desc=True)
                            .limit(tamanho).execute())
                pagina = resposta.data or []
                linhas.extend(pagina)
                if len(pagina) < tamanho:
                    break
                ultima = pagina[-1]
                cursor = ultima["created_at"], ultima["id"]
            return linhas
        except Exception:
            logger.exception("Falha ao consultar sleep_data do usuario.")
            return None

    #: O Supabase devolve no máximo 1000 linhas por requisição (`max-rows`).
    #: Uma janela de 24 h de épocas de 30 s são 2880, então a consulta pagina.
    PAGINA_DE_FEATURES = 1000

    def get_features_do_usuario(self, jwt, usuario_id, device_id, desde, ate):
        """Linhas COM vetor (DATA-07b) de um dispositivo, por instante de medição.

        Mesma dupla proteção de `get_leituras_do_usuario`: RLS no banco e
        `.eq(user_id)` na consulta. O recorte é por `captured_at`, não por
        `created_at`: as features descrevem quando o movimento ACONTECEU, e com
        o buffer offline a chegada pode ser horas depois.

        Devolve lista (vazia em falha, como o histórico — FIX-01), ou None se
        a falha foi da consulta, para a rota poder responder 503 em vez de uma
        noite vazia que pareceria noite sem movimento.
        """
        try:
            client = self.cliente_do_usuario(jwt)
            if client is None:
                return None
            linhas = []
            inicio = 0
            while True:
                resposta = (
                    client.table("sleep_data")
                    .select("captured_at, epoca_segundos, enmo_media, enmo_desvio, "
                            "enmo_max, mag_din_media, zcr, p_frac, g_x, g_y, g_z, "
                            # CAL-03, etapa 3: a orientacao, a calibracao e a
                            # temperatura saem junto, para conferir em noite
                            # real se a calibracao tirou o vies da orientacao.
                            # As features e a inferencia nao as usam.
                            "fs_features, g_norma, calibrada, temp")
                    .eq("user_id", usuario_id)
                    .eq("device_id", device_id)
                    .gte("captured_at", desde)
                    .lte("captured_at", ate)
                    .not_.is_("fs_features", "null")
                    # DATA-16: a epoca marcada como bancada nao entra nas
                    # features nem na inferencia (mesma consulta).
                    .eq("bancada", False)
                    .order("captured_at")
                    .range(inicio, inicio + self.PAGINA_DE_FEATURES - 1)
                    .execute()
                )
                pagina = resposta.data or []
                linhas.extend(pagina)
                if len(pagina) < self.PAGINA_DE_FEATURES:
                    return linhas
                inicio += self.PAGINA_DE_FEATURES
        except Exception:
            logger.exception("Falha ao consultar as features do usuario.")
            return None

    def apagar_minha_conta(self, jwt):
        """Elimina todo o dado pessoal do titular (SEC-07, LGPD art. 18, VI).

        Vai pelo cliente do USUÁRIO: o dono sai de `auth.uid()` dentro do
        banco, e a função não aceita parâmetro de usuário. Não há como esta
        chamada apagar a conta de outra pessoa — nem por bug de rota, porque
        não existe onde escrever o id alheio.

        Devolve o recibo (dict) com o que foi apagado, ou None em falha. O
        campo `conta_de_acesso_removida` pode vir False: significa que o dado
        de `public` foi eliminado mas a linha de `auth.users` (que guarda o
        e-mail) permaneceu, por privilégio. Ver migrations/006.
        """
        try:
            client = self.cliente_do_usuario(jwt)
            if client is None:
                return None
            resposta = client.rpc("apagar_minha_conta").execute()
            return getattr(resposta, "data", None)
        except Exception:
            logger.exception("Falha ao apagar conta.")
            return None

    def apagar_trecho(self, jwt, device_id, desde, ate, epocas_esperadas, bancada_atual, impressao_ids):
        return self._alterar_trecho("apagar_trecho", jwt, device_id, desde, ate,
                                    epocas_esperadas, bancada_atual, impressao_ids)

    def marcar_trecho(self, jwt, device_id, desde, ate, epocas_esperadas, bancada_atual, impressao_ids, bancada):
        return self._alterar_trecho("marcar_trecho", jwt, device_id, desde, ate,
                                    epocas_esperadas, bancada_atual, impressao_ids, bancada)

    def _alterar_trecho(self, operacao, jwt, device_id, desde, ate, quantidade, marca, impressao, bancada=None):
        try:
            client = self.cliente_do_usuario(jwt)
            if client is None:
                return None
            parametros = {"p_device": device_id, "p_desde": desde, "p_ate": ate,
                          "p_epocas_esperadas": quantidade, "p_bancada_atual": marca, "p_impressao_ids": impressao}
            if operacao == "marcar_trecho":
                parametros["p_bancada"] = bancada
            resposta = client.rpc(operacao, parametros).execute()
            return getattr(resposta, "data", None)
        except Exception as erro:
            if getattr(erro, "code", None) == "P0001" and getattr(erro, "message", None) == "trecho_divergente":
                raise TrechoDivergente from erro
            logger.exception("Falha ao alterar um trecho.")
            return None

    def registrar_leitura(self, token_hash, leitura):
        """Persiste uma leitura do caminho do dispositivo (SEC-02, SEC-06).

        Devolve o id da linha criada, ou None se nada foi gravado.

        O TOKEN VAI JUNTO DE PROPÓSITO. A função no banco resolve o dono a
        partir dele e carimba a linha — não existe parâmetro para escolher o
        `user_id`. Antes isto era uma linha de Python em `routes.py`: correta,
        mas era o que separava uma chave vazada da posse de dado alheio. Agora
        é estrutural. Ver migrations/005.

        Nulo do banco significa "token não resolve" (ausente, desconhecido ou
        revogado). A rota trata isso como 401, como já fazia.
        """
        try:
            client = self.cliente_de_ingestao()
            if client is None:
                return None
            resposta = client.rpc(
                "registrar_leitura",
                {"p_token_hash": token_hash, "p_leitura": leitura},
            ).execute()
            return getattr(resposta, "data", None)
        except APIError as exc:
            if exc.code == "PT409" and exc.message == "aparelho_pausado":
                return "aparelho_pausado"
            if exc.code == "PT403" and exc.message == "consentimento_microfone_pendente":
                return "consentimento_microfone_pendente"
            logger.warning("Banco recusou uma leitura do celular.")
            return None
        except Exception:
            logger.exception("Falha ao registrar leitura.")
            return None

    def registrar_leitura_da_sessao(self, jwt, device_id, leitura, cliente=None):
        """Persiste uma leitura do caminho do celular (APP-08, SEC-06).

        `cliente` é o cliente do usuário que a rota já montou para conferir o
        dispositivo (APP-10, 10/11). Sem ele, este método montava um cliente
        novo a CADA leitura — uma conexão nova por leitura, ~0,5 s cada na
        produção —, e de um lote de 60 só 13 cabiam nos 6 s. Com ele, o lote
        inteiro vai pela mesma conexão. É o cliente DESTA requisição e DESTE
        jwt; nunca um guardado entre requisições (ver `cliente_do_usuario`).

        Vai pelo cliente do USUÁRIO, não por chave privilegiada: a função no
        banco deriva o dono de `auth.uid()` e confere a posse do dispositivo
        antes de gravar. Este caminho deixou de tocar a service_role.

        Devolve o id da linha criada, ou None quando o dispositivo não é do
        usuário, está revogado, ou não existe — os três iguais, para não
        revelar id de dispositivo alheio.
        """
        try:
            client = cliente if cliente is not None else self.cliente_do_usuario(jwt)
            if client is None:
                return None
            resposta = client.rpc(
                "registrar_leitura_da_sessao",
                {"p_device_id": device_id, "p_leitura": leitura},
            ).execute()
            return getattr(resposta, "data", None)
        except APIError as exc:
            if exc.code == "PT409" and exc.message == "aparelho_pausado":
                return "aparelho_pausado"
            logger.exception("Falha ao registrar leitura.")
            return None
        except Exception:
            logger.exception("Falha ao registrar leitura por sessao.")
            return None

    def verificar_conexao(self):
        """Checagem leve de saude do banco (WEB-04).

        Devolve (ok, motivo). Nao levanta: o /health precisa responder mesmo
        com o banco fora, senao ele mesmo vira uma fonte de erro. A consulta e
        de contagem com limite 1 — confirma credencial e alcance de rede sem
        trazer dado.
        """
        if not self.url or not self.ingestao_key:
            return False, "credenciais ausentes"
        try:
            client = self.cliente_de_ingestao()
            if client is None:
                return False, "cliente indisponivel"
            # `sanidade()` em vez do antigo `select from sleep_data`: confirma
            # credencial, rede e esquema sem exigir privilégio de leitura em
            # tabela nenhuma. Era esse select que obrigava o papel de ingestão
            # a poder ler TODO o dado de sono (SEC-06).
            resposta = client.rpc("sanidade").execute()
            estado = getattr(resposta, "data", None)
            if estado != "ok":
                return False, "esquema incompleto"
            return True, None
        except Exception:
            # O motivo devolvido e generico de proposito: o /health nao exige
            # autenticacao, entao erro de driver (que pode conter host e
            # credencial) fica so no log.
            logger.exception("/health: consulta de sanidade falhou.")
            return False, "consulta falhou"

    def get_device_by_token_hash(self, token_hash):
        """Resolve o token de um device (SEC-02).

        Devolve o dict do dispositivo; `None` quando o token não resolve
        (ausente, revogado, desconhecido), e a rota responde 401; e
        `INDISPONIVEL` quando a consulta falhou, e a rota responde 503
        (AUTH-08). Até 01/11 a falha também era `None`, e o banco fora do ar
        respondia "device nao autorizado". Nunca levanta: indisponibilidade
        do banco não deve virar 500 no caminho de ingestão.
        """
        try:
            client = self.cliente_de_ingestao()
            if client is None:
                return INDISPONIVEL
            # `resolver_dispositivo()` em vez do antigo select em `devices`: a
            # revogação é aplicada dentro da função e `token_hash` não volta.
            # Era aquele select que obrigava o papel de ingestão a poder LISTAR
            # o hash do token de todo dispositivo de todo usuário (SEC-06).
            resposta = client.rpc(
                "resolver_dispositivo", {"p_token_hash": token_hash}
            ).execute()
            linhas = getattr(resposta, "data", None) or []
            if not linhas:
                return None
            return linhas[0]
        except Exception:
            logger.exception("Falha ao resolver dispositivo.")
            return INDISPONIVEL

    def inscrever_na_lista_de_espera(self, email, nome, versao):
        """Inscreve um contato na lista de espera (UI-14, migração 022).

        Devolve `"inscrito"` (também quando o e-mail já estava lá: o banco não
        diz, e a rota não pode dizer), `"lista_cheia"` quando o teto de
        inscrições da última hora foi atingido, e `None` quando o banco não
        respondeu. Nunca levanta.

        Vai pelo cliente da ingestão porque quem se inscreve não tem sessão:
        não há JWT para montar o cliente do usuário. O papel `dormio_ingestao`
        só EXECUTA a função; não lê a lista (`test_rls_lista_de_espera.py`).
        """
        try:
            client = self.cliente_de_ingestao()
            if client is None:
                return None
            client.rpc(
                "inscrever_na_lista_de_espera",
                {"p_email": email, "p_nome": nome, "p_versao": versao},
            ).execute()
            return "inscrito"
        except APIError as exc:
            if exc.code == "PT429" and exc.message == "lista_cheia":
                return "lista_cheia"
            logger.exception("Falha ao inscrever na lista de espera.")
            return None
        except Exception:
            logger.exception("Falha ao inscrever na lista de espera.")
            return None


# Instância única
db = Database()
