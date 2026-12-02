"""Infraestrutura dos testes de RLS (SEC-05 / INFRA-01).

── POR QUE ESTA PASTA EXISTE ────────────────────────────────────────────

O resto da suíte (`web-app/tests/`) mocka o Supabase. Isso é correto para o que
esses testes afirmam — eles verificam a lógica do Flask, e um mock é a forma
honesta de isolá-la. Mas tem uma consequência que ficou implícita por tempo
demais: **o RLS nunca foi exercitado**. Nenhum teste da suíte toca uma policy.
O isolamento entre usuários, que é a garantia central do sistema, era uma
afirmação escrita em SQL e em comentário, verificada a olho uma vez no SQL
Editor do Supabase.

Os testes desta pasta não mockam nada. Eles falam com um Postgres real, com as
migrações reais do repositório aplicadas, e tentam de fato ler e escrever dado
de outro usuário. Um mock aqui seria pior que nenhum teste: daria a sensação de
cobertura sem verificar a única coisa que importa.

── COMO RODAR ───────────────────────────────────────────────────────────

Estes testes são AUTOMATICAMENTE PULADOS sem um banco de teste. Eles não caem
para mock, e não tentam se conectar na instância de produção. Ver README.md.

    export DORMIO_RLS_DATABASE_URL="postgresql://postgres@/postgres?host=/tmp&port=5433"
    pytest tests/rls -v

── SALVAGUARDAS ─────────────────────────────────────────────────────────

O `setup` DESTRÓI o schema apontado pela URL (drop schema cascade) para partir
de um estado conhecido. Por isso o módulo se recusa a rodar contra host que
não seja local, e se recusa incondicionalmente contra `*.supabase.co` —
inclusive se alguém exportar a URL de produção por engano. Ver
`_conferir_destino`.
"""
import os
import pathlib
import urllib.parse

import pytest

psycopg2 = pytest.importorskip(
    "psycopg2",
    reason="psycopg2 nao instalado; `pip install psycopg2-binary` para rodar os testes de RLS",
)

# --- localização dos SQLs -------------------------------------------------

AQUI = pathlib.Path(__file__).resolve().parent
MIGRACOES = AQUI.parent.parent / "migrations"

