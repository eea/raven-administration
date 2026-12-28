-- ===========================================================================
-- 047 — the sequence sampling point groups take their id from
--
-- The API reads nextval('sampling_point_group_id_seq') when a group is created,
-- on Groups and by "Also create a sampling point group" on Calculate, but
-- neither schema.sql nor any migration created it. On a database without it both
-- fail with "relation sampling_point_group_id_seq does not exist". Where it was
-- added by hand it is kept; it only ever moves forward, past the highest group.
-- ===========================================================================

begin;

create sequence if not exists sampling_point_group_id_seq;

select setval('sampling_point_group_id_seq',
              greatest((select last_value from sampling_point_group_id_seq),
                       (select max(group_id) from sampling_point_groups)))
 where exists (select 1 from sampling_point_groups);

insert into schema_version (version, description)
values ('4.502.47', 'sampling_point_group_id_seq, used when a sampling point group is created')
on conflict (version) do nothing;

commit;
