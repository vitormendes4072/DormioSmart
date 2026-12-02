-- EXP-01. Aceite para estimativa acústica independente do de movimento.
begin;

create table public.consentimentos_microfone (
    user_id uuid primary key references public.profiles(id) on delete cascade,
    aceite uuid not null default gen_random_uuid(),
    versao text not null,
    aceito_em timestamptz not null default now(),
    revogado_em timestamptz
);
alter table public.consentimentos_microfone enable row level security;
revoke all on public.consentimentos_microfone from public, anon, authenticated;
grant select on public.consentimentos_microfone to authenticated;
create policy consentimento_microfone_do_titular on public.consentimentos_microfone
    for select to authenticated using (user_id = (select auth.uid()));

alter table public.sleep_data
    add column respiracao_estado text,
    add column respiracao_rpm double precision,
    add column respiracao_fonte text,
    add constraint sleep_data_respiracao_valida check (
        (respiracao_estado is null and respiracao_rpm is null and respiracao_fonte is null)
        or
        (respiracao_estado is not null
         and respiracao_estado in ('detectada', 'nao_detectada', 'inconclusiva')
         and respiracao_fonte is not null
         and respiracao_fonte in ('UNPROCESSED', 'VOICE_RECOGNITION', 'DEFAULT', 'MIC', 'outra', 'mista')
         and captured_at is not null and epoca_segundos is not distinct from 30
         and case when respiracao_estado = 'detectada'
                  then respiracao_rpm is not null and respiracao_rpm between 9 and 24
                  else respiracao_rpm is null end)
    );

create function public.versao_do_consentimento_microfone()
returns text language sql immutable set search_path = ''
as $$ select 'microfone-v1'::text $$;

create function public.consentir_microfone(p_versao text)
returns jsonb language plpgsql security definer set search_path = ''
as $$
declare
    v_dono uuid := auth.uid();
    v_aceite uuid;
begin
    if v_dono is null or not exists (
        select 1 from public.profiles p where p.id = v_dono
          and p.consentimento_saude_versao = public.versao_do_consentimento()
    ) then
        raise insufficient_privilege using message = 'consentimento_movimento_pendente';
    end if;
    if p_versao is distinct from public.versao_do_consentimento_microfone() then
        raise check_violation using message = 'versao_microfone_desatualizada';
    end if;
    insert into public.consentimentos_microfone (user_id, versao)
        values (v_dono, p_versao)
    on conflict (user_id) do update
        set aceite = excluded.aceite, versao = excluded.versao,
            aceito_em = excluded.aceito_em, revogado_em = null
        where consentimentos_microfone.revogado_em is not null
           or consentimentos_microfone.versao <> excluded.versao;
    select c.aceite into v_aceite from public.consentimentos_microfone c where c.user_id = v_dono;
    return pg_catalog.jsonb_build_object('aceite', v_aceite, 'versao', p_versao);
end;
$$;

create function public.revogar_microfone(p_apagar boolean)
returns integer language plpgsql security definer set search_path = ''
as $$
declare
    v_dono uuid := auth.uid();
    v_apagadas integer := 0;
begin
    if v_dono is null then raise insufficient_privilege; end if;

    -- Mesmo bloqueio do aceite na ingestão. A revogação e a remoção dos
    -- campos acontecem juntas, inclusive se havia um envio em andamento.
    perform 1 from public.consentimentos_microfone c where c.user_id = v_dono for update;
    update public.consentimentos_microfone set revogado_em = now()
        where user_id = v_dono and revogado_em is null;
    if p_apagar then
        update public.sleep_data
           set respiracao_estado = null, respiracao_rpm = null, respiracao_fonte = null
         where user_id = v_dono and respiracao_estado is not null;
        get diagnostics v_apagadas = row_count;
    end if;
    return v_apagadas;
end;
$$;

revoke all on function public.versao_do_consentimento_microfone() from public, anon;
revoke all on function public.consentir_microfone(text) from public, anon;
revoke all on function public.revogar_microfone(boolean) from public, anon;
grant execute on function public.versao_do_consentimento_microfone() to authenticated;
grant execute on function public.consentir_microfone(text) to authenticated;
grant execute on function public.revogar_microfone(boolean) to authenticated;

create or replace function public.registrar_leitura_da_sessao(
    p_device_id uuid,
    p_leitura   jsonb
)
returns uuid
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
    v_dono uuid := auth.uid();
    v_id   uuid;
    v_receber boolean;
    v_tipo text;
    v_som jsonb := p_leitura->'respiracao_acustica';
