-- Estúdio 8-Bit — Supabase schema
-- Execute no SQL Editor do projeto Supabase.

create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  created_at timestamptz not null default now()
);

create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  topic text not null check (char_length(topic) between 3 and 500),
  duration_seconds integer not null check (
    duration_seconds between 10 and 600 and duration_seconds % 10 = 0
  ),
  aspect_ratio text not null default '9:16'
    check (aspect_ratio in ('9:16', '16:9', '1:1')),
  status text not null default 'in_progress'
    check (status in ('in_progress', 'needs_revision', 'ready_for_export')),
  current_stage text not null default 'script'
    check (current_stage in ('script', 'images', 'video_voice', 'final_review', 'completed')),
  approved_stages text[] not null default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists projects_owner_created_idx
  on public.projects(owner_id, created_at desc);

alter table public.profiles enable row level security;
alter table public.projects enable row level security;

create policy "Users can read own profile"
  on public.profiles for select
  using (auth.uid() = id);

create policy "Users can update own profile"
  on public.profiles for update
  using (auth.uid() = id)
  with check (auth.uid() = id);

create policy "Users can read own projects"
  on public.projects for select
  using (auth.uid() = owner_id);

create policy "Users can create own projects"
  on public.projects for insert
  with check (auth.uid() = owner_id);

create policy "Users can update own projects"
  on public.projects for update
  using (auth.uid() = owner_id)
  with check (auth.uid() = owner_id);

create policy "Users can delete own projects"
  on public.projects for delete
  using (auth.uid() = owner_id);

-- Criar perfil automaticamente no cadastro.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, display_name)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'name', 'Criador'));
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();
