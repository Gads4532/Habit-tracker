-- Círculo por invitación. Sin lecturas de estados, correo, diario ni agenda.
create schema pt_privado;
revoke all on schema pt_privado from public, anon, authenticated;
create table pt_privado.perfiles (
  id uuid primary key default gen_random_uuid(),
  cuenta uuid not null unique references auth.users(id) on delete cascade,
  codigo uuid not null unique default gen_random_uuid(),
  nombre text not null check(length(btrim(nombre)) between 1 and 32),
  puntos smallint check(puntos between 0 and 100)
);
create table pt_privado.contactos (
  emisor uuid references pt_privado.perfiles on delete cascade,
  receptor uuid references pt_privado.perfiles on delete cascade,
  aceptado boolean not null default false,
  primary key(emisor,receptor), check(emisor<>receptor)
);
create unique index pareja_unica on pt_privado.contactos (least(emisor,receptor),greatest(emisor,receptor));
create index contactos_recibe on pt_privado.contactos(receptor);
create table pt_privado.bloqueos (
  emisor uuid references pt_privado.perfiles on delete cascade,
  receptor uuid references pt_privado.perfiles on delete cascade,
  primary key(emisor,receptor), check(emisor<>receptor)
);
create index bloqueos_recibe on pt_privado.bloqueos(receptor);
create table pt_privado.mensajes (
  id uuid primary key default gen_random_uuid(),
  autor uuid not null references pt_privado.perfiles on delete cascade,
  fecha timestamptz not null default now(),
  contenido jsonb not null check(jsonb_typeof(contenido)='object' and octet_length(contenido::text)<=8192),
  cantidad int not null default 0 check(cantidad in (0,2,3,4))
);
create index mensajes_autor on pt_privado.mensajes(autor,fecha desc);
create table pt_privado.reacciones (
  mensaje uuid references pt_privado.mensajes on delete cascade,
  persona uuid references pt_privado.perfiles on delete cascade,
  gusta boolean not null default false,
  voto smallint check(voto between 0 and 3),
  primary key(mensaje,persona)
);
create index reacciones_persona on pt_privado.reacciones(persona);
alter table pt_privado.perfiles enable row level security;
alter table pt_privado.contactos enable row level security;
alter table pt_privado.bloqueos enable row level security;
alter table pt_privado.mensajes enable row level security;
alter table pt_privado.reacciones enable row level security;
revoke all on all tables in schema pt_privado from public, anon, authenticated;

-- El cliente nunca recibe identificadores de autenticación ni la identidad de votantes.
create function pt_privado.operar(accion text, datos jsonb) returns jsonb
language plpgsql security definer set search_path = pg_catalog, pt_privado, pg_temp
as $$
declare
  usuario uuid := auth.uid();
  yo uuid;
  otro uuid;
  msg uuid;
  contactos_activos uuid[];
  texto jsonb;
  n integer;
  seleccion integer;
  vacio constant jsonb := '{"yo":null,"amigos":[],"solicitudes":[],"mensajes":[],"bloqueados":[]}';