# A 002 é deliberadamente omitida: ela exige edição manual (o e-mail de
# destino) e atribui posse de dado. Não é idempotente por natureza e não cria
# nem altera policy nenhuma — não há RLS nela para testar.
MIGRACOES_APLICADAS = (
    "001_multiusuario.sql",
    "003_padroniza_nome_do_dispositivo.sql",
    "004_tipo_de_dispositivo_e_agregacao.sql",
    "005_papel_de_ingestao_minimo.sql",
    "006_direito_de_eliminacao.sql",
    "007_credencial_fora_da_tabela_exposta.sql",
    # A 008 não cria policy — ela promove `profiles` a fonte de verdade
    # (`PERFIL-01`): gatilho de `updated_at`, teto de tamanho do nome e os
    # comentários que declaram o papel de cada coluna. Entra aqui porque os
    # testes de `test_rls_perfil.py` exercitam justamente esses três, e porque
    # uma migração fora desta lista é uma migração que nenhum teste vê.
    "008_perfil_como_fonte_de_verdade.sql",
    # A 009 (SEC-12) revoga o que os privilégios padrão do Supabase davam a
    # `anon` e `authenticated`. Sem ela, com a base imitando esses padrões,
    # 14 testes reprovam — medido em 28/10, e é o controle positivo dela.
    "009_privilegios_padrao_do_supabase.sql",
    # A 010 (DATA-07b) acrescenta o vetor de características e recria as duas
    # funções de gravação. `test_rls_features.py` confere que elas EXTRAEM os
    # campos novos e que o ACL da 009 sobreviveu ao `create or replace`.
    "010_vetor_de_caracteristicas.sql",
    # A 011 (DATA-08) cria o índice único da época e recria as duas funções com
    # `on conflict`. `test_rls_idempotencia.py` confere que o reenvio grava uma
    # linha e devolve o MESMO id, e não nulo.
    "011_leitura_idempotente.sql",
    # A 012 (LGPD-05/06, 03/11) troca a restrição de `profiles.idade` para
    # `>= 18` e declara as duas finalidades no comentário da coluna.
    # `test_rls_idade_maioridade.py` confere a restrição, a trava e a consulta
    # agregada (`CONSULTA-publico-por-faixa.sql`).
    "012_idade_minima_18.sql",
    # A 013 (LGPD-02, 05/11) extrai os deletes do titular para
    # `_eliminar_titular` e cria o expurgo por inatividade de 12 meses.
    # `test_rls_retencao.py` confere quem sai, quem fica e quem não executa;
    # `test_rls_eliminacao.py`, que a exclusão pelo titular seguiu igual.
    "013_retencao_por_inatividade.sql",
    # A 014 (DATA-10, 09/11) recria as duas funções de gravação devolvendo
    # `uuid`, o tipo de `sleep_data.id` na produção. Sem ela, com o
    # `esquema_base.sql` igual à produção, 17 testes reprovam com o mesmo
    # `invalid input syntax for type bigint` que travava a ingestão real.
    "014_id_da_leitura_uuid.sql",
    # DATA-12 (09/11): a chave de `sleep_data.user_id` ganha a cascata que a
    # 001 declara e a produção não tinha. Sem ela, `test_rls_cascata.py` cai.
    "015_cascata_das_leituras.sql",
    # SEC-18 (10/11): a validacao da leitura e do pareamento dentro do banco.
    # Os estados dos dados de teste passaram de "Dormindo"/"Orfa" a "Repouso",
    # porque a 016 recusa estado fora de ("Repouso", "Movimento").
    "016_validacao_no_banco.sql",
    # LGPD-12 (10/11): o consentimento destacado. A Ana e o Bruno do cenario
    # consentem (gravado pelo dono do banco); a Carol, sem perfil, nao.
    "017_consentimento_destacado.sql",
    "018_calibracao_da_gravidade.sql",
    "019_pausa_do_recebimento.sql",
    # UI-14 (17/11): a lista de espera. A 020 e a 021 estao reservadas e ainda
    # nao existem (docs/PLANO-CLAUDE-CODEX.md).
    "022_lista_de_espera.sql",
    # DATA-16 (21/11): excluir e marcar um trecho. `test_rls_trecho.py`.
    "023_excluir_e_marcar_trecho.sql",
    # LGPD-15 (22/11): a versao nova do consentimento. `test_rls_consentimento.py`.
    "024_consentimento_smart_dormio.sql",
    "025_conferir_identidade_trecho.sql",
    # APP-19 (23/11): a versao do app informada pelo celular. `test_rls_versao_do_app.py`.
    "026_versao_do_app.sql",
    "027_meta_diaria.sql",
    "028_sensor_da_leitura.sql",
    "029_respiracao_acustica.sql",
)

VARIAVEL = "DORMIO_RLS_DATABASE_URL"

MOTIVO_PULO = (
    f"{VARIAVEL} nao definida. Estes testes exigem um Postgres real com as "
    "migracoes aplicadas — eles NAO caem para mock, porque um mock nao "
    "exercita policy nenhuma. Ver web-app/tests/rls/README.md."
)

# --- IDs fixos: legíveis na saída do pytest ------------------------------

ANA = "aaaaaaaa-0000-4000-8000-aaaaaaaaaaaa"    # usuário A — o atacante
BRUNO = "bbbbbbbb-0000-4000-8000-bbbbbbbbbbbb"  # usuário B — a vítima

