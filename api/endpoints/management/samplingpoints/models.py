from core.base_model import RavenBaseModel
from typing import Optional
from pydantic import field_validator, model_validator
from core.reporting.aqr3.yesno import YesNoNARequired


# SamplingPointCategory (aq/samplingpointcategory) -> distances that must be filled.
# Mirrored in client/src/views/management/samplingpoints/pageOptions.js.
_EMISSION_SOURCE = (('emission_source_distance', 'Emission source distance'),)
REQUIRED_DISTANCES = {
    'traffic': (('building_distance', 'Building distance'), ('kerb_distance', 'Kerb distance')),
    'industrial': _EMISSION_SOURCE,
    'port': _EMISSION_SOURCE,
    'airport': _EMISSION_SOURCE,
}


class SamplingPointsModel(RavenBaseModel):
    # AQR3 SPO_02 AssessmentMethodId. Left empty on insert, the route generates
    # SPO_<StationEoICode>_<PollutantId, 4 digits>_<n>; never rebuilt afterwards.
    id: Optional[str] = None
    sampling_point_reference_id: Optional[str] = None
    # The sampling point's active period. from_time is the default AQR3 SPL_03
    # LocationBegin, used whenever sampling_point_locations holds no override for
    # the period — and SPL_03 is part of the AQR3 key, so leaving it unset means
    # SamplingPointLocation.csv reports an empty mandatory column.
    from_time: Optional[str] = None
    to_time: Optional[str] = None
    inlet_height: float
    # SPL_13-15. AQR3 makes none of them mandatory, and they only mean something for
    # some kinds of site: kerb and building distance for a traffic point, the distance
    # to the emission source for a point source (industrial, port, airport). Required
    # for those categories only; a background point measures the combined effect of
    # many sources and has no single one to measure from. See _distances_by_category.
    building_distance: Optional[float] = None
    kerb_distance: Optional[float] = None
    emission_source_distance: Optional[float] = None
    hotspot: YesNoNARequired = 'N'     # SPL_07: Y, N or X
    logger_id: Optional[str] = None
    private: bool
    use_in_public_api: bool
    daily_check: bool = False
    # Optional since 4.502.22, which is what migration 012 intended: NULL means the
    # component has no EEA pollutant code, and the local component is identified by
    # plugin_sp_extended.plugin_pollutant_id instead. The column has been nullable
    # since 4.502.12; this model kept demanding a value, so a local component could
    # not be stored without borrowing someone else's code.
    pollutant_id: Optional[int] = None
    # Required only for a reported series (report_to_eea). Migration 012 made both
    # columns nullable on purpose: a sub-hourly series has no AQR3 time resolution
    # term and a weather parameter has no concentration unit, and demanding one
    # meant picking a wrong term. The measurement export inner-joins both, and the
    # Dataflow scope check lists reported series without them. See _reported_needs.
    time_resolution_id: Optional[str] = None
    unit_id: Optional[str] = None
    station_id: str
    sampling_point_category_id: str
    # Intent, ANDed with the station's own flag. Defaults true so an existing client
    # that does not send the field keeps the behaviour it had before the flag existed.
    report_to_eea: bool = True
    # AQR3 OMP_17 Inversion (aq/PNSDinversion), for a PNSD series only. Migration 044.
    pnsd_inversion_id: Optional[str] = None

    @field_validator('id', mode='before')
    @classmethod
    def _blank_id_is_none(cls, v):
        if v is None:
            return None
        v = str(v).strip()
        return v or None

    @field_validator('time_resolution_id', 'unit_id', mode='before')
    @classmethod
    def _blank_term_is_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator('building_distance', 'kerb_distance', 'emission_source_distance', mode='before')
    @classmethod
    def _blank_distance_is_none(cls, v):
        # A cleared number input arrives as "".
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @model_validator(mode='after')
    def _reported_needs(self):
        if self.report_to_eea:
            for field, label in (('time_resolution_id', 'Time resolution'), ('unit_id', 'Unit')):
                if getattr(self, field) is None:
                    raise ValueError(f'{label} is required when the series is reported to the EEA')
        return self

    @model_validator(mode='after')
    def _distances_by_category(self):
        for field, label in REQUIRED_DISTANCES.get(self.sampling_point_category_id, ()):
            if getattr(self, field) is None:
                raise ValueError(
                    f'{label} is required when the category is {self.sampling_point_category_id}')
        return self

    def __getitem__(self, key):
        return super().__getattribute__(key)
