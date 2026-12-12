-- Apply after license_schema.sql. Rows contain only aggregate game statistics.
begin;

create table if not exists public.rune_stat_catalog (
  monster_id integer not null check (monster_id between 1 and 9999999),
  server_id integer not null check (server_id between 1 and 1000),
  observed_at bigint not null check (observed_at > 0),
  runeset jsonb not null,
  primary_effect jsonb not null,
  secondary_effect jsonb not null,
  primary key (monster_id, server_id)
);

alter table public.rune_stat_catalog enable row level security;
revoke all on public.rune_stat_catalog from public, anon, authenticated;
grant select on public.rune_stat_catalog to anon, authenticated;
drop policy if exists rune_stat_catalog_read on public.rune_stat_catalog;
create policy rune_stat_catalog_read on public.rune_stat_catalog
  for select to anon, authenticated using (true);

create or replace function public.get_rune_stat_catalog(p_monster_ids integer[], p_server_id integer)
returns setof public.rune_stat_catalog
language sql stable security invoker set search_path = ''
as $$
  select distinct on (catalog.monster_id) catalog.*
  from public.rune_stat_catalog as catalog
  where cardinality(p_monster_ids) between 1 and 200
    and catalog.monster_id = any(p_monster_ids)
  order by catalog.monster_id, (catalog.server_id = coalesce(p_server_id, 0)) desc,
    catalog.observed_at desc, catalog.server_id;
$$;

create or replace function public.put_rune_stat_catalog(p_session_token text, p_stats jsonb)
returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
  entry public.rune_stat_catalog%rowtype;
  effects jsonb;
  groups jsonb;
  stat jsonb;
  clean_groups jsonb;
  effect_key text;
begin
  if p_session_token is null or length(p_session_token) not between 16 and 256
    or p_stats is null or pg_column_size(p_stats) > 32768
    or not exists (
      select 1
      from public.license_sessions as session
      join public.licenses as license on license.id = session.license_id
      join public.activations as activation on activation.license_id = license.id
        and activation.machine_fingerprint = session.machine_fingerprint
      where session.session_token = p_session_token
        and session.expires_at > now()
        and license.status = 'active'
        and (license.expires_at is null or license.expires_at > now())
    ) then
    return false;
  end if;

  entry.monster_id := (p_stats->>'monster_id')::integer;
  entry.server_id := (p_stats->>'server_id')::integer;
  entry.observed_at := (p_stats->>'observed_at')::bigint;
  if entry.monster_id is null or entry.monster_id not between 1 and 9999999
    or entry.server_id is null or entry.server_id not between 1 and 1000
    or entry.observed_at is null or entry.observed_at not between 1 and extract(epoch from now()) + 600 then
    return false;
  end if;

  groups := p_stats->'runeset';
  if jsonb_typeof(groups) is distinct from 'array' then return false; end if;
  if jsonb_array_length(groups) not between 1 and 24 then return false; end if;
  entry.runeset := '[]'::jsonb;
  for stat in select value from jsonb_array_elements(groups) loop
    effects := stat->'set_list';
    if jsonb_typeof(effects) is distinct from 'array' then return false; end if;
    if jsonb_array_length(effects) not between 1 and 3
      or exists (select 1 from jsonb_array_elements(effects) as id(value)
        where jsonb_typeof(id.value) <> 'number' or id.value::text !~ '^[1-9][0-9]?$')
      or jsonb_typeof(stat->'count') is distinct from 'number'
      or stat->>'count' !~ '^[1-9][0-9]{0,8}$' then return false; end if;
    entry.runeset := entry.runeset || jsonb_build_array(jsonb_build_object('set_list', effects, 'count', stat->'count'));
  end loop;

  foreach effect_key in array array['primary_effect', 'secondary_effect'] loop
    effects := p_stats->effect_key;
    if jsonb_typeof(effects) is distinct from 'array' then return false; end if;
    if jsonb_array_length(effects) > 100 then return false; end if;
    clean_groups := '[]'::jsonb;
    for stat in select value from jsonb_array_elements(effects) loop
      if jsonb_typeof(stat->'slot_id') is distinct from 'number' or stat->>'slot_id' !~ '^[1-6]$'
        or jsonb_typeof(stat->'effect_id') is distinct from 'number' or stat->>'effect_id' !~ '^[1-9][0-9]?$'
        or jsonb_typeof(stat->'count') is distinct from 'number' or stat->>'count' !~ '^[1-9][0-9]{0,8}$'
        then return false; end if;
      clean_groups := clean_groups || jsonb_build_array(jsonb_build_object(
        'slot_id', stat->'slot_id', 'effect_id', stat->'effect_id', 'count', stat->'count'));
    end loop;
    if effect_key = 'primary_effect' then entry.primary_effect := clean_groups;
    else entry.secondary_effect := clean_groups; end if;
  end loop;

  insert into public.rune_stat_catalog as current_row values (entry.*)
    on conflict (monster_id, server_id) do update set
      observed_at = excluded.observed_at, runeset = excluded.runeset,
      primary_effect = excluded.primary_effect, secondary_effect = excluded.secondary_effect
    where excluded.observed_at > current_row.observed_at;
  return true;
exception when invalid_text_representation or numeric_value_out_of_range then
  return false;
end;
$$;

revoke all on function public.get_rune_stat_catalog(integer[], integer) from public, anon, authenticated;
revoke all on function public.put_rune_stat_catalog(text, jsonb) from public, anon, authenticated;
grant execute on function public.get_rune_stat_catalog(integer[], integer) to anon, authenticated;
grant execute on function public.put_rune_stat_catalog(text, jsonb) to anon, authenticated;

commit;