# Usuário C — a vítima SEM PERFIL. Existe em `auth.users` e não tem linha em
# `public.profiles` (o `cenario` apaga a que o gatilho cria).
#
# ── POR QUE ELE PRECISOU EXISTIR (17/10, PERFIL-01) ──────────────────────
#
# `test_ana_nao_cria_profile_para_o_bruno` tentava inserir perfil para um uuid
# INVENTADO (`cccccccc-...`), para não colidir com a chave primária da linha
# que o gatilho já criou. Mas uuid inventado não existe em `auth.users`, então
# o comando morria na CHAVE ESTRANGEIRA `profiles_id_fkey`, e nunca chegava à
# policy. **O teste passava com `profiles_insert_own` escancarada
# (`with check (true)`)** — medido com o sabotador `perfil_insert_permissivo`:
# só os dois testes estruturais caíam.
#
# É o §4 das lições — o instrumento acusando pelo mecanismo errado — e o
# cenário que ele queria montar ("se o Bruno ainda não tivesse profile") é
# justamente o que ficou impossível de montar com um id falso. Com `profiles`
# virando fonte de verdade, plantar perfil na conta de quem ainda não tem um é
# escrita em dado pessoal alheio antes do primeiro login dele, e precisa de
# teste que barre pela policy.
CAROL = "cccccccc-0000-4000-8000-cccccccccccc"

DEVICE_ANA = "a1a1a1a1-0000-4000-8000-a1a1a1a1a1a1"
DEVICE_BRUNO = "b1b1b1b1-0000-4000-8000-b1b1b1b1b1b1"


def _conferir_destino(url):
    """Recusa qualquer destino que não seja um banco de teste local.

    O setup roda `drop schema cascade`. Um erro de variável de ambiente aqui
    apagaria o banco do trabalho — então a checagem é explícita e não tem
    como ser contornada por engano.
    """
    partes = urllib.parse.urlsplit(url)
    host = (partes.hostname or "").lower()
    consulta = urllib.parse.parse_qs(partes.query)
    # Conexão por socket unix vem como ?host=/tmp e hostname vazio.
    host_socket = (consulta.get("host") or [""])[0]

    if "supabase.co" in host or "supabase.com" in host or "supabase" in host_socket.lower():
        pytest.fail(
            f"{VARIAVEL} aponta para o Supabase ({host or host_socket}). Estes testes "
            "DESTROEM o schema de destino. Use um Postgres local descartavel.",
            pytrace=False,
        )

    local = host in ("", "localhost", "127.0.0.1", "::1") or host_socket.startswith("/")
    if not local and os.environ.get("DORMIO_RLS_PERMITIR_REMOTO") != "1":
        pytest.fail(
            f"{VARIAVEL} aponta para o host remoto '{host}'. Estes testes DESTROEM o "
            "schema de destino. Use um Postgres local, ou exporte "
            "DORMIO_RLS_PERMITIR_REMOTO=1 se souber exatamente o que esta fazendo.",
            pytrace=False,
        )


@pytest.fixture(scope="session")
def url_do_banco():
    url = os.environ.get(VARIAVEL, "").strip()
    if not url:
        pytest.skip(MOTIVO_PULO, allow_module_level=True)
    _conferir_destino(url)
    return url


@pytest.fixture(scope="session")
def _conexao_dona(url_do_banco):
    """Conexão do dono do banco. Aplica o esquema; nunca usada nos testes.

    Os testes NÃO usam esta conexão para exercitar policy: o dono da tabela
    ignora RLS por definição no Postgres, e um teste que passasse por aqui não
    provaria nada. Ela existe para montar o cenário e para ler o catálogo.
    """
    conexao = psycopg2.connect(url_do_banco)
    conexao.autocommit = True
    yield conexao
    conexao.close()


def _rodar_sql(cursor, caminho):
    cursor.execute(pathlib.Path(caminho).read_text(encoding="utf-8"))


PAPEIS_DO_SUPABASE = ("dormio_ingestao", "anon", "authenticated", "service_role", "authenticator")


def _papeis_presos_em_outro_banco(cursor, papeis):
    """Para a preparação se algum papel tiver objeto ou privilégio em OUTRO banco (CI-11).

    Papel é objeto do servidor inteiro, não de um banco. O `drop role` da
    preparação só funciona se nenhum banco do servidor depender dele, e o
    `drop owned by` só limpa o banco da conexão.
    """
    cursor.execute(
        """
        select r.rolname, d.datname, count(*)
          from pg_shdepend s
          join pg_roles r    on r.oid = s.refobjid
          join pg_database d on d.oid = s.dbid
         where s.refclassid = 'pg_authid'::regclass
           and r.rolname = any(%s)
           and s.dbid <> 0
           and d.datname <> current_database()
         group by r.rolname, d.datname
         order by d.datname, r.rolname
        """,
        (list(papeis),),
    )
    presos = cursor.fetchall()
    if presos:
        bancos = sorted({banco for _, banco, _ in presos})
        detalhe = "; ".join(f"{papel} tem {n} dependência(s) em {banco}" for papel, banco, n in presos)
        pytest.fail(
            "Os papéis do Supabase não podem ser recriados: o servidor tem outro banco que depende "
            f"deles ({', '.join(bancos)}). {detalhe}. Papel é do servidor inteiro, e a preparação "
            "precisa apagá-los e recriá-los. Use um Postgres só para estes testes, ou apague "
            f"{', '.join(bancos)} (drop database). Nada foi apagado lá.",
            pytrace=False,
        )


