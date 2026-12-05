create schema if not exists vault;
create extension if not exists supabase_vault with schema vault;

create schema if not exists habit_connections;
revoke all on schema habit_connections from public, anon, authenticated;
grant usage on schema habit_connections to service_role;

create table habit_connections.notion (
  owner_id uuid primary key references auth.users(id) on delete cascade,
  secret_id uuid unique references vault.secrets(id),
  config jsonb not null check (jsonb_typeof(config) = 'object'),
  version uuid not null default gen_random_uuid()
);
alter table habit_connections.notion enable row level security;
revoke all on habit_connections.notion from public, anon, authenticated;

-- Clean up the encrypted secret on disconnect and on deletion of the app account.
create function habit_connections.delete_notion_secret()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  delete from vault.secrets where id = old.secret_id;
  return null;
end;
$$;
revoke all on function habit_connections.delete_notion_secret() from public, anon, authenticated;
create trigger delete_notion_secret after delete or update of secret_id on habit_connections.notion
for each row execute function habit_connections.delete_notion_secret();

-- Callable only by the authenticated Edge Function via the service role. The
-- Edge Function obtains p_owner from Auth and never takes it from the caller.
create function habit_connections.notion_connection(
  p_owner uuid, p_action text, p_version uuid, p_config jsonb, p_token text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  current_link habit_connections.notion%rowtype;
  secret uuid;
  absent constant jsonb := '{"connected":false,"config":{},"version":null}';
begin
  if p_owner is null or p_action is null or p_action not in ('status','read','connect','update','disconnect') then
    raise exception 'Invalid connection request';
  end if;
  -- Serialize writers even when this is the first connection (no row to lock).
  if p_action not in ('status', 'read') then
    perform pg_advisory_xact_lock(hashtextextended(p_owner::text, 0));
  end if;
  select * into current_link from habit_connections.notion where owner_id = p_owner;
  if p_action = 'read' then
    return (select jsonb_build_object('token', decrypted_secret)
            from vault.decrypted_secrets where id = current_link.secret_id);
  end if;
  if p_action <> 'status' then
    if current_link.version is distinct from p_version then
      return '{"conflict":true}';
    end if;
    if p_action = 'disconnect' then
      -- Keep a revision without a credential. An old connect request cannot
      -- restore a link that another device has deliberately disconnected.
      insert into habit_connections.notion(owner_id, secret_id, config)
      values (p_owner, null, '{}')
      on conflict (owner_id) do update set secret_id = null, config = '{}', version = excluded.version
      returning * into current_link;
      return jsonb_build_object('connected', false, 'version', current_link.version, 'config', current_link.config);
    end if;
    if jsonb_typeof(p_config) is distinct from 'object' or octet_length(p_config::text) > 65536 then
      raise exception 'Invalid connection settings';
    end if;
    if p_action = 'connect' then
      if p_token is null or length(p_token) not between 1 and 2048 then
        raise exception 'Missing integration credential';
      end if;
      if current_link.secret_id is null then
        secret := vault.create_secret(p_token);
        insert into habit_connections.notion(owner_id, secret_id, config)
        values (p_owner, secret, p_config)
        on conflict (owner_id) do update set secret_id = excluded.secret_id, config = excluded.config, version = excluded.version
        returning * into current_link;
      else
        perform vault.update_secret(current_link.secret_id, p_token);
        update habit_connections.notion set config = p_config, version = gen_random_uuid()
        where owner_id = p_owner returning * into current_link;
      end if;
    else
      if current_link.secret_id is null then return '{"conflict":true}'; end if;
      update habit_connections.notion set config = p_config, version = gen_random_uuid()
      where owner_id = p_owner returning * into current_link;
    end if;
  end if;
  if current_link.owner_id is null then return absent; end if;
  return jsonb_build_object('connected', current_link.secret_id is not null, 'version', current_link.version, 'config', current_link.config);
end;
$$;
revoke all on function habit_connections.notion_connection(uuid,text,uuid,jsonb,text) from public, anon, authenticated;
grant execute on function habit_connections.notion_connection(uuid,text,uuid,jsonb,text) to service_role;

create function public.notion_connection(
  p_owner uuid, p_action text, p_version uuid default null,
  p_config jsonb default '{}', p_token text default null
) returns jsonb language sql security invoker set search_path = '' as $$
  select habit_connections.notion_connection(p_owner,p_action,p_version,p_config,p_token);
$$;
revoke all on function public.notion_connection(uuid,text,uuid,jsonb,text) from public, anon, authenticated;
grant execute on function public.notion_connection(uuid,text,uuid,jsonb,text) to service_role;
