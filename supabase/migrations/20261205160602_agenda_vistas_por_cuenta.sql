create table public.agenda_vistas (
  user_id uuid primary key references auth.users(id) on delete cascade,
  vista text not null check (vista in ('lista', 'una', 'cal')),
  revision bigint not null check (revision between 1 and 9007199254740991)
);

alter table public.agenda_vistas enable row level security;
revoke all on public.agenda_vistas from public, anon, authenticated;
grant select, insert, update (vista, revision, user_id) on public.agenda_vistas to authenticated;

create policy agenda_vista_propia on public.agenda_vistas
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Las copias anteriores a la sincronización usan revisión 1. La primera que
-- llegó se conserva en caso de empate, incluso con dos dispositivos sin red.
create function public.agenda_vista_conservar() returns trigger
  language plpgsql security invoker set search_path = '' as $$
begin
  if new.revision <= old.revision then
    return old;
  end if;
  return new;
end;
$$;
revoke all on function public.agenda_vista_conservar() from public, anon, authenticated;
create trigger agenda_vista_revision before update on public.agenda_vistas
  for each row execute function public.agenda_vista_conservar();