@pytest.fixture(scope="session")
def esquema(_conexao_dona):
    """Recria o schema do zero e aplica as migrações REAIS do repositório.

    As policies sob teste são as de `web-app/migrations/`, lidas do disco. Não
    há cópia das policies neste arquivo de propósito: uma cópia envelheceria em
    silêncio e a suíte passaria a testar a si mesma.
    """
    with _conexao_dona.cursor() as cursor:
        cursor.execute("drop schema if exists public cascade")
        cursor.execute("drop schema if exists auth cascade")

        # OS PAPÉIS TAMBÉM, e este detalhe custou um teste falhando sem motivo
        # aparente. Papel é objeto de CLUSTER, não de schema: `drop schema
        # cascade` não o alcança. Então um `alter role dormio_ingestao
        # bypassrls` — que é uma das sabotagens de `verificar_por_mutacao.py` —
        # sobrevivia ao setup e contaminava TODA execução seguinte, inclusive a
        # limpa. O sintoma foi `test_o_papel_existe_e_nao_ignora_o_rls` falhando
        # numa árvore sem nenhuma sabotagem aplicada.
        #
        # Neste ponto os papéis não possuem objeto nenhum NESTE banco (os
        # schemas acabaram de cair). ✏️ CI-11 (13/11): aqui dizia que o `drop
        # owned by` cobria "privilégio residual em outros bancos do cluster", e
        # é falso — ele só alcança o banco da conexão. Com outro banco no mesmo
        # servidor em que estes papéis tenham objeto ou privilégio (outra
        # execução da suíte, por exemplo), o `drop role` falhava com
        # DependentObjectsStillExist, os 270 testes davam erro de preparação, e
        # a mutação dizia só "a suíte não passa nem sem sabotagem". A checagem
        # abaixo para antes, dizendo qual banco e o que fazer. Ela NÃO entra no
        # outro banco para limpar: isso seria apagar dado de outra coisa.
        _papeis_presos_em_outro_banco(cursor, PAPEIS_DO_SUPABASE)
        for papel in PAPEIS_DO_SUPABASE:
            cursor.execute(
                "select 1 from pg_roles where rolname = %s", (papel,)
            )
            if cursor.fetchone():
                cursor.execute(f'drop owned by "{papel}" cascade')
                cursor.execute(f'drop role "{papel}"')

        cursor.execute("create schema public")

        _rodar_sql(cursor, AQUI / "esquema_base.sql")

        for nome in MIGRACOES_APLICADAS:
            caminho = MIGRACOES / nome
            if not caminho.exists():
                pytest.fail(f"migracao ausente: {caminho}", pytrace=False)
            _rodar_sql(cursor, caminho)

        # Por último, e SEM conceder nada (SEC-13): é o ponto onde
        # `verificar_por_mutacao.py` injeta as sabotagens. Até 13/11 este
        # arquivo reaplicava os GRANTs das tabelas e desfazia o `revoke` de
        # qualquer migração; os privilégios vêm dos padrões de `esquema_base.sql`.
        _rodar_sql(cursor, AQUI / "pos_migracao.sql")
    return True


