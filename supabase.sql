-- À coller une seule fois dans Supabase : SQL Editor > New query > Run
create table if not exists codes_utilises (
  code text primary key,
  jeton text unique not null,
  session text,
  fin date,
  cree_le timestamptz default now(),
  active_le timestamptz default now()
);
-- Personne d'autre que l'appli (clé service_role) ne peut lire ou écrire la table
alter table codes_utilises enable row level security;
