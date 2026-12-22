-- ===========================================================================
-- 046 — column widths from the online AQR3 v5.02 guide; ResultEncoding 'zone'
--
-- Several columns were sized from the older June 2026 xlsx, or narrower still,
-- so Raven refused values the online guide (eeadata.github.io, authoritative)
-- allows, or failed with a 500 when one arrived:
--
--   SRS_02 SRSId, SRS_03 / SRI_02 / SRE_02 SRSApplicationId   50 -> 100
--   SPP_02 ProcessId                                         100 -> 150
--   STA_07 StationNationalCode                                20 -> 50
--   AUT_08 AuthorityAddress                                  255 -> 500
--   DOC_06 DocumentOriginalURL                               100 -> 250
--   MRE_11 / SRE_04 GeoTiffAttachment                        100 -> 250
--
-- Widening a varchar rewrites nothing and keeps every value. No view depends on
-- these columns (the materialised views read observations only).
--
-- ResultEncoding (MOE_06): the guide's MOE data management rules say a single
-- value for a zone, usually from an objective estimation, uses 'zone'. The
-- vocabulary was seeded with inline and external only, so the Models form,
-- which requires a value, could not record it. SRS has no zone encoding; its
-- form keeps offering inline and external only.
-- ===========================================================================

begin;

alter table spatial_representativeness alter column srs_id type varchar(100);
alter table spatial_representativeness alter column srs_application_id type varchar(100);
alter table srs_inline alter column srs_application_id type varchar(100);
alter table srs_external alter column srs_application_id type varchar(100);

alter table processes alter column id type varchar(150);
alter table stations alter column station_national_code type varchar(50);
alter table authorities alter column authority_address type varchar(500);
alter table documents alter column document_original_url type varchar(250);
alter table moe_result_external alter column geotiff_attachment type varchar(250);
alter table srs_external alter column geotiff_attachment type varchar(250);

comment on column documents.document_original_url is 'AQR3 DOC_06 DocumentOriginalURL. Where the document is published: a URL the user gives, or the permanent public URL Raven serves an uploaded PDF at (/api/public/documents/<token>.pdf). varchar(250) per the online guide; the API refuses longer values rather than truncating.';

insert into eea_resultencoding (id, label, notation, uri)
values ('zone', 'Zone (one value for the zone)', 'zone',
        'http://dd.eionet.europa.eu/vocabulary/aq/resultencoding/zone')
on conflict do nothing;

insert into schema_version (version, description)
values ('4.502.46', 'column widths from the online AQR3 guide (SRS ids, ProcessId, national code, address, URLs); ResultEncoding zone')
on conflict (version) do nothing;

commit;
