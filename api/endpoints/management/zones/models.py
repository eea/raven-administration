from typing import Optional

from pydantic import field_validator
from core.base_model import RavenBaseModel


class ZoneModel(RavenBaseModel):

    id: str
    zone_national_code: str   # AQR3 ARZ_04
    name: str
    zone_area: float          # AQR3 ARZ_05 (km2)
    zone_type_id: Optional[str] = None
    # AQR3 ARZ_06, aq/zonecategory. Raven's zones are air quality zones unless said
    # otherwise; an empty category used to export an empty mandatory column.
    zone_category_id: Optional[str] = 'aqzone'
    geojson: str  # GeoJSON string representation of the geometry
    source_epsg: Optional[int] = 4326  # Source EPSG code, defaults to 4326

    @field_validator('zone_category_id', mode='before')
    @classmethod
    def _category_default(cls, value):
        return value or 'aqzone'

    def __getitem__(self, key):
        return super().__getattribute__(key)