@pytest.fixture(scope="session")
def cenario(_conexao_dona, esquema):
    """Duas contas com dado de cada uma, mais uma linha órfã.

    Semeado pelo dono do banco (equivalente ao `service_role`), que é como o
    dado nasce em produção: a ingestão escreve com service_role. Os IDs das
    linhas de sono voltam no dicionário porque os testes adversariais precisam
    tentar alcançar uma linha ESPECÍFICA do outro usuário — não basta pedir
    "tudo" e conferir a contagem, porque um filtro mal escrito no lado do
    cliente esconderia o vazamento.
    """
    with _conexao_dona.cursor() as cursor:
        cursor.execute(
            """
            insert into auth.users (id, email, raw_user_meta_data) values
                (%s, 'ana@exemplo.test',   '{"nome": "Ana"}'),
                (%s, 'bruno@exemplo.test', '{"nome": "Bruno"}'),
                (%s, 'carol@exemplo.test', '{"nome": "Carol"}')
            """,
            (ANA, BRUNO, CAROL),
        )

        # A Carol fica SEM perfil, de propósito: é o único jeito de testar a
        # policy de insert de `profiles` pela policy, e não pela chave
        # estrangeira — ver o comentário na definição de `CAROL`. Apagar aqui
        # (pelo dono) simula a conta cujo gatilho não rodou, que é o caso do
        # `migrations/DIAGNOSTICO-perfil-nao-criado.sql`.
        cursor.execute("delete from public.profiles where id = %s", (CAROL,))

        # LGPD-12 (017): a Ana e o Bruno consentiram, como quem ja usa o app.
        # Sem isso, a gravacao pela sessao e o pareamento recusam -- e os
        # testes de isolamento passariam a testar o consentimento, nao o RLS.
        cursor.execute(
            "update public.profiles set consentimento_saude_em = now(), "
            "consentimento_saude_versao = public.versao_do_consentimento() "
            "where id in (%s, %s)",
            (ANA, BRUNO),
        )

        # O trigger `on_auth_user_created` da 001 deve ter criado os profiles.
        cursor.execute(
            """
            insert into public.devices (id, user_id, nome, tipo) values
                (%s, %s, 'Travesseiro da Ana',   'travesseiro'),
                (%s, %s, 'Travesseiro do Bruno', 'travesseiro')
            """,
            (DEVICE_ANA, ANA, DEVICE_BRUNO, BRUNO),
        )

        # A credencial vive em `device_tokens` desde a 007 (SEC-08): `devices`
        # e exposta ao PostgREST, e GRANT de tabela alcanca toda coluna dela.
        cursor.execute(
            """
            insert into public.device_tokens (device_id, token_hash) values
                (%s, 'hash-ana-1'), (%s, 'hash-bruno-1')
            """,
            (DEVICE_ANA, DEVICE_BRUNO),
        )

        linhas = {}
        for rotulo, usuario, device, movimento in (
            ("ana", ANA, DEVICE_ANA, 1.5),
            ("bruno", BRUNO, DEVICE_BRUNO, 9.75),
        ):
            cursor.execute(
                """
                insert into public.sleep_data
                    (user_id, device_id, movimento_total, temp, status)
                values (%s, %s, %s, 31.0, 'Repouso')
                returning id
                """,
                (usuario, device, movimento),
            )
            linhas[rotulo] = cursor.fetchone()[0]

        # Linha sem dono: as leituras anteriores à 001 são assim. Com o RLS
        # por dono ativo, ninguém deve enxergá-la (o conserto é a 002/DATA-03).
        cursor.execute(
            """
            insert into public.sleep_data (movimento_total, temp, status)
            values (42.0, 30.0, 'Repouso') returning id
            """
        )
        linhas["orfa"] = cursor.fetchone()[0]

    return {
        "ana": ANA,
        "bruno": BRUNO,
        "sem_perfil": CAROL,
        "device_ana": DEVICE_ANA,
        "device_bruno": DEVICE_BRUNO,
        "leitura_ana": linhas["ana"],
        "leitura_bruno": linhas["bruno"],
        "leitura_orfa": linhas["orfa"],
    }


