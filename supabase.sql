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

-- Historique des codes créés (page Admin). À coller aussi une fois, même si la table du dessus existe déjà.
create table if not exists codes_crees (
  code text primary key,
  client text,
  debut date,
  fin date,
  bloque boolean default false,
  cree_le timestamptz default now()
);
alter table codes_crees add column if not exists bloque boolean default false;
alter table codes_crees enable row level security;

-- Appareils qui ont ouvert chaque code (page Admin : partage d'un code)
create table if not exists codes_appareils (
  code text,
  appareil text,
  premiere timestamptz default now(),
  derniere timestamptz default now(),
  primary key (code, appareil)
);
alter table codes_appareils enable row level security;
