-- ===========================================================================
-- 042 — site-wide palette settings
--
-- default_palette: the palette a browser gets when the user has not picked one
--   (NULL = the client's built-in default, graphite). No FK: the palettes are
--   defined in the client (helpers/palette.js, assets/palettes.css), which falls
--   back to its default for an id it does not know.
-- show_palette_switcher: false hides the palette swatches and makes everyone use
--   default_palette. A user's earlier choice stays in their browser and comes back
--   if the switcher is shown again.
--
-- Read without login from GET /api/misc/settings/appearance (the login page is
-- themed too); edited on Misc -> Settings.
-- ===========================================================================

begin;

alter table settings add column if not exists default_palette varchar(32);
alter table settings add column if not exists show_palette_switcher boolean not null default true;

insert into schema_version (version, description)
values ('4.502.42', 'settings.default_palette and settings.show_palette_switcher')
on conflict (version) do nothing;

commit;