begin
  if usuario is null then raise exception 'Inicia sesión.'; end if;
  if accion is null or datos is null or jsonb_typeof(datos)<>'object' or octet_length(datos::text)>9000 then
    raise exception 'Solicitud no válida.';
  end if;
  if accion='perfil' then
    if coalesce(length(btrim(datos->>'nombre')),0) not between 1 and 32 then raise exception 'Revisa el apodo.'; end if;
    insert into perfiles(cuenta,nombre,puntos)
      values(usuario,btrim(datos->>'nombre'),case when datos->>'visible'='true' then (datos->>'puntos')::smallint end)
      on conflict (cuenta) do update set nombre=excluded.nombre,puntos=excluded.puntos;
  end if;
  select id into yo from perfiles where cuenta=usuario for update;
  if yo is null then
    if accion='ver' then return vacio; end if;
    raise exception 'Primero crea tu perfil.';
  end if;
  if accion='salir' then delete from perfiles where id=yo; return vacio; end if;
  if accion='invitar' then
    select id into otro from perfiles where codigo=(datos->>'codigo')::uuid;
    if otro is null or otro=yo or exists(select from bloqueos where
      (emisor=yo and receptor=otro) or (emisor=otro and receptor=yo)) then
      raise exception 'No se pudo enviar la solicitud.';
    end if;
    if (select count(*) from contactos where emisor=yo and not aceptado)>=40 then raise exception 'Ya hay 40 solicitudes pendientes.'; end if;
    insert into contactos values(yo,otro,false) on conflict do nothing;
    if not found then raise exception 'Ya hay un contacto o una solicitud pendiente.'; end if;
  elsif accion in ('quitar','aceptar','bloquear','desbloquear') then
    otro:=(datos->>'id')::uuid;
    if accion='desbloquear' then
      delete from bloqueos where emisor=yo and receptor=otro;
    elsif accion='aceptar' then
      update contactos set aceptado=true where emisor=otro and receptor=yo and not aceptado and
        not exists(select from bloqueos where (emisor=yo and receptor=otro) or (emisor=otro and receptor=yo));
      if not found then raise exception 'La invitación ya no está disponible.'; end if;
    else
      delete from contactos where (emisor=yo and receptor=otro) or (emisor=otro and receptor=yo);
      if not found then raise exception 'El contacto ya no está disponible.'; end if;
      if accion='bloquear' then insert into bloqueos values(yo,otro) on conflict do nothing; end if;
      delete from reacciones r using mensajes m where r.mensaje=m.id and
        ((r.persona=yo and m.autor=otro) or (r.persona=otro and m.autor=yo));
    end if;
  elsif accion='publicar' then
    if exists(select from mensajes where autor=yo and fecha>now()-interval '3 seconds') then
      raise exception 'Espera tres segundos antes de volver a publicar.';
    end if;
    texto:=datos->'contenido';
    if coalesce(length(btrim(texto->>'texto')),0) not between 1 and 1200 or jsonb_typeof(texto->'texto')<>'string' then
      raise exception 'Revisa la publicación.';
    end if;
    n:=0;
    if texto?'opciones' then
      n:=jsonb_array_length(texto->'opciones');
      if n not between 2 and 4 or exists(select from jsonb_array_elements(texto->'opciones') e where
        jsonb_typeof(e)<>'string' or length(btrim(e#>>'{}')) not between 1 and 120) then
        raise exception 'Revisa las opciones de la encuesta.';
      end if;
    end if;
    insert into mensajes(autor,contenido,cantidad) values(yo,texto,n);
  elsif accion='borrar' then
    delete from mensajes where autor=yo and id=(datos->>'id')::uuid;
    if not found then raise exception 'No se encontró la publicación.'; end if;
  elsif accion not in ('like','votar','perfil','ver') then raise exception 'Acción desconocida.';
  end if;
  select coalesce(array_agg(case when emisor=yo then receptor else emisor end),'{}'::uuid[])
    into contactos_activos from contactos where aceptado and yo in (emisor,receptor);
  if accion in ('like','votar') then
    msg:=(datos->>'id')::uuid;
    select cantidad into n from mensajes where id=msg and (autor=yo or autor=any(contactos_activos));
    if not found then raise exception 'La publicación no está disponible.'; end if;
    if accion='like' then
      insert into reacciones as r(mensaje,persona,gusta) values(msg,yo,true)
        on conflict(mensaje,persona) do update set gusta=not r.gusta;
    else
      seleccion:=(datos->>'voto')::integer;
      if seleccion is null or seleccion<0 or seleccion>=n then raise exception 'Opción no válida.'; end if;
      insert into reacciones(mensaje,persona,voto) values(msg,yo,seleccion)
        on conflict(mensaje,persona) do update set voto=excluded.voto;
    end if;
  end if;
  return jsonb_build_object(
    'yo',(select jsonb_build_object('id',id,'nombre',nombre,'codigo',codigo,'visible',puntos is not null,'puntos',puntos) from perfiles where id=yo),
    'amigos',coalesce((select jsonb_agg(jsonb_build_object('id',id,'nombre',nombre,'puntos',puntos) order by nombre) from perfiles where id=any(contactos_activos)),'[]'),
    'solicitudes',coalesce((select jsonb_agg(jsonb_build_object('id',p.id,'nombre',p.nombre)) from perfiles p join contactos c on p.id=c.emisor where c.receptor=yo and not c.aceptado),'[]'),
    'bloqueados',coalesce((select jsonb_agg(jsonb_build_object('id',p.id,'nombre',p.nombre)) from perfiles p join bloqueos b on p.id=b.receptor where b.emisor=yo),'[]'),
    'mensajes',coalesce((select jsonb_agg(jsonb_build_object(
      'id',m.id,'fecha',m.fecha,'autor',m.autor,'nombre',p.nombre,'contenido',m.contenido,
      'like',exists(select from reacciones where mensaje=m.id and persona=yo and gusta),
      'likes',(select count(*) from reacciones where mensaje=m.id and gusta),
      'voto',coalesce((select voto from reacciones where mensaje=m.id and persona=yo),-1),
      'votos',array(select (select count(*) from reacciones where mensaje=m.id and voto=i) from generate_series(0,m.cantidad-1) i order by i)
    ) order by m.fecha desc) from
      (select * from mensajes where autor=yo or autor=any(contactos_activos) order by fecha desc limit 80) m
      join perfiles p on p.id=m.autor),'[]'));
end;
$$;
revoke all on function pt_privado.operar(text,jsonb) from public, anon, authenticated;
grant usage on schema pt_privado to authenticated;
grant execute on function pt_privado.operar(text,jsonb) to authenticated;
create function public.pt_circulo(accion text,datos jsonb) returns jsonb
language sql security invoker set search_path='' as $$select pt_privado.operar(accion,datos)$$;
revoke all on function public.pt_circulo(text,jsonb) from public, anon, authenticated;
grant execute on function public.pt_circulo(text,jsonb) to authenticated;
