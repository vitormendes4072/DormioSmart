-- =====================================================================
-- DIAGNÓSTICO: quais migrações estão aplicadas neste banco
-- =====================================================================
-- Só LÊ: catálogo do Postgres e contagens. Não altera nada — pode rodar no
-- SQL Editor do Supabase de produção sem risco.
--
-- Como usar: SQL Editor → colar tudo → Run. Uma linha por migração:
--   aplicada  = true  → todas as marcas que ela deixa estão no banco
--   aplicada  = false → falta pelo menos uma; `faltando` diz qual
--   aplicada  = null  → migração de DADOS, sem marca de esquema; ler `detalhe`
--
-- Por que por marca e não por tabela de controle: as migrações deste projeto
-- são aplicadas à mão no SQL Editor, e nada registra quais rodaram. A única
-- prova é o que cada uma deixou no banco.
--
-- Validado em Postgres local, aplicando 001→008 uma a uma: a cada passo, só
-- as aplicadas até ali saem `true` (ver o diário de 2026-10-28).
-- =====================================================================

with
col as (
    select table_name || '.' || column_name as nome, column_default
    from information_schema.columns where table_schema = 'public'
),
fn as (select p.proname as nome from pg_proc p
       join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public'),
pol as (select tablename || '.' || policyname as nome from pg_policies
        where schemaname = 'public'),
marcas (migracao, item, marca, presente) as (values
    -- 001: perfis, dispositivos, dono das leituras, RLS, gatilho de perfil
    ('001', 'SEC-04',   'tabela profiles',                 to_regclass('public.profiles') is not null),
    ('001', 'SEC-04',   'tabela devices',                  to_regclass('public.devices') is not null),
    ('001', 'SEC-04',   'coluna sleep_data.user_id',       exists (select 1 from col where nome = 'sleep_data.user_id')),
    ('001', 'SEC-04',   'RLS ligado em sleep_data',        coalesce((select relrowsecurity from pg_class where oid = to_regclass('public.sleep_data')), false)),
    ('001', 'SEC-04',   'policy sleep_data_select_own',    exists (select 1 from pol where nome = 'sleep_data.sleep_data_select_own')),
    ('001', 'SEC-04',   'gatilho on_auth_user_created',    exists (select 1 from pg_trigger where tgname = 'on_auth_user_created')),
    -- 003: nome padrão do dispositivo
    ('003', '—',        'default de devices.nome = Smart Dormio',
                                                           exists (select 1 from col where nome = 'devices.nome' and column_default like '%Smart Dormio%')),
    -- 004: tipo do dispositivo e campos de agregação
    ('004', 'DATA-05',  'coluna devices.tipo',             exists (select 1 from col where nome = 'devices.tipo')),
    ('004', 'DATA-05',  'restrição devices_tipo_valido',   exists (select 1 from pg_constraint where conname = 'devices_tipo_valido')),
    ('004', 'DATA-05',  'coluna sleep_data.captured_at',   exists (select 1 from col where nome = 'sleep_data.captured_at')),
    ('004', 'DATA-05',  'coluna sleep_data.epoca_segundos',exists (select 1 from col where nome = 'sleep_data.epoca_segundos')),
    ('004', 'DATA-05',  'índice sleep_data_device_created_idx',
                                                           to_regclass('public.sleep_data_device_created_idx') is not null),
    -- 005: papel de ingestão mínimo e as funções que ele executa
    ('005', 'SEC-06',   'papel dormio_ingestao',           exists (select 1 from pg_roles where rolname = 'dormio_ingestao')),
    ('005', 'SEC-06',   'função sanidade',                 exists (select 1 from fn where nome = 'sanidade')),
    ('005', 'SEC-06',   'função registrar_leitura',        exists (select 1 from fn where nome = 'registrar_leitura')),
    ('005', 'SEC-06',   'função registrar_leitura_da_sessao',
                                                           exists (select 1 from fn where nome = 'registrar_leitura_da_sessao')),
    ('005', 'SEC-06',   'função resolver_dispositivo',     exists (select 1 from fn where nome = 'resolver_dispositivo')),
    -- 006: direito de eliminação
    ('006', 'SEC-07',   'policy sleep_data_delete_own',    exists (select 1 from pol where nome = 'sleep_data.sleep_data_delete_own')),
    ('006', 'SEC-07',   'policy profiles_delete_own',      exists (select 1 from pol where nome = 'profiles.profiles_delete_own')),
    ('006', 'SEC-07',   'função apagar_minha_conta',       exists (select 1 from fn where nome = 'apagar_minha_conta')),
    -- 007: credencial fora da tabela exposta
    ('007', 'SEC-08',   'tabela device_tokens',            to_regclass('public.device_tokens') is not null),
    ('007', 'SEC-08',   'função parear_dispositivo',       exists (select 1 from fn where nome = 'parear_dispositivo')),
    ('007', 'SEC-08',   'coluna devices.token_hash REMOVIDA',
                                                           not exists (select 1 from col where nome = 'devices.token_hash')),
    ('007', 'SEC-08',   'policy devices_insert_own REMOVIDA',
                                                           not exists (select 1 from pol where nome = 'devices.devices_insert_own')),
    -- 008: profiles como fonte de verdade
    ('008', 'PERFIL-01','função tocar_updated_at',         exists (select 1 from fn where nome = 'tocar_updated_at')),
    ('008', 'PERFIL-01','gatilho profiles_tocar_updated_at',
                                                           exists (select 1 from pg_trigger where tgname = 'profiles_tocar_updated_at')),
    ('008', 'PERFIL-01','restrição profiles_nome_tamanho', exists (select 1 from pg_constraint where conname = 'profiles_nome_tamanho')),
    -- 009: o que os privilégios padrão do Supabase davam a anon/authenticated.
    -- `to_regprocedure` devolve nulo se a função não existe; aí a marca é false.
    ('009', 'SEC-12',   'anon não executa registrar_leitura',
        coalesce(not has_function_privilege('anon', to_regprocedure('public.registrar_leitura(text,jsonb)'), 'execute'), false)),
    ('009', 'SEC-12',   'anon não executa apagar_minha_conta',
        coalesce(not has_function_privilege('anon', to_regprocedure('public.apagar_minha_conta()'), 'execute'), false)),
    ('009', 'SEC-12',   'authenticated não executa resolver_dispositivo',
        coalesce(not has_function_privilege('authenticated', to_regprocedure('public.resolver_dispositivo(text)'), 'execute'), false)),
    ('009', 'SEC-12',   'função nova não nasce executável por anon',
        not exists (select 1 from pg_default_acl
                     where defaclnamespace = 'public'::regnamespace and defaclobjtype = 'f'
                       and pg_get_userbyid(defaclrole) = 'postgres'
                       and defaclacl::text like '%anon=%')),
    -- 010: o vetor de características (DATA-07b). As FUNÇÕES são conferidas, e
    -- não só as colunas: coluna criada com função antiga é o caso perigoso —
    -- o backend valida `f`, a função o ignora, e a resposta é 201. A marca é a
    -- EXTRAÇÃO (`->> 'fs_features'`), não a menção: uma função que listasse a
    -- coluna e gravasse nulo passaria por `like '%fs_features%'`.
    ('010', 'DATA-07b', 'coluna sleep_data.fs_features',   exists (select 1 from col where nome = 'sleep_data.fs_features')),
    ('010', 'DATA-07b', 'restrição sleep_data_features_tudo_ou_nada',
                                                           exists (select 1 from pg_constraint where conname = 'sleep_data_features_tudo_ou_nada')),
    ('010', 'DATA-07b', 'registrar_leitura extrai o vetor',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)')) like '%->> ''fs_features''%'), false)),
    ('010', 'DATA-07b', 'registrar_leitura_da_sessao extrai o vetor',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%->> ''fs_features''%'), false)),
    -- 011: a época reenviada não duplica. O índice E as duas funções com o
    -- `on conflict` na chave dele: índice sem a função faria o reenvio ERRAR
    -- (violação de unicidade) em vez de ser aceito.
    ('011', 'DATA-08', 'índice sleep_data_epoca_unica',
        exists (select 1 from pg_indexes where schemaname = 'public' and indexname = 'sleep_data_epoca_unica')),
    ('011', 'DATA-08', 'registrar_leitura com on conflict',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)')) like '%on conflict (device_id, captured_at, epoca_segundos)%'), false)),
    ('011', 'DATA-08', 'registrar_leitura_da_sessao com on conflict',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%on conflict (device_id, captured_at, epoca_segundos)%'), false)),
    -- 012: idade a partir de 18. A restrição nova E a antiga fora: as duas
    -- juntas aceitariam só >= 18 também, mas a antiga de pé indica 012 pela metade.
    ('012', 'LGPD-05', 'restrição profiles_idade_maioridade',
        exists (select 1 from pg_constraint where conname = 'profiles_idade_maioridade')),
    ('012', 'LGPD-05', 'sem restrição de idade a partir de 0',
        to_regclass('public.profiles') is not null and not exists (
            select 1 from pg_constraint
             where conrelid = to_regclass('public.profiles') and contype = 'c'
               and conname <> 'profiles_idade_maioridade'
               and pg_get_constraintdef(oid) ilike '%idade%')),
    -- 013: retenção por inatividade. As duas funções E a exclusão pelo
    -- titular já passando por `_eliminar_titular` (sem isso, as duas listas de
    -- deletes divergiriam). O AGENDAMENTO não é marca: depende da extensão
    -- `pg_cron`, que é do painel — sai numa linha própria, abaixo.
    ('013', 'LGPD-02', 'função _eliminar_titular',
        to_regprocedure('public._eliminar_titular(uuid)') is not null),
    ('013', 'LGPD-02', 'função expurgar_contas_inativas',
        to_regprocedure('public.expurgar_contas_inativas()') is not null),
    ('013', 'LGPD-09', 'expurgo considera a renovacao de sessao',
        coalesce((select pg_get_functiondef(to_regprocedure('public.expurgar_contas_inativas()')) like '%auth.sessions%'), false)),
    ('013', 'LGPD-02', 'apagar_minha_conta usa _eliminar_titular',
        coalesce((select pg_get_functiondef(to_regprocedure('public.apagar_minha_conta()')) like '%public._eliminar_titular(auth.uid())%'), false)),
    -- 014: as duas funções de gravação devolvem o tipo do id (uuid). Com
    -- bigint, TODA gravação falha com "invalid input syntax for type bigint".
    -- O `on conflict` da 011 continua conferido nas marcas da 011.
    ('014', 'DATA-10', 'registrar_leitura devolve uuid',
        coalesce((select prorettype = 'uuid'::regtype from pg_proc where oid = to_regprocedure('public.registrar_leitura(text,jsonb)')), false)),
    ('014', 'DATA-10', 'registrar_leitura_da_sessao devolve uuid',
        coalesce((select prorettype = 'uuid'::regtype from pg_proc where oid = to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')), false)),
    -- 015: a chave de `sleep_data.user_id` com `on delete cascade`. Sem ela,
    -- apagar o usuário direto (o painel do Supabase) é recusado.
    ('015', 'DATA-12', 'sleep_data_user_id_fkey com cascata',
        coalesce((select confdeltype = 'c' from pg_constraint
                   where conname = 'sleep_data_user_id_fkey'
                     and conrelid = to_regclass('public.sleep_data')), false)),
    -- 016: a validacao dentro do banco. As restricoes VALIDADAS (uma `not
    -- valid` que ficou para tras indicaria a 016 pela metade), as funcoes com a
    -- recusa do futuro e o pareamento com o teto, e o gatilho da revogacao.
    ('016', 'SEC-18', 'restricoes de faixa validadas em sleep_data',
        (select count(*) = 7 from pg_constraint
          where conrelid = to_regclass('public.sleep_data') and convalidated
            and conname in ('sleep_data_faixa_aceleracao', 'sleep_data_faixa_giroscopio',
                            'sleep_data_faixa_temperatura', 'sleep_data_estado_valido',
                            'sleep_data_agregacao_valida', 'sleep_data_faixa_features',
                            'sleep_data_gravidade_unitaria'))),
    ('016', 'SEC-18', 'restricao devices_nome_tamanho validada',
        exists (select 1 from pg_constraint where conname = 'devices_nome_tamanho' and convalidated)),
    ('016', 'SEC-18', 'gravacao recusa captured_at no futuro',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%SEC-18: captured_at no futuro%'
                     and pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)')) like '%SEC-18: captured_at no futuro%'), false)),
    ('016', 'SEC-18', 'parear_dispositivo com teto e formato do hash',
        coalesce((select pg_get_functiondef(to_regprocedure('public.parear_dispositivo(text,text,text)')) like '%limite de 10 dispositivos%'), false)),
    ('016', 'SEC-18', 'gatilho devices_revogacao_definitiva',
        exists (select 1 from pg_trigger where tgname = 'devices_revogacao_definitiva')),
    -- 017: o consentimento destacado. As colunas, a funcao que o grava, o
    -- gatilho que impede escrever direto, e a trava na gravacao pela sessao.
    ('017', 'LGPD-12', 'colunas do consentimento em profiles',
        exists (select 1 from col where nome = 'profiles.consentimento_saude_versao')
        and exists (select 1 from col where nome = 'profiles.consentimento_saude_em')),
    ('017', 'LGPD-12', 'funcao consentir_dado_de_saude',
        to_regprocedure('public.consentir_dado_de_saude(text)') is not null),
    ('017', 'LGPD-12', 'gatilho profiles_consentimento_so_pela_funcao',
        exists (select 1 from pg_trigger where tgname = 'profiles_consentimento_so_pela_funcao')),
    ('017', 'LGPD-12', 'gravacao pela sessao exige o consentimento',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%consentimento para dado de saude pendente%'
                     and pg_get_functiondef(to_regprocedure('public.parear_dispositivo(text,text,text)')) like '%consentimento para dado de saude pendente%'), false)),
    -- 018: a calibracao da gravidade. As colunas, a restricao, e as duas
    -- funcoes de gravacao guardando-as.
    ('018', 'CAL-03', 'colunas g_norma e calibrada em sleep_data',
        exists (select 1 from col where nome = 'sleep_data.g_norma')
        and exists (select 1 from col where nome = 'sleep_data.calibrada')),
    ('018', 'CAL-03', 'restricao sleep_data_calibracao_valida',
        exists (select 1 from pg_constraint where conname = 'sleep_data_calibracao_valida')),
    ('018', 'CAL-03', 'as duas funcoes de gravacao guardam g_norma',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)')) like '%g_norma%'
                     and pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%g_norma%'), false)),
    -- 019: a pausa do recebimento. A coluna, e as duas funcoes de gravacao
    -- recusando a leitura do aparelho pausado.
    ('019', 'API-07', 'coluna devices.receber_leituras',
        exists (select 1 from col where nome = 'devices.receber_leituras')),
    ('019', 'API-07', 'as duas funcoes de gravacao recusam o aparelho pausado',
        coalesce((select pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)')) like '%aparelho_pausado%'
                     and pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)')) like '%aparelho_pausado%'), false)),
    -- 022: a lista de espera (UI-14). A tabela com RLS, a inscricao que so a
    -- ingestao executa, e o expurgo dos 12 meses.
    ('022', 'UI-14', 'tabela lista_de_espera com RLS',
        coalesce((select relrowsecurity from pg_class where oid = to_regclass('public.lista_de_espera')), false)),
    ('022', 'UI-14', 'funcao inscrever_na_lista_de_espera, executavel so pela ingestao',
        to_regprocedure('public.inscrever_na_lista_de_espera(text,text,text)') is not null
        and coalesce((select not has_function_privilege('anon', 'public.inscrever_na_lista_de_espera(text,text,text)', 'execute')), false)),
    ('022', 'UI-14', 'funcao expurgar_lista_de_espera',
        to_regprocedure('public.expurgar_lista_de_espera()') is not null),
    -- 023: excluir e marcar um trecho (DATA-16). A coluna, e as duas funcoes,
    -- que o titular executa e o visitante nao.
    ('023', 'DATA-16', 'coluna sleep_data.bancada',
        exists (select 1 from col where nome = 'sleep_data.bancada')),
    ('023', 'DATA-16', 'funcoes de trecho protegidas',
        (to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz)') is not null
         and to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean)') is not null
         and coalesce(not has_function_privilege('anon', to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz)'), 'execute'), false)
         and coalesce(not has_function_privilege('anon', to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean)'), 'execute'), false))
        or (to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz,bigint,boolean,text)') is not null
         and to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean,bigint,boolean,text)') is not null
         and coalesce(not has_function_privilege('anon', to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz,bigint,boolean,text)'), 'execute'), false)
         and coalesce(not has_function_privilege('anon', to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean,bigint,boolean,text)'), 'execute'), false))),
    -- 024: a versao nova do consentimento (LGPD-15).
    ('024', 'LGPD-15', 'versao_do_consentimento() devolve 2026-11-22',
        coalesce((select pg_get_functiondef(to_regprocedure('public.versao_do_consentimento()')) like '%2026-11-22%'), false)),
    ('025', 'DATA-17', 'funcoes conferem identidade e assinaturas antigas removidas',
        to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz)') is null
        and to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean)') is null
        and to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz,bigint,boolean,text)') is not null
        and to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean,bigint,boolean,text)') is not null
        and coalesce(not has_function_privilege('anon', to_regprocedure('public.apagar_trecho(uuid,timestamptz,timestamptz,bigint,boolean,text)'), 'execute'), false)
        and coalesce(not has_function_privilege('anon', to_regprocedure('public.marcar_trecho(uuid,timestamptz,timestamptz,boolean,bigint,boolean,text)'), 'execute'), false)),
    -- 026: a versao do app informada pelo celular (APP-19).
    ('026', 'APP-19', 'colunas devices.versao_app e versao_vista_em',
        exists (select 1 from col where nome = 'devices.versao_app')
        and exists (select 1 from col where nome = 'devices.versao_vista_em')),
    ('026', 'APP-19', 'restrição devices_versao_app_formato',
        exists (select 1 from pg_constraint where conname = 'devices_versao_app_formato')),
    ('027', 'UI-61', 'coluna profiles.meta_diaria_min',
        exists (select 1 from col where nome = 'profiles.meta_diaria_min')),
    ('027', 'UI-61', 'restrição profiles_meta_diaria_faixa',
        exists (select 1 from pg_constraint
                where conrelid = to_regclass('public.profiles') and conname = 'profiles_meta_diaria_faixa')),
    ('028', 'DATA-18', 'coluna sleep_data.sensor',
        exists (select 1 from col where nome = 'sleep_data.sensor')),
    ('028', 'DATA-18', 'restrição sleep_data_sensor_valido',
        exists (select 1 from pg_constraint
                where conrelid = to_regclass('public.sleep_data') and conname = 'sleep_data_sensor_valido')),
    ('028', 'DATA-18', 'as duas funções gravam a coluna sensor',
        coalesce(pg_get_functiondef(to_regprocedure('public.registrar_leitura(text,jsonb)'))
                 like '%calibrada, sensor,%', false)
        and coalesce(pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)'))
                     like '%calibrada, sensor,%', false)),
    ('029', 'EXP-01', 'consentimento separado protegido por RLS',
        exists (select 1 from pg_class where oid = to_regclass('public.consentimentos_microfone') and relrowsecurity)),
    ('029', 'EXP-01', 'três colunas acústicas em sleep_data',
        (select count(*) from col where nome in ('sleep_data.respiracao_estado', 'sleep_data.respiracao_rpm',
                                                  'sleep_data.respiracao_fonte')) = 3),
    ('029', 'EXP-01', 'recusa de ingestão sem aceite e eliminação seletiva',
        to_regprocedure('public.revogar_microfone(boolean)') is not null
        and coalesce(pg_get_functiondef(to_regprocedure('public.registrar_leitura_da_sessao(uuid,jsonb)'))
                     like '%consentimento_microfone_pendente%', false))
),
esquema as (
    select migracao, min(item) as item,
           bool_and(presente) as aplicada,
           count(*) filter (where presente) || ' de ' || count(*) || ' marcas' as detalhe,
           string_agg(marca, '; ') filter (where not presente) as faltando
    from marcas group by migracao
),
dados as (
    -- 002 só mexe em dados: associa as leituras sem dono a uma conta. Não tem
    -- marca de esquema; o que se mede é quantas leituras continuam sem dono.
    select '002'::text as migracao, 'DATA-03'::text as item, null::boolean as aplicada,
           case when to_regclass('public.sleep_data') is null
                     or not exists (select 1 from col where nome = 'sleep_data.user_id')
                then 'sem sleep_data.user_id: aplique a 001 antes'
                -- Contagem montada em tempo de execução: citar `user_id` direto
                -- faria a consulta inteira falhar num banco sem a 001, porque o
                -- Postgres resolve as colunas antes de avaliar o CASE.
                else (xpath('/row/c/text()', query_to_xml(
                          'select count(*) as c from public.sleep_data where user_id is null',
                          false, true, '')))[1]::text
                     || ' leitura(s) sem dono — 0 significa backfill feito ou desnecessário'
           end as detalhe,
           null::text as faltando
)
select migracao, item, aplicada, detalhe, faltando from esquema
union all
select migracao, item, aplicada, detalhe, faltando from dados
union all
-- 013, o agendamento: informativo. `cron.job` só existe com a extensão, então
-- a contagem é montada em tempo de execução (mesmo motivo da 002 acima).
select '013 agendamento'::text, 'LGPD-02'::text, null::boolean,
       case when to_regclass('cron.job') is null
            then 'pg_cron NÃO ligado: o expurgo por inatividade não está agendado'
            else (xpath('/row/c/text()', query_to_xml(
                      'select count(*) as c from cron.job where jobname = ''dormio-expurgo-por-inatividade''',
                      false, true, '')))[1]::text
                 || ' job(s) dormio-expurgo-por-inatividade — 1 é o esperado'
       end,
       null::text
union all
-- 022, o agendamento do expurgo da lista de espera (UI-14): informativo.
select '022 agendamento'::text, 'UI-14'::text, null::boolean,
       case when to_regclass('cron.job') is null
            then 'pg_cron NÃO ligado: o expurgo da lista de espera não está agendado'
            else (xpath('/row/c/text()', query_to_xml(
                      'select count(*) as c from cron.job where jobname = ''dormio-expurgo-da-lista-de-espera''',
                      false, true, '')))[1]::text
                 || ' job(s) dormio-expurgo-da-lista-de-espera — 1 é o esperado'
       end,
       null::text
order by migracao;
