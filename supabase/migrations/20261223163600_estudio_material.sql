-- El material de lectura pertenece a una cuenta. El progreso se sincroniza
-- con el resto de Estudio sin descargar el libro al abrir la aplicación.
create table public.estudio_material (
  user_id uuid not null references auth.users(id) on delete cascade,
  curso text not null check (curso ~ '^[a-z0-9_-]{1,60}$'),
  clave text not null check (clave ~ '^[a-z0-9_-]{1,40}$'),
  contenido text not null check (octet_length(contenido) between 1 and 1048576),
  primary key (user_id, curso, clave)
);
alter table public.estudio_material enable row level security;
revoke all on public.estudio_material from public, anon, authenticated;
grant select on public.estudio_material to authenticated;
create policy solo_lectura_material_propio on public.estudio_material
  for select to authenticated using ((select auth.uid()) = user_id);
