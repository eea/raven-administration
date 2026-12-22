from pydantic import BaseModel
from typing import Optional
from core.base_model import RavenBaseModel


class NetworkModel(RavenBaseModel):
    
    id: str
    name: str
    network_organisational_level_id: str
    # AQR3 STA_06: "TimeZone must be provided and will be used for calculations of
    # AQ statistics". Every station of the network reports it.
    timezone_id: str
    network_document_id: Optional[str] = None

    def __getitem__(self, key):
        return super().__getattribute__(key)
