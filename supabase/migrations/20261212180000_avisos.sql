-- El rol del cliente solo conoce la clave pública VAPID y sus propios dispositivos.
create extension if not exists pg_cron;
create extension if not exists pg_net with schema extensions;
create table public.op_push_config (
  id boolean primary key default true check (id),
  cron_hash text not null,
  public_key text,
  private_key text
);
alter table public.op_push_config enable row level security;
revoke all on public.op_push_config from public, anon, authenticated;
grant select(public_key) on public.op_push_config to authenticated;
grant select, update on public.op_push_config to service_role;
create policy clave_publica on public.op_push_config for select to authenticated using (true);

create table public.op_push_devices (
  endpoint text primary key check (length(endpoint) between 20 and 2048 and endpoint like 'https://%'),
  user_id uuid not null references auth.users(id) on delete cascade,
  p256dh text not null check (length(p256dh) between 80 and 100),
  auth text not null check (length(auth) between 20 and 32),
  tz text not null check (length(tz) <= 64),
  prefs jsonb not null check (jsonb_typeof(prefs) = 'object' and octet_length(prefs::text) < 4096),
  ultimo timestamptz not null default now()
);
create index op_push_usuario on public.op_push_devices(user_id);
create index op_push_turno on public.op_push_devices(ultimo);
alter table public.op_push_devices enable row level security;
revoke all on public.op_push_devices from public, anon, authenticated;
grant select, insert, update, delete on public.op_push_devices to authenticated, service_role;
create policy mis_avisos on public.op_push_devices for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

do $$
declare clave text := encode(extensions.gen_random_bytes(32),'hex');
begin
  perform vault.create_secret(clave, 'op_avisos_cron');
  insert into public.op_push_config(cron_hash) values (encode(extensions.digest(clave,'sha256'),'hex'));
end $$;

-- Sin llamadas cuando no hay suscripciones. El secreto nunca aparece en el texto del trabajo.
select cron.schedule('op_avisos', '* * * * *', $cron$
  select net.http_post(
    url := 'https://vqxtxzmtrgsitgsxtvif.supabase.co/functions/v1/avisos',
    headers := jsonb_build_object('Content-Type','application/json','x-op-cron',
      (select decrypted_secret from vault.decrypted_secrets where name='op_avisos_cron')),
    body := '{}'::jsonb, timeout_milliseconds := 55000)
  where exists (select 1 from public.op_push_devices)
     or exists (select 1 from public.op_push_config where public_key is null);
$cron$);