class Sessao:
    """Uma requisição autenticada, como o PostgREST a monta.

    `SET LOCAL ROLE authenticated` + a claim `sub` no GUC é literalmente o que
    o PostgREST faz por requisição. Então o que estes testes alcançam é a mesma
    superfície que o NAVEGADOR alcança com a chave anon (que é pública por
    design) e um JWT válido — não apenas o que as rotas Flask expõem.

    Tudo roda em transação com rollback no fim: nenhuma escrita de um teste
    sobrevive para o próximo, e o caminho feliz pode inserir sem sujar o
    cenário.
    """

    def __init__(self, conexao, cursor):
        self._conexao = conexao
        self.cursor = cursor

    def executar(self, sql, parametros=None):
        """Roda e devolve as linhas (lista vazia quando não há resultado)."""
        self.cursor.execute(sql, parametros)
        if self.cursor.description is None:
            return []
        return self.cursor.fetchall()

    def contar_afetadas(self, sql, parametros=None):
        """Roda um UPDATE/DELETE e devolve quantas linhas foram afetadas.

        Sem policy para o comando, o Postgres não levanta erro: simplesmente
        nenhuma linha é visível para alterar, e o comando afeta zero. Zero é,
        portanto, o resultado que prova a negativa — e é por isso que estes
        testes checam contagem e não exceção.
        """
        self.cursor.execute(sql, parametros)
        return self.cursor.rowcount

    def negado(self, sql, parametros=None):
        """Roda esperando recusa do banco. Devolve o erro.

        Usado onde a negativa vira ERRO e não zero-linhas: violação de
        `with check` num INSERT, por exemplo. Falha o teste se o comando passar.
        """
        try:
            self.cursor.execute(sql, parametros)
        except psycopg2.Error as erro:
            self._conexao.rollback()
            self._reaplicar()
            return erro
        raise AssertionError(
            "o banco ACEITOU um comando que deveria recusar:\n" + str(sql).strip()
        )

    # Depois de um rollback por erro, o papel e a claim voltam ao padrão.
    # Reaplicá-los mantém a sessão utilizável para as asserções seguintes.
    def _reaplicar(self):
        pass  # sobrescrito em `_abrir`


def _abrir(url, usuario_id=None, papel="authenticated"):
    conexao = psycopg2.connect(url)
    cursor = conexao.cursor()

    def aplicar():
        if usuario_id is not None:
            cursor.execute(
                "select set_config('request.jwt.claims', %s, true)",
                ('{"sub": "%s", "role": "%s"}' % (usuario_id, papel),),
            )
        cursor.execute("set local role %s" % papel)

    aplicar()
    sessao = Sessao(conexao, cursor)
    sessao._reaplicar = aplicar
    return conexao, sessao


@pytest.fixture
def como(url_do_banco, cenario):
    """Abre uma sessão autenticada como o usuário informado.

        with como(cenario["ana"]) as ana:
            ana.executar("select ...")

    Cada `with` é uma transação própria, revertida no fim.
    """
    import contextlib

    abertas = []

    @contextlib.contextmanager
    def fabricar(usuario_id, papel="authenticated"):
        conexao, sessao = _abrir(url_do_banco, usuario_id, papel)
        abertas.append(conexao)
        try:
            yield sessao
        finally:
            conexao.rollback()

    yield fabricar

    for conexao in abertas:
        conexao.close()


@pytest.fixture
def como_anon(url_do_banco, cenario):
    """Sessão sem JWT nenhum — o visitante com a chave anon e nada mais."""
    import contextlib

    @contextlib.contextmanager
    def fabricar():
        conexao, sessao = _abrir(url_do_banco, usuario_id=None, papel="anon")
        try:
            yield sessao
        finally:
            conexao.rollback()
            conexao.close()

    return fabricar


@pytest.fixture
def catalogo(_conexao_dona, esquema):
    """Leitura do catálogo do Postgres (pg_policies, pg_tables).

    Usada pelos testes estruturais, que não tentam acessar dado: eles afirmam
    que o RLS está LIGADO e que as policies são as esperadas. É o que pega uma
    migração futura que desabilite RLS ou acrescente uma policy larga — coisa
    que os testes de acesso não pegariam, porque eles só provam que o que
    existe hoje se comporta bem.
    """

    def consultar(sql, parametros=None):
        with _conexao_dona.cursor() as cursor:
            cursor.execute(sql, parametros)
            return cursor.fetchall()

    return consultar
