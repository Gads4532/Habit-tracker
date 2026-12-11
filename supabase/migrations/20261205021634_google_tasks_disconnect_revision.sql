create or replace function habit_connections.google_tasks_connection(
  p_owner uuid, p_action text, p_version uuid, p_token text, p_scope text
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  link habit_connections.google_tasks%rowtype;
  stored_secret_id uuid;
begin
  if p_owner is null or p_action is null or p_action not in
    ('status','read','connect','rotate','check','begin_disconnect','clear') then
    raise exception 'Invalid connection request';
  end if;
  if p_action not in ('status','read') then
    perform pg_advisory_xact_lock(hashtextextended('google_tasks:' || p_owner::text, 0));
  end if;
  select * into link from habit_connections.google_tasks where owner_id = p_owner;
  if p_action <> 'status' and link.version is distinct from p_version then
    return '{"conflict":true}';
  end if;
  if p_action in ('connect','rotate','check','read') and link.disconnecting then
    return '{"conflict":true}';
  end if;
  if p_action in ('read','check','rotate') and link.secret_id is null then
    return '{"missing":true}';
  end if;
  if p_action = 'begin_disconnect' and link.secret_id is null then
    insert into habit_connections.google_tasks(owner_id) values (p_owner)
    on conflict(owner_id) do update set version = gen_random_uuid() returning * into link;
  end if;
  if p_action in ('read','begin_disconnect') and link.secret_id is not null then
    if p_action = 'begin_disconnect' then
      update habit_connections.google_tasks set disconnecting = true where owner_id = p_owner;
    end if;
    return (select jsonb_build_object('token', decrypted_secret, 'scope',link.scope)
            from vault.decrypted_secrets where id = link.secret_id);
  elsif p_action in ('connect','rotate') then
    if p_token is null or length(p_token) not between 1 and 8192
       or p_scope is null or length(p_scope) > 4096 then
      raise exception 'Invalid Google credential';
    end if;
    if link.secret_id is null then
      stored_secret_id := vault.create_secret(p_token);
    else
      stored_secret_id := link.secret_id;
      perform vault.update_secret(stored_secret_id, p_token);
    end if;
    insert into habit_connections.google_tasks(owner_id, secret_id, scope)
    values (p_owner, stored_secret_id, p_scope)
    on conflict(owner_id) do update set secret_id = excluded.secret_id, scope = excluded.scope,
      version = gen_random_uuid(), disconnecting = false returning * into link;
  elsif p_action = 'clear' and link.secret_id is not null then
    stored_secret_id := link.secret_id;
    update habit_connections.google_tasks set secret_id = null, scope = '', disconnecting = false,
      version = gen_random_uuid() where owner_id = p_owner returning * into link;
    delete from vault.secrets where id = stored_secret_id;
  end if;
  return jsonb_build_object('connected',link.secret_id is not null, 'version',link.version,
    'scope',coalesce(link.scope,''), 'disconnecting',coalesce(link.disconnecting,false));
end;
$$;
