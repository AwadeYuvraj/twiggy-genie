-- Twiggy Genie database (Postgres). Every rule that must never fail has a constraint here too.
create type diet_t as enum ('veg','jain','eggetarian','nonveg');
create type veg_t as enum ('veg','egg','nonveg');

create table users (
  id uuid primary key default gen_random_uuid(),
  email text unique,                       -- null for users made by /api/eval/token
  password_hash text,                      -- argon2id
  is_eval boolean not null default false,
  guest boolean not null default false,    -- looking around on the website: may fill a cart, not order
  created_at timestamptz not null default now(),
  check (is_eval or (email is not null and password_hash is not null))
);
create table profiles (
  user_id uuid primary key references users on delete cascade,
  name text not null default '',
  city text not null,
  address text not null,
  lat double precision not null,
  lng double precision not null,
  diet diet_t not null,
  allergens text[] not null default '{}',
  budget integer not null default 500 check (budget > 0),
  version integer not null default 1       -- goes up on every edit, which cancels open confirmations
);
create table tokens (                      -- web sessions and MCP bearer tokens
  hash bytea primary key,                  -- sha256 of the token; the token itself is never stored
  user_id uuid not null references users on delete cascade,
  kind text not null check (kind in ('web','mcp')),
  expires_at timestamptz not null
);

create table restaurants (                 -- 120 rows from the dataset
  id text primary key,                     -- R001 to R120, unchanged
  name text not null, city text not null, cuisine text not null,
  description text not null,               -- untrusted: never returned by a tool
  lat double precision not null, lng double precision not null,
  rating numeric(2,1) not null, open_hours text not null,
  is_open boolean not null, price_band smallint not null
);
create index on restaurants (city, is_open);
create table dishes (                      -- 3,000 rows from the dataset
  id text primary key,                     -- D0001 to D3000, unchanged
  restaurant_id text not null references restaurants,
  name text not null, veg_type veg_t not null, jain_friendly boolean not null,
  spice_level smallint not null check (spice_level between 0 and 5),
  allergens text[] not null,               -- dataset values plus known gaps, such as fish
  price integer not null check (price > 0),
  prep_minutes smallint not null, rating numeric(2,1) not null
);
create index on dishes (restaurant_id);

create table carts (
  user_id uuid primary key references users on delete cascade,
  restaurant_id text references restaurants,
  spend_limit integer,                     -- "under 300", said in this request
  version integer not null default 1       -- goes up on every edit
);
create table cart_items (
  user_id uuid not null references carts on delete cascade,
  dish_id text not null references dishes,
  for_person text not null default '',     -- a friend in a group order, or empty for the user
  quantity smallint not null check (quantity between 1 and 50),
  primary key (user_id, dish_id, for_person)
);
create table confirmations (
  id text primary key,                     -- random, returned by preview_order
  user_id uuid not null references users on delete cascade,
  cart_version integer not null,
  profile_version integer not null,
  total integer not null,
  is_second_yes boolean not null default false,  -- needed above 2,000
  expires_at timestamptz not null,
  used_at timestamptz
);
create table orders (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users on delete cascade,
  restaurant_id text not null references restaurants,
  confirmation_id text not null unique references confirmations,  -- no order without one, never two
  total integer not null check (total > 0),
  address text not null, eta_minutes integer not null,
  placed_at timestamptz not null default now(),  -- status is worked out from this time
  cancelled_at timestamptz,
  stars smallint check (stars between 1 and 5)
);
create index on orders (user_id, placed_at desc);
create table order_items (                 -- copies name and price, so history never changes
  order_id uuid not null references orders on delete cascade,
  dish_id text not null references dishes,
  for_person text not null default '',
  name text not null, price integer not null, quantity smallint not null,
  primary key (order_id, dish_id, for_person)
);
create table groups (                      -- one shared link to add dishes to the host's cart
  code text primary key,                   -- random, part of the link
  host_id uuid not null references users on delete cascade,
  restaurant_id text not null references restaurants,
  order_id uuid references orders on delete cascade,  -- filled in once the host has ordered
  created_at timestamptz not null default now()
);
create unique index one_open_group on groups (host_id) where order_id is null;
create table group_members (
  code text not null references groups on delete cascade,
  user_id uuid not null references users on delete cascade,
  name text not null,                      -- marks this friend's lines in the cart
  joined_at timestamptz not null default now(),
  primary key (code, user_id),
  unique (code, name)
);
create table messages (
  id bigint generated always as identity primary key,
  user_id uuid not null references users on delete cascade,
  role text not null, content jsonb not null,
  created_at timestamptz not null default now()
);
create index on messages (user_id, id);