begin
    if v_dono is null then
        return null;
    end if;

    -- LGPD-12: sem consentimento vigente para dado de saude, nada e tratado.
    if not exists (select 1 from public.profiles p
                    where p.id = v_dono
                      and p.consentimento_saude_versao = public.versao_do_consentimento()) then
        raise exception using errcode = 'insufficient_privilege',
            message = 'LGPD-12: consentimento para dado de saude pendente';
    end if;

    select d.receber_leituras, d.tipo into v_receber, v_tipo
      from public.devices d
     where d.id = p_device_id
       and d.user_id = v_dono
       and d.revoked_at is null
       for update of d;

    if not found then
        return null;
    end if;

    if not v_receber then
        raise exception using errcode = 'PT409', message = 'aparelho_pausado';
    end if;

    if v_som is not null then
        if v_tipo is distinct from 'celular' then
            raise check_violation using message = 'respiracao_requer_celular';
        end if;
        if jsonb_typeof(v_som) <> 'object'
           or not (v_som ?& array['aceite','estado','rpm','fonte'])
           or v_som - array['aceite','estado','rpm','fonte'] <> '{}'::jsonb
           or jsonb_typeof(v_som->'estado') <> 'string'
           or jsonb_typeof(v_som->'fonte') <> 'string'
           or jsonb_typeof(v_som->'rpm') not in ('number', 'null') then
            raise check_violation using message = 'respiracao_invalida';
        end if;
        perform 1 from public.consentimentos_microfone c
         where c.user_id = v_dono and c.revogado_em is null
           and c.versao = public.versao_do_consentimento_microfone()
           and c.aceite::text = v_som->>'aceite'
         for update;
        if not found then
            raise sqlstate 'PT403' using message = 'consentimento_microfone_pendente';
        end if;
    end if;

    -- SEC-18: a mesma recusa de `validacao.validar_captacao` (5 min de folga).
    if (p_leitura ->> 'captured_at')::timestamptz > now() + interval '5 minutes' then
        raise exception using errcode = 'check_violation',
            message = 'SEC-18: captured_at no futuro';
    end if;

    insert into public.sleep_data (
        accel_x, accel_y, accel_z,
        gyro_x,  gyro_y,  gyro_z,
        temp, movimento_total, status,
        captured_at, epoca_segundos, metodo_agregacao, amostras,
        enmo_media, enmo_desvio, enmo_max, mag_din_media, zcr, p_frac,
        g_x, g_y, g_z, fs_features,
        respiracao_estado, respiracao_rpm, respiracao_fonte,
        g_norma, calibrada, sensor,
        user_id, device_id
    ) values (
        (p_leitura ->> 'accel_x')::double precision,
        (p_leitura ->> 'accel_y')::double precision,
        (p_leitura ->> 'accel_z')::double precision,
        (p_leitura ->> 'gyro_x')::double precision,
        (p_leitura ->> 'gyro_y')::double precision,
        (p_leitura ->> 'gyro_z')::double precision,
        (p_leitura ->> 'temp')::double precision,
        (p_leitura ->> 'movimento_total')::double precision,
        (p_leitura ->> 'status')::text,
        (p_leitura ->> 'captured_at')::timestamptz,
        (p_leitura ->> 'epoca_segundos')::integer,
        (p_leitura ->> 'metodo_agregacao')::text,
        (p_leitura ->> 'amostras')::integer,
        (p_leitura ->> 'enmo_media')::double precision,
        (p_leitura ->> 'enmo_desvio')::double precision,
        (p_leitura ->> 'enmo_max')::double precision,
        (p_leitura ->> 'mag_din_media')::double precision,
        (p_leitura ->> 'zcr')::double precision,
        (p_leitura ->> 'p_frac')::double precision,
        (p_leitura ->> 'g_x')::double precision,
        (p_leitura ->> 'g_y')::double precision,
        (p_leitura ->> 'g_z')::double precision,
        (p_leitura ->> 'fs_features')::double precision,
        v_som->>'estado', (v_som->>'rpm')::double precision, v_som->>'fonte',
        (p_leitura ->> 'g_norma')::double precision,
        (p_leitura ->> 'calibrada')::boolean,
        null,
        v_dono,
        p_device_id
    )
    on conflict (device_id, captured_at, epoca_segundos)
        where captured_at is not null
        do nothing
    returning id into v_id;

    -- Reenvio da mesma época: o `on conflict` não grava e não devolve nada.
    -- Devolver nulo faria o backend responder 503 ("não persistiu") e o
    -- firmware reenviar para sempre. Devolve o id da linha que já existe: o
    -- reenvio conta como aceito, e a época sai da fila do dispositivo.
    if v_id is null then
        select s.id into v_id
          from public.sleep_data s
         where s.device_id = p_device_id
           and s.captured_at = (p_leitura ->> 'captured_at')::timestamptz
           and s.epoca_segundos = (p_leitura ->> 'epoca_segundos')::integer
         limit 1;
    end if;

    begin
        update public.devices
           set last_seen_at = now()
         where id = p_device_id;
    exception when others then
        null;
    end;

    return v_id;
end;
$$;

commit;
